"""Real-data server on AWS (W2.38, ADR 0027): ERPNext v16 and be_estimating only, for real rates and jobs.

  python3 deploy/realdata_aws.py plan              # what launch would make and the monthly price; no AWS calls
  python3 deploy/realdata_aws.py launch            # parameters, firewall group, fixed IP, server (after Florin's OK)
  python3 deploy/realdata_aws.py status            # server state, site ping, newest backup's age
  python3 deploy/realdata_aws.py backup            # run the backup now (SSM Run Command); prints BACKUP lines only
  python3 deploy/realdata_aws.py restore-check     # newest backup into a throwaway site on the server; counts only
  python3 deploy/realdata_aws.py teardown --yes    # last backup, then server, IP and group; parameters kept

Separate from the trial server (trial/erpnext_aws.py): own tag, names and Parameter Store path. Secrets are never
in the user-data or printed: the server reads them from Parameter Store with its own IAM role. Needs boto3 and AWS
keys for every command but plan. Design: architecture/design/realdata-server.md.
"""
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

TAG = "builders-estimate-realdata"
REGION = "eu-west-2"
INSTANCE_TYPE = "t3a.large"  # 2 vCPU, 8 GiB (+4 GB swap); ERPNext alone, 1-3 users
DISK_GB = 40
SWAP_GB = 4
PROFILE = TAG  # IAM instance profile, made by an account admin (our user cannot make IAM roles)
PARAMS = "/builders-lab/realdata/"
ADMIN_PARAM = PARAMS + "admin-password"  # SecureString, made by launch if missing
KEY_PARAM = PARAMS + "backup-key"  # SecureString, made by launch if missing; needed to read any backup
BUCKET_PARAM = PARAMS + "backup-bucket"  # String, the private jobs bucket's name (set by an admin, not in git)
HOST_PARAM = PARAMS + "hostname"  # String, optional: a name under the firm's own domain instead of sslip.io
API_KEYS_PARAM = PARAMS + "api-keys/"  # part 2: one SecureString per API user
BACKUP_PREFIX = "realdata-backups/"
BACKUP_CRON = "17 2 * * *"  # daily, 02:17 UTC
UBUNTU_OWNER = "099720109477"  # Canonical
UBUNTU_NAME = "ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"
FRAPPE_DOCKER_COMMIT = "1977d949fde6d0c0206b31cdc1be4915fcf9ee9c"  # frappe_docker main, 10 Dec 2026
PWD_YML = f"https://raw.githubusercontent.com/frappe/frappe_docker/{FRAPPE_DOCKER_COMMIT}/pwd.yml"
PWD_SHA256 = "41f80f057052ade14d8a3e89eb4947c1b9c9efdc02eb8c81c840b50dbc9d9e65"  # ERPNext v16.63.0 images
APP_REPO = "https://github.com/florinmarcus/builders_estimate"
APP_COMMIT = "8d9e5b688119382755dfcce46c56d7650b010986"  # W2.40: roles, Commercial Rounding, MCP role
BENCH = "/home/frappe/frappe-bench"
COMPOSE = "docker compose -p erpnext -f pwd.yml -f be.yml"
# Containers that run Python with our app: the app folder mounted read-only and put on the Python path
APP_SERVICES = ("configurator", "create-site", "backend", "queue-long", "queue-short", "scheduler")

HOURS = 730
USD_PER_GBP = 1.3047  # ECB reference rates, 9 Dec 2026: USD 1.0880, GBP 0.83390 per euro
# eu-west-2 rates read 10 Dec 2026 from AWS's public price lists (publication 9 Dec 2026); sources in the design doc
PRICES = {
    "t3a.large": {"on-demand": 0.085, "reserved-1y": 0.0535},  # USD an hour, Linux, shared
    "t3a.medium": {"on-demand": 0.0425, "reserved-1y": 0.0268},
    "t3.large": {"on-demand": 0.0944, "reserved-1y": 0.0595},
    "gp3_gb_month": 0.0928,
    "ipv4_hour": 0.005,
    "s3_gb_month": 0.024,
    "data_out_gb": 0.09,  # after the global free 100 GB a month
}
BACKUP_GB = 1.5  # guess: 30 daily backups of about 50 MB
DATA_OUT_GB = 0.0  # a few GB a month, inside the free tier


def monthly(instance_type: str = INSTANCE_TYPE, term: str = "on-demand") -> dict:
    """Monthly USD price lines and total for one server, from PRICES. Pure."""
    lines = {
        "server": PRICES[instance_type][term] * HOURS,
        "disk": PRICES["gp3_gb_month"] * DISK_GB,
        "ip": PRICES["ipv4_hour"] * HOURS,
        "backups": PRICES["s3_gb_month"] * BACKUP_GB,
        "data_out": PRICES["data_out_gb"] * DATA_OUT_GB,
    }
    lines = {k: _cents(v) for k, v in lines.items()}
    usd = _cents(sum(lines.values()))
    return {"lines": lines, "usd": usd, "gbp": _cents(usd / USD_PER_GBP)}


def _cents(x: float) -> float:
    """Round to cents, halves up (as a price sheet does; round() would give 39.05 for 39.055)."""
    return float(Decimal(repr(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def hostname(ip: str) -> str:
    """Public name when no own domain is set: sslip.io maps it to the IP, so Caddy can get an HTTPS certificate."""
    return "estimate." + ip.replace(".", "-") + ".sslip.io"


def _fill(text: str, **kw) -> str:
    """Put values into a shell template at @@NAME@@ (shell's own $ and {} stay as they are)."""
    for k, v in kw.items():
        text = text.replace("@@" + k + "@@", str(v))
    assert "@@" not in text, "template value missing"
    return text


def caddyfile(host: str) -> str:
    """Shell lines that write Caddy's config: HTTPS for the one site, HSTS, Frappe's self sign-up path refused."""
    return _fill("""cat > /etc/caddy/Caddyfile <<'CADDY'
@@HOST@@ {
    header Strict-Transport-Security "max-age=31536000"
    handle /api/method/frappe.core.doctype.user.user.sign_up* {
        respond 403
    }
    handle {
        reverse_proxy 127.0.0.1:8080
    }
}
CADDY
systemctl restart caddy
""", HOST=host)


def compose_override() -> str:
    """be.yml: our app's folder (pinned checkout) mounted read-only in each Python container, on its Python path.
    The local W2.34 check used a .pth file in the bench's env; PYTHONPATH does the same without touching the image."""
    svc = "".join(f"  {s}: *be\n" for s in APP_SERVICES)
    return ("x-be: &be\n  volumes:\n    - /opt/be/src/erpnext_app:" + BENCH + "/apps/be_estimating:ro\n"
            "  environment:\n    PYTHONPATH: " + BENCH + "/apps/be_estimating\n"
            "services:\n" + svc)


_SCRIPT_HEAD = """#!/bin/bash
set -euo pipefail
umask 077
AWS=/snap/bin/aws
param() { $AWS ssm get-parameter --region @@REGION@@ --name "$1" --with-decryption --query Parameter.Value --output text; }
cd /opt/erpnext
COMPOSE="@@COMPOSE@@"
"""


def backup_script() -> str:
    """/usr/local/bin/be-backup: bench backup with files, tar, AES-256 with the key from Parameter Store, to S3
    (SSE-S3) under BACKUP_PREFIX. Keeps the newest three encrypted copies on the server. Prints one BACKUP line."""
    return _fill(_SCRIPT_HEAD + """STAMP=$(date -u +%Y%m%dT%H%M%SZ)
IN=@@BENCH@@/sites/frontend/private/backups/be-$STAMP
WORK=$(mktemp -d /var/backups/be-work.XXXXXX)
trap 'rm -rf "$WORK"; $COMPOSE exec -T backend rm -rf "$IN" || true' EXIT
$COMPOSE exec -T backend bench --site frontend backup --with-files --backup-path "$IN" >/dev/null
$COMPOSE cp "backend:$IN" "$WORK/$STAMP"
BUCKET=$(param @@BUCKET_PARAM@@)
BE_BACKUP_KEY=$(param @@KEY_PARAM@@)
export BE_BACKUP_KEY
OUT=/var/backups/be-$STAMP.tar.gz.enc
tar -C "$WORK" -czf - "$STAMP" | openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:BE_BACKUP_KEY -out "$OUT"
unset BE_BACKUP_KEY
$AWS s3 cp "$OUT" "s3://$BUCKET/@@PREFIX@@be-$STAMP.tar.gz.enc" --sse AES256 --only-show-errors
ls -1t /var/backups/be-*.tar.gz.enc | tail -n +4 | xargs -r rm -f
echo "BACKUP-OK be-$STAMP.tar.gz.enc $(stat -c %s "$OUT") bytes"
""", REGION=REGION, COMPOSE=COMPOSE, BENCH=BENCH, BUCKET_PARAM=BUCKET_PARAM, KEY_PARAM=KEY_PARAM,
                 PREFIX=BACKUP_PREFIX)


def restore_check_script() -> str:
    """/usr/local/bin/be-restore-check: the newest backup from S3, decrypted, restored into a throwaway site on the
    same bench (never served: nginx answers for `frontend` only), record counts printed, the site dropped."""
    return _fill(_SCRIPT_HEAD + """SITE=restore-check.local
DBPW=$(cat /opt/erpnext/.dbroot)
BUCKET=$(param @@BUCKET_PARAM@@)
KEY=$($AWS s3api list-objects-v2 --bucket "$BUCKET" --prefix @@PREFIX@@ \\
  --query 'sort_by(Contents,&LastModified)[-1].Key' --output text)
[ -n "$KEY" ] && [ "$KEY" != None ] || { echo "RESTORE-CHECK-FAIL no backup"; exit 1; }
WORK=$(mktemp -d /var/backups/rc-work.XXXXXX)
cleanup() {
  $COMPOSE exec -T backend bench drop-site $SITE --db-root-username root --db-root-password "$DBPW" \\
    --no-backup --force >/dev/null 2>&1 || true
  $COMPOSE exec -T -u root backend rm -rf /tmp/rc "sites/archived_sites/$SITE"* || true
  rm -rf "$WORK"
}
trap cleanup EXIT
$AWS s3 cp "s3://$BUCKET/$KEY" "$WORK/backup.enc" --only-show-errors
BE_BACKUP_KEY=$(param @@KEY_PARAM@@)
export BE_BACKUP_KEY
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:BE_BACKUP_KEY -in "$WORK/backup.enc" | tar -C "$WORK" -xzf -
unset BE_BACKUP_KEY
STAMP=$(basename "$(find "$WORK" -mindepth 1 -maxdepth 1 -type d | head -1)")
SQL=$(basename "$(ls "$WORK/$STAMP"/*-database.sql.gz)")
$COMPOSE cp "$WORK/$STAMP" backend:/tmp/rc
$COMPOSE exec -T -u root backend chown -R frappe:frappe /tmp/rc
$COMPOSE exec -T backend bench new-site $SITE --mariadb-user-host-login-scope='%' --db-root-username root \\
  --db-root-password "$DBPW" --admin-password "$(openssl rand -hex 16)" >/dev/null
$COMPOSE exec -T backend bench --site $SITE --force restore "/tmp/rc/$SQL" --db-root-username root \\
  --db-root-password "$DBPW" >/dev/null
for d in Estimate "Rate Library Item" Build-up Quotation; do
  n=$($COMPOSE exec -T backend bench --site $SITE execute frappe.db.count --args "['$d']" | tail -1)
  echo "RESTORE-CHECK $d=$n"
done
echo "RESTORE-CHECK-OK $KEY"
""", REGION=REGION, COMPOSE=COMPOSE, BUCKET_PARAM=BUCKET_PARAM, KEY_PARAM=KEY_PARAM, PREFIX=BACKUP_PREFIX)


def watchdog() -> str:
    """Every 2 minutes: if ERPNext does not answer, start its containers and restart its nginx (as the trial)."""
    return _fill("""#!/bin/bash
code=$(curl -s -o /dev/null -m 20 -w '%{http_code}' -H 'Host: frontend' http://127.0.0.1:8080/api/method/ping)
[ "$code" = 200 ] && exit 0
cd /opt/erpnext && @@COMPOSE@@ up -d --no-recreate && @@COMPOSE@@ restart frontend && \\
  logger "be-watchdog: ping $code, restarted frontend"
""", COMPOSE=COMPOSE)


def _file(path: str, body: str, mode: str = "755") -> str:
    """Shell lines that write one file from a quoted heredoc (no expansion) and set its mode."""
    end = "BE_EOF_" + path.rsplit("/", 1)[-1].replace("-", "_").replace(".", "_").upper()
    return f"cat > {path} <<'{end}'\n{body}{end}\nchmod {mode} {path}\n"


def user_data(host: str) -> str:
    """Start-up script for the real-data server. Holds no secret: the admin password and the backup key are read
    from Parameter Store by the server's IAM role. Prints step names only (no `set -x`), so the console log holds no
    password. ERPNext from a pinned pwd.yml (sha256 checked), our app from a pinned commit, Caddy in front."""
    sed_pw = ('sed -i "s/_ROOT_PASSWORD: admin/_ROOT_PASSWORD: $DBPW/; s/--db-root-password=admin/--db-root-password='
              '$DBPW/; s/--admin-password=admin/--admin-password=$STARTPW/" pwd.yml')
    sed_proxy = ("sed -i '/^  backend:/,/^  [a-z]/ s/^      DB_HOST: db$/&\\n      FORWARDED_ALLOW_IPS: \"*\"/; "
                 "s/^      FRAPPE_SITE_NAME_HEADER: frontend$/&\\n      TRUST_UPSTREAM_FORWARDED_PROTO: \"on\"/' pwd.yml")
    site = "$COMPOSE exec -T backend bench --site frontend"
    return _fill("""#!/bin/bash
set -euo pipefail
exec > >(sed -u 's/^/BE-SETUP /' > /dev/console) 2>&1
step() { echo "STEP $*"; }
export DEBIAN_FRONTEND=noninteractive
AWS=/snap/bin/aws
param() { $AWS ssm get-parameter --region @@REGION@@ --name "$1" --with-decryption --query Parameter.Value --output text; }

step swap
fallocate -l @@SWAP@@G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab

step packages
apt-get -qq update
apt-get -qq install -y docker.io docker-compose-v2 caddy openssl curl git >/dev/null
snap install aws-cli --classic
systemctl enable --now docker

step caddy
@@CADDY@@
step app-checkout
git clone --quiet @@APP_REPO@@ /opt/be/src
git -C /opt/be/src checkout --quiet @@APP_COMMIT@@
test "$(git -C /opt/be/src rev-parse HEAD)" = @@APP_COMMIT@@

step erpnext-compose
mkdir -p /opt/erpnext && chmod 700 /opt/erpnext && cd /opt/erpnext
curl -sSfL @@PWD_YML@@ -o pwd.yml
test "$(sha256sum pwd.yml | cut -d' ' -f1)" = @@PWD_SHA256@@
DBPW=$(openssl rand -hex 24)
printf '%s' "$DBPW" > .dbroot && chmod 600 .dbroot
STARTPW=$(openssl rand -hex 24)  # one-time; replaced below by the Parameter Store password, never stored
@@SED_PW@@
unset STARTPW
sed -i 's/- "8080:8080"/- "127.0.0.1:8080:8080"/' pwd.yml
# Caddy ends TLS: trust its X-Forwarded-Proto in nginx and gunicorn, so ERPNext makes https links (P12)
@@SED_PROXY@@
test "$(grep -c 'FORWARDED_ALLOW_IPS: "\\*"\\|TRUST_UPSTREAM_FORWARDED_PROTO: "on"' pwd.yml)" = 2
test "$(grep -c ': admin$\\|=admin ' pwd.yml)" = 0  # no default password left
chmod 600 pwd.yml
@@OVERRIDE@@COMPOSE="@@COMPOSE@@"

step erpnext-start
$COMPOSE pull --quiet
$COMPOSE up -d --quiet-pull
for i in $(seq 1 90); do
  @@SITE@@ list-apps 2>/dev/null | grep -q erpnext && break
  sleep 20
done

step app-install
$COMPOSE exec -T backend bash -c 'grep -qx be_estimating sites/apps.txt || echo be_estimating >> sites/apps.txt'
@@SITE@@ install-app be_estimating
@@SITE@@ set-config host_name https://@@HOST@@
@@SITE@@ execute frappe.db.set_single_value --args "['Website Settings', 'disable_signup', 1]"
ADMINPW=$(param @@ADMIN_PARAM@@)
@@SITE@@ set-admin-password "$ADMINPW" >/dev/null
unset ADMINPW
$COMPOSE restart backend frontend
echo "CHECK rounding=$(@@SITE@@ execute frappe.db.get_single_value --args "['System Settings', 'rounding_method']" | tail -1)"
for r in Estimator "Estimate Assistant"; do
  echo "CHECK role $r=$(@@SITE@@ execute frappe.db.exists --args "['Role', '$r']" | tail -1)"
done

step watchdog-and-backups
@@WATCHDOG@@echo '*/2 * * * * root /usr/local/bin/be-watchdog' > /etc/cron.d/be-watchdog
@@BACKUP@@@@RESTORE@@echo '@@CRON@@ root /usr/local/bin/be-backup 2>&1 | logger -t be-backup' > /etc/cron.d/be-backup
/usr/local/bin/be-backup || echo "BACKUP-FIRST-FAILED"

df -h / | tail -1 ; free -m | head -2
echo REALDATA-SERVER-READY
""", REGION=REGION, SWAP=SWAP_GB, CADDY=caddyfile(host), APP_REPO=APP_REPO, APP_COMMIT=APP_COMMIT,
                 PWD_YML=PWD_YML, PWD_SHA256=PWD_SHA256, SED_PW=sed_pw, SED_PROXY=sed_proxy,
                 OVERRIDE=_file("/opt/erpnext/be.yml", compose_override(), "644"), COMPOSE=COMPOSE, SITE=site,
                 HOST=host, ADMIN_PARAM=ADMIN_PARAM, WATCHDOG=_file("/usr/local/bin/be-watchdog", watchdog()),
                 BACKUP=_file("/usr/local/bin/be-backup", backup_script(), "700"),
                 RESTORE=_file("/usr/local/bin/be-restore-check", restore_check_script(), "700"), CRON=BACKUP_CRON)


def tags(kind: str) -> list:
    """Tag spec for one resource kind; the tag differs from the trial server's, so neither script finds the other's."""
    return [{"ResourceType": kind, "Tags": [{"Key": "Project", "Value": TAG}, {"Key": "Name", "Value": TAG},
                                             {"Key": "Data", "Value": "real"}]}]


def sg_rules() -> list:
    """Inbound rules: 80 (Let's Encrypt check, redirect) and 443 only. No 22."""
    return [{"IpProtocol": "tcp", "FromPort": p, "ToPort": p, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}
            for p in (80, 443)]


def launch_spec(ami: str, sg: str, host: str) -> dict:
    """run_instances arguments: encrypted disk, IMDSv2 with hop limit 1 (containers cannot reach the role's keys),
    the admin-made instance profile, no SSH key, termination protection on."""
    return {
        "ImageId": ami, "InstanceType": INSTANCE_TYPE, "MinCount": 1, "MaxCount": 1, "SecurityGroupIds": [sg],
        "UserData": user_data(host),
        "IamInstanceProfile": {"Name": PROFILE},
        "BlockDeviceMappings": [{"DeviceName": "/dev/sda1", "Ebs": {
            "VolumeSize": DISK_GB, "VolumeType": "gp3", "Encrypted": True, "DeleteOnTermination": True}}],
        "MetadataOptions": {"HttpTokens": "required", "HttpPutResponseHopLimit": 1, "HttpEndpoint": "enabled"},
        "DisableApiTermination": True,
        "TagSpecifications": tags("instance") + tags("volume"),
    }


def plan() -> str:
    """What launch would make, the security set-up and the monthly price. Pure: no AWS call."""
    ud = user_data("estimate.<ip>.sslip.io")
    out = [f"Real-data server (W2.38, ADR 0027), region {REGION}, tag Project={TAG}",
           f"  EC2 {INSTANCE_TYPE}, {DISK_GB} GB gp3 encrypted, {SWAP_GB} GB swap, Ubuntu 24.04, "
           f"IMDSv2 hop 1, instance profile {PROFILE}, termination protection, no SSH key",
           f"  security group {TAG}: inbound tcp " + ", ".join(str(r["FromPort"]) for r in sg_rules()) + " only",
           f"  Elastic IP; site https://{'<' + HOST_PARAM + '> or '}estimate.<ip>.sslip.io",
           f"  Parameter Store: {ADMIN_PARAM} and {KEY_PARAM} (SecureString, made if missing, never printed); "
           f"reads {BUCKET_PARAM}",
           f"  ERPNext from frappe_docker {FRAPPE_DOCKER_COMMIT[:12]} (pwd.yml sha256 checked); "
           f"be_estimating at {APP_COMMIT[:12]}",
           f"  backups: cron '{BACKUP_CRON}' UTC, AES-256 + SSE-S3 to s3://<bucket>/{BACKUP_PREFIX}",
           f"  user-data: {len(ud.splitlines())} lines, no secrets",
           "Monthly price, USD (GBP at $%.4f = £1, ECB 9 Dec 2026):" % USD_PER_GBP]
    for it, term in ((INSTANCE_TYPE, "on-demand"), (INSTANCE_TYPE, "reserved-1y"), ("t3a.medium", "on-demand")):
        m = monthly(it, term)
        parts = ", ".join(f"{k} {v:.2f}" for k, v in m["lines"].items())
        out.append(f"  {it} {term}: ${m['usd']:.2f} = £{m['gbp']:.2f}  ({parts})")
    out.append("Nothing made. Launch waits on Florin's OK and the admin's IAM role (see the design doc).")
    return "\n".join(out)


def markers(text: str, prefixes: tuple = ("BACKUP", "RESTORE-CHECK")) -> list:
    """Only the marker lines of a server command's output, so nothing else (record data) reaches a terminal."""
    return [ln.strip() for ln in text.splitlines() if ln.strip().startswith(prefixes)]


# --- AWS calls (not in tests) ---------------------------------------------------------------------------------

def _client(name: str):
    import boto3
    return boto3.client(name, region_name=REGION)


def _find(ec2) -> dict:
    """Resources made by this script, found by its own tag."""
    flt = [{"Name": "tag:Project", "Values": [TAG]}]
    inst = [i for r in ec2.describe_instances(Filters=flt)["Reservations"] for i in r["Instances"]
            if i["State"]["Name"] not in ("terminated", "shutting-down")]
    eips = ec2.describe_addresses(Filters=flt)["Addresses"]
    sgs = ec2.describe_security_groups(Filters=flt)["SecurityGroups"]
    return {"instance": inst[0] if inst else None, "eip": eips[0] if eips else None, "sg": sgs[0] if sgs else None}


def _param(ssm, name: str):
    try:
        return ssm.get_parameter(Name=name, WithDecryption=False)["Parameter"]["Value"]
    except ssm.exceptions.ParameterNotFound:
        return None


def _ensure_secret(ssm, name: str, what: str) -> None:
    """A SecureString of random bytes, made here and never printed; kept if it already exists."""
    try:
        ssm.put_parameter(Name=name, Value=secrets.token_urlsafe(32), Type="SecureString", Overwrite=False,
                          Description=f"Real-data server {what} (W2.38)")
    except ssm.exceptions.ParameterAlreadyExists:
        pass


def launch() -> str:
    ssm, ec2 = _client("ssm"), _client("ec2")
    if not _param(ssm, BUCKET_PARAM):
        raise SystemExit(f"BLOCKED: set {BUCKET_PARAM} to the private jobs bucket's name first")
    found = _find(ec2)
    if found["instance"]:
        raise SystemExit("already running: " + found["instance"]["InstanceId"])
    _ensure_secret(ssm, ADMIN_PARAM, "ERPNext admin password")
    _ensure_secret(ssm, KEY_PARAM, "backup encryption key")
    vpc = [v["VpcId"] for v in ec2.describe_vpcs()["Vpcs"] if v["IsDefault"]][0]
    sg = found["sg"]["GroupId"] if found["sg"] else ec2.create_security_group(
        GroupName=TAG, Description="Real-data ERPNext: web only", VpcId=vpc,
        TagSpecifications=tags("security-group"))["GroupId"]
    if not found["sg"]:
        ec2.authorize_security_group_ingress(GroupId=sg, IpPermissions=sg_rules())
    eip = found["eip"] or ec2.allocate_address(Domain="vpc", TagSpecifications=tags("elastic-ip"))
    host = _param(ssm, HOST_PARAM) or hostname(eip["PublicIp"])
    imgs = ec2.describe_images(Owners=[UBUNTU_OWNER], Filters=[
        {"Name": "name", "Values": [UBUNTU_NAME]}, {"Name": "state", "Values": ["available"]}])["Images"]
    ami = max(imgs, key=lambda i: i["CreationDate"])["ImageId"]
    try:
        inst = ec2.run_instances(**launch_spec(ami, sg, host))["Instances"][0]
    except Exception as e:  # most likely: no instance profile, or no iam:PassRole for our user
        raise SystemExit(f"BLOCKED: run_instances refused ({type(e).__name__}); "
                         f"needs instance profile {PROFILE} and iam:PassRole (design doc)") from None
    ec2.get_waiter("instance_running").wait(InstanceIds=[inst["InstanceId"]])
    ec2.associate_address(InstanceId=inst["InstanceId"], AllocationId=eip["AllocationId"])
    print(json.dumps({"instance": inst["InstanceId"], "ami": ami, "url": "https://" + host,
                      "next": "wait for REALDATA-SERVER-READY in the console log, then status"}))
    return host


def status() -> dict:
    ec2, ssm = _client("ec2"), _client("ssm")
    found = _find(ec2)
    out = {"instance": found["instance"]["State"]["Name"] if found["instance"] else None}
    if found["eip"]:
        url = "https://" + (_param(ssm, HOST_PARAM) or hostname(found["eip"]["PublicIp"]))
        try:
            with urllib.request.urlopen(url + "/api/method/ping", timeout=20) as r:
                out["site"] = json.load(r).get("message")
        except (urllib.error.URLError, OSError, ValueError) as e:
            out["site"] = "not answering: " + type(e).__name__
        out["url"] = url
    try:
        objs = _client("s3").list_objects_v2(Bucket=_param(ssm, BUCKET_PARAM), Prefix=BACKUP_PREFIX).get("Contents", [])
        newest = max((o["LastModified"] for o in objs), default=None)
        out["newest_backup_hours"] = round((datetime.now(timezone.utc) - newest).total_seconds() / 3600, 1) \
            if newest else None
    except Exception as e:  # no bucket parameter, or no s3:ListBucket for our user
        out["newest_backup_hours"] = "not readable: " + type(e).__name__
    print(json.dumps(out))
    return out


def _run(script: str, timeout: int = 3600) -> list:
    """Run one command on the server by SSM Run Command; return its marker lines only."""
    ec2, ssm = _client("ec2"), _client("ssm")
    found = _find(ec2)
    if not found["instance"]:
        raise SystemExit("no real-data server")
    iid = found["instance"]["InstanceId"]
    cmd = ssm.send_command(InstanceIds=[iid], DocumentName="AWS-RunShellScript",
                           Parameters={"commands": [script], "executionTimeout": [str(timeout)]})["Command"]
    for _ in range(timeout // 10 + 6):
        time.sleep(10)
        try:
            inv = ssm.get_command_invocation(CommandId=cmd["CommandId"], InstanceId=iid)
        except ssm.exceptions.InvocationDoesNotExist:
            continue
        if inv["Status"] not in ("Pending", "InProgress", "Delayed"):
            lines = markers(inv.get("StandardOutputContent", ""))
            return lines + ([f"{inv['Status']}"] if inv["Status"] != "Success" else [])
    return ["TIMEOUT"]


def backup() -> list:
    lines = _run("/usr/local/bin/be-backup")
    print("\n".join(lines))
    return lines


def restore_check() -> list:
    lines = _run("/usr/local/bin/be-restore-check")
    print("\n".join(lines))
    return lines


def teardown(yes: bool = False, skip_backup: bool = False) -> None:
    """Last backup (unless --no-backup), then the server, IP and group. Parameters stay: the backup key is needed
    to read old backups."""
    if not yes:
        raise SystemExit("teardown deletes the real-data server and its disk: run with --yes")
    ec2 = _client("ec2")
    found = _find(ec2)
    if found["instance"] and not skip_backup:
        lines = backup()
        if not any(ln.startswith("BACKUP-OK") for ln in lines):
            raise SystemExit("last backup failed; nothing deleted (use --no-backup to skip it)")
    if found["instance"]:
        iid = found["instance"]["InstanceId"]
        ec2.modify_instance_attribute(InstanceId=iid, DisableApiTermination={"Value": False})
        ec2.terminate_instances(InstanceIds=[iid])
        ec2.get_waiter("instance_terminated").wait(InstanceIds=[iid])
    if found["eip"]:
        ec2.release_address(AllocationId=found["eip"]["AllocationId"])
    if found["sg"]:
        for _ in range(10):
            try:
                ec2.delete_security_group(GroupId=found["sg"]["GroupId"])
                break
            except Exception:  # still attached for a few seconds after terminate
                time.sleep(15)
    print("torn down; parameters under " + PARAMS + " kept")


def main(argv: list) -> None:
    cmds = {"plan": lambda: print(plan()), "launch": launch, "status": status, "backup": backup,
            "restore-check": restore_check,
            "teardown": lambda: teardown("--yes" in argv, "--no-backup" in argv)}
    if len(argv) < 2 or argv[1] not in cmds:
        raise SystemExit(__doc__)
    cmds[argv[1]]()


if __name__ == "__main__":
    main(sys.argv)
