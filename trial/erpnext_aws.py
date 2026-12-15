"""Shared trial server on AWS: ERPNext v16, OpenConstructionERP, Bidwright (W1.7, W1.9). Mock data only; one EC2, thrown away after the trial.

  python3 trial/erpnext_aws.py launch     # fixed IP, firewall group, server; prints the web address
  python3 trial/erpnext_aws.py rebuild    # new server from this script, same IP (data lost; re-run set-up)
  python3 trial/erpnext_aws.py patch      # apply new Caddy config and watchdog to the running server (data kept)
  python3 trial/erpnext_aws.py status     # server state and whether the site answers
  python3 trial/erpnext_aws.py rotate     # swap the start-up password for the one in Parameter Store
  python3 trial/erpnext_aws.py teardown   # delete server, IP and group (by tag)

Needs boto3 and AWS keys in the environment. Secrets are never printed: the admin password lives in Parameter
Store (PARAM). The start-up password in the user-data is one-time and is replaced by `rotate`.
"""
import gzip
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

TAG = "builders-estimate-erpnext-trial"
REGION = "eu-west-2"
INSTANCE_TYPE = "t3.large"  # 2 vCPU, 8 GB (+8 GB swap); one app in use at a time
DISK_GB = 80
PARAM = "/builders-lab/erpnext-trial/admin-password"
UBUNTU_OWNER = "099720109477"  # Canonical
UBUNTU_NAME = "ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"
PWD_YML = "https://raw.githubusercontent.com/frappe/frappe_docker/main/pwd.yml"


OCE_COMPOSE = ("https://raw.githubusercontent.com/datadrivenconstruction/OpenConstructionERP/"
               "57db09140e7368f63653472258e0ab1c5d775489/")  # commit studied in W1.5
BIDWRIGHT_COMPOSE = ("https://raw.githubusercontent.com/braedonsaunders/bidwright/"
                     "9cc8dfc15601f8470160db7efe3bd434fca9a401/scripts/launcher/docker-compose.yml")


def hostname(ip: str, app: str = "erpnext") -> str:
    """Public name for one app on the server: sslip.io maps it to the IP, so Caddy can get an HTTPS certificate."""
    return app + "." + ip.replace(".", "-") + ".sslip.io"


# Every 2 minutes: if ERPNext does not answer, start its containers and restart its nginx. Frappe's nginx keeps
# the backend's old address after a backend restart (502, seen 5 Dec 2026).
WATCHDOG = """cat > /usr/local/bin/erpnext-watchdog <<'WATCHDOG'
#!/bin/bash
code=$(curl -s -o /dev/null -m 20 -w '%{http_code}' -H 'Host: frontend' http://127.0.0.1:8080/api/method/ping)
[ "$code" = 200 ] && exit 0
cd /opt/erpnext && docker compose -p erpnext -f pwd.yml up -d --no-recreate && \\
  docker compose -p erpnext -f pwd.yml restart frontend && logger "erpnext-watchdog: ping $code, restarted frontend"
WATCHDOG
chmod 755 /usr/local/bin/erpnext-watchdog
echo '*/2 * * * * root /usr/local/bin/erpnext-watchdog' > /etc/cron.d/erpnext-watchdog
"""


# OpenConstructionERP's app was refused by its own Postgres after a restart ("password authentication failed for
# user oe", 5 Dec 2026; cause not confirmed, its set-up wizard is the suspect). Set the role's password back to the
# one in /opt/oce/.env, over the container's local socket, then restart the app. The password stays on the server.
OCE_DB_SYNC = """sleep 30
( . /opt/oce/.env && printf "ALTER USER oe PASSWORD '%s';\\n" "$POSTGRES_PASSWORD" ) | \\
  docker exec -i oce-postgres-1 psql -q -U oe -d openestimate >/dev/null && echo OCE-DB-PASSWORD-SYNCED
docker restart oce-app-1 >/dev/null
"""


METER_CAP_USD = 100   # about £80 at 1.27 $/£ (rate a guess, not checked); the Console stops the key at $100 anyway


def bidwright_meter() -> str:
    """Shell lines for test A (W1.21, ADR 0007): the cost meter (trial/meter.py) as its own container next to
    Bidwright, and Bidwright's API and worker pointed at it with ANTHROPIC_BASE_URL. The key itself goes in
    through Bidwright's settings API, never here. Re-runnable: files are overwritten, compose only recreates
    what changed."""
    src = (Path(__file__).with_name("meter.py")).read_text()
    assert "METER" not in src  # the heredoc end marker must not occur in the file
    return ("mkdir -p /opt/bidwright/meter\n"
            "cat > /opt/bidwright/meter/meter.py <<'METER'\n" + src + "METER\n"
            "cat > /opt/bidwright/docker-compose.override.yml <<'METER'\n"
            "services:\n"
            "  meter:\n"
            "    image: python:3.12-alpine\n"
            "    restart: unless-stopped\n"
            "    command: [\"python\", \"/app/meter.py\"]\n"
            f"    environment:\n      CAP_USD: \"{METER_CAP_USD}\"\n      LOG: /data/meter.jsonl\n"
            "    volumes:\n      - ./meter:/app:ro\n      - meter_data:/data\n"
            "    ports:\n      - \"127.0.0.1:8099:8099\"\n"
            # Not root (P34): Claude Code refuses its bypass-permissions mode as root, and Bidwright's agent
            # runner always asks for it. The node images have user 1000; its home and Claude's config move to
            # the data volume, which is handed to that user below.
            "  api:\n    user: \"1000:1000\"\n    environment:\n      ANTHROPIC_BASE_URL: \"http://meter:8099\"\n"
            "      HOME: /data/home\n      CLAUDE_CONFIG_DIR: /data/agent-claude\n      CODEX_HOME: /data/agent-codex\n"
            "  worker:\n    user: \"1000:1000\"\n    environment:\n      ANTHROPIC_BASE_URL: \"http://meter:8099\"\n"
            "      HOME: /data/home\n"
            "volumes:\n  meter_data:\n"
            "METER\n"
            "docker run --rm -v bidwright_bidwright_data:/data python:3.12-alpine sh -c "
            "'mkdir -p /data/home /data/agent-claude /data/agent-codex && chown -R 1000:1000 /data'\n"
            "cd /opt/bidwright && docker compose -p bidwright up -d && echo BIDWRIGHT-METER-UP\n"
            "docker exec bidwright-api-1 id\n")


# Each boot also re-ran the original start-up script (still in cloud-init's scripts folder next to the boot patch),
# which re-pulls every app's latest images: the disk filled up on 15 Dec 2026 and Caddy's config could not be
# written (P32). Drop every boot script but this one, then remove images no container uses.
DISK_CLEAN = """for f in /var/lib/cloud/instance/scripts/*; do [ "$f" -ef "$0" ] || rm -f "$f"; done
docker image prune -af >/dev/null; docker builder prune -af >/dev/null
echo "DISK $(df -h / | tail -1)"
"""


# ERPNext answered 502 after the boot that re-ran the original start-up script (15 Dec 2026, P32): that run fetched
# pwd.yml from frappe_docker's main branch again, so the containers may have moved to newer images than the site's
# database. If the watchdog cannot bring it back, print what runs (images, last log lines), migrate the site to the
# running code, restart, and print the result.
ERPNEXT_HEAL = """sleep 60
code=$(curl -s -o /dev/null -m 20 -w '%{http_code}' -H 'Host: frontend' http://127.0.0.1:8080/api/method/ping)
echo "ERPNEXT-PING $code"
if [ "$code" != 200 ]; then
  cd /opt/erpnext
  grep 'image:' pwd.yml | sort | uniq -c
  docker compose -p erpnext -f pwd.yml ps -a --format '{{.Service}} {{.Image}} {{.Status}}'
  for s in frontend backend db; do echo "LOG $s"; docker compose -p erpnext -f pwd.yml logs --tail 20 $s 2>&1 | cut -c1-200; done
  docker compose -p erpnext -f pwd.yml up -d --no-recreate
  docker compose -p erpnext -f pwd.yml exec -T backend bench --site frontend migrate 2>&1 | tail -8
  docker compose -p erpnext -f pwd.yml restart backend frontend websocket queue-short queue-long scheduler
  sleep 60
  echo "ERPNEXT-PING-AFTER $(curl -s -o /dev/null -m 20 -w '%{http_code}' -H 'Host: frontend' http://127.0.0.1:8080/api/method/ping)"
fi
"""


def caddyfile(ip: str) -> str:
    """Shell lines that write Caddy's config and restart it: HTTPS for each app, one name per app.

    Bidwright's web app calls /api/* on its own host, so that path goes to its API. Bidwright has open sign-up
    and no setting to turn it off, so the sign-up path is refused on both its hosts (W1.12).
    OpenConstructionERP has a password-free demo login as an admin account, so that path is refused too (W1.11).
    """
    erp, oce, bw, bwapi = (hostname(ip, a) for a in ("erpnext", "oce", "bidwright", "bidwright-api"))
    block = "    handle /api/auth/signup* {\n        respond 403\n    }\n"
    return (f"cat > /etc/caddy/Caddyfile <<'CADDY'\n"
            f"{erp} {{\n    reverse_proxy 127.0.0.1:8080\n}}\n"
            f"{oce} {{\n    handle /api/v1/users/auth/demo-login* {{\n        respond 403\n    }}\n"
            f"    handle {{\n        reverse_proxy 127.0.0.1:8081\n    }}\n}}\n"
            f"{bw} {{\n{block}    handle /api/* {{\n        reverse_proxy 127.0.0.1:3001\n    }}\n"
            f"    handle {{\n        reverse_proxy 127.0.0.1:3000\n    }}\n}}\n"
            f"{bwapi} {{\n{block}    handle /meter/stats {{\n        reverse_proxy 127.0.0.1:8099\n    }}\n"
            f"    handle {{\n        reverse_proxy 127.0.0.1:3001\n    }}\n}}\n"
            "CADDY\nsystemctl restart caddy\n")


def user_data(ip: str, start_password: str) -> str:
    """Start-up script for the shared trial server (W1.7, W1.9).

    ERPNext v16 (Frappe's official pwd.yml), OpenConstructionERP and Bidwright (their published images), each on
    127.0.0.1 only, with Caddy in front for HTTPS, one name per app. 8 GB swap so all three fit in 8 GB of memory.
    Database passwords are made on the server and never leave it. No AI keys are put on the server: for test A
    the Claude key goes in through the apps' settings APIs (ADR 0007), and Bidwright calls it through the meter.
    """
    erp, oce, bw, bwapi = (hostname(ip, a) for a in ("erpnext", "oce", "bidwright", "bidwright-api"))
    caddy = caddyfile(ip)
    return f"""#!/bin/bash
set -euxo pipefail
(while true; do echo "DISKWATCH $(df -h / | tail -1) $(free -m | awk '/Mem/{{print "mem_used_mb="$3}}')" > /dev/console; sleep 60; done) &
export DEBIAN_FRONTEND=noninteractive
growpart /dev/nvme0n1 1 || true
resize2fs /dev/nvme0n1p1 || true
fallocate -l 8G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
echo '/swapfile none swap sw 0 0' >> /etc/fstab
apt-get -qq update
apt-get -qq install -y docker.io docker-compose-v2 caddy openssl curl
systemctl enable --now docker

# Caddy first, so the HTTPS certificates are ready while the apps start
{caddy}

# ERPNext v16
mkdir -p /opt/erpnext && cd /opt/erpnext
curl -sSfL {PWD_YML} -o pwd.yml
set +x  # keep passwords out of the console log
DBPW=$(openssl rand -hex 24)
sed -i "s/_ROOT_PASSWORD: admin/_ROOT_PASSWORD: $DBPW/; s/--db-root-password=admin/--db-root-password=$DBPW/" pwd.yml
sed -i "s/--admin-password=admin/--admin-password={start_password}/" pwd.yml
sed -i 's/- "8080:8080"/- "127.0.0.1:8080:8080"/' pwd.yml
# Caddy ends TLS: trust its X-Forwarded-Proto in nginx and gunicorn, so ERPNext makes https links (P12)
sed -i '/^  backend:/,/^  [a-z]/ s/^      DB_HOST: db$/&\\n      FORWARDED_ALLOW_IPS: "*"/; s/^      FRAPPE_SITE_NAME_HEADER: frontend$/&\\n      TRUST_UPSTREAM_FORWARDED_PROTO: "on"/' pwd.yml
test "$(grep -c 'FORWARDED_ALLOW_IPS: "\\*"\\|TRUST_UPSTREAM_FORWARDED_PROTO: "on"' pwd.yml)" = 2
test "$(grep -c ': admin$\\|=admin ' pwd.yml)" = 0  # no default password left
set -x
docker compose -p erpnext -f pwd.yml pull --quiet
docker compose -p erpnext -f pwd.yml up -d --quiet-pull

# OpenConstructionERP (published image, its own Postgres)
mkdir -p /opt/oce && cd /opt/oce
curl -sSfL {OCE_COMPOSE}docker-compose.quickstart.yml -o base.yml
curl -sSfL {OCE_COMPOSE}docker-compose.quickstart.image.yml -o image.yml
set +x
{{ echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)"; echo "JWT_SECRET=$(openssl rand -hex 32)";
   echo "OE_BIND=127.0.0.1"; echo "OE_PORT=8081"; echo "OE_ALLOWED_ORIGINS=https://{oce}"; }} > .env
chmod 600 .env
set -x
docker compose -p oce -f base.yml -f image.yml pull --quiet app postgres
docker compose -p oce -f base.yml -f image.yml up -d --no-build

# Bidwright (published images; ships a local embedding model, Ollama)
mkdir -p /opt/bidwright && cd /opt/bidwright
curl -sSfL {BIDWRIGHT_COMPOSE} -o docker-compose.yml
{{ echo "API_PUBLIC_PORT=127.0.0.1:3001"; echo "WEB_PUBLIC_PORT=127.0.0.1:3000";
   echo "NEXT_PUBLIC_API_BASE_URL=https://{bwapi}"; }} > .env
docker compose -p bidwright pull --quiet
docker compose -p bidwright up -d
{bidwright_meter()}
# ERPNext: tell Frappe its public https address, so the MCP (Claude) login links use https (P12)
cd /opt/erpnext
for i in $(seq 1 60); do
  docker compose -p erpnext -f pwd.yml exec -T backend test -f sites/frontend/site_config.json && break
  sleep 20
done
docker compose -p erpnext -f pwd.yml exec -T backend bench --site frontend set-config host_name https://{erp}
docker compose -p erpnext -f pwd.yml restart backend frontend

# Self-heal: Frappe's nginx keeps the backend's old address after a backend restart (502), and some containers
# do not come back after a reboot. Every 2 minutes: if ERPNext does not answer, start its containers and
# restart its nginx.
{WATCHDOG}df -h / ; free -m ; docker system df
echo TRIAL-SERVER-READY
"""


def _ec2():
    import boto3
    return boto3.client("ec2", region_name=REGION)


def _ssm():
    import boto3
    return boto3.client("ssm", region_name=REGION)


def _tags(kind: str) -> list:
    return [{"ResourceType": kind, "Tags": [{"Key": "Project", "Value": TAG}, {"Key": "Name", "Value": TAG}]}]


def _find(ec2) -> dict:
    """Resources made by this script, found by tag."""
    flt = [{"Name": "tag:Project", "Values": [TAG]}]
    inst = [i for r in ec2.describe_instances(Filters=flt)["Reservations"] for i in r["Instances"]
            if i["State"]["Name"] != "terminated"]
    eips = ec2.describe_addresses(Filters=flt)["Addresses"]
    sgs = ec2.describe_security_groups(Filters=flt)["SecurityGroups"]
    return {"instance": inst[0] if inst else None, "eip": eips[0] if eips else None, "sg": sgs[0] if sgs else None}


def launch() -> str:
    ec2 = _ec2()
    found = _find(ec2)
    if found["instance"]:
        raise SystemExit("already running: " + found["instance"]["InstanceId"])
    vpc = [v["VpcId"] for v in ec2.describe_vpcs()["Vpcs"] if v["IsDefault"]][0]
    sg = found["sg"]["GroupId"] if found["sg"] else ec2.create_security_group(
        GroupName=TAG, Description="ERPNext trial: web only", VpcId=vpc,
        TagSpecifications=_tags("security-group"))["GroupId"]
    if not found["sg"]:
        ec2.authorize_security_group_ingress(GroupId=sg, IpPermissions=[
            {"IpProtocol": "tcp", "FromPort": p, "ToPort": p, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]} for p in (80, 443)])
    eip = found["eip"] or ec2.allocate_address(Domain="vpc", TagSpecifications=_tags("elastic-ip"))
    host = hostname(eip["PublicIp"])
    imgs = ec2.describe_images(Owners=[UBUNTU_OWNER], Filters=[
        {"Name": "name", "Values": [UBUNTU_NAME]}, {"Name": "state", "Values": ["available"]}])["Images"]
    ami = max(imgs, key=lambda i: i["CreationDate"])["ImageId"]
    start_password = secrets.token_urlsafe(18)
    _ssm().put_parameter(Name=PARAM + "-start", Value=start_password, Type="SecureString", Overwrite=True,
                         Description="ERPNext trial one-time start-up password (replaced by rotate)")
    inst = ec2.run_instances(
        ImageId=ami, InstanceType=INSTANCE_TYPE, MinCount=1, MaxCount=1, SecurityGroupIds=[sg],
        UserData=user_data(eip["PublicIp"], start_password),
        BlockDeviceMappings=[{"DeviceName": "/dev/sda1", "Ebs": {"VolumeSize": DISK_GB, "VolumeType": "gp3"}}],
        MetadataOptions={"HttpTokens": "required"},
        TagSpecifications=_tags("instance") + _tags("volume"))["Instances"][0]
    ec2.get_waiter("instance_running").wait(InstanceIds=[inst["InstanceId"]])
    ec2.associate_address(InstanceId=inst["InstanceId"], AllocationId=eip["AllocationId"])
    print(json.dumps({"instance": inst["InstanceId"], "ami": ami, "url": "https://" + host}))
    return host


def _site() -> str:
    found = _find(_ec2())
    if not found["eip"]:
        raise SystemExit("no trial server")
    return "https://" + hostname(found["eip"]["PublicIp"])


def status() -> dict:
    found = _find(_ec2())
    out = {"instance": found["instance"]["State"]["Name"] if found["instance"] else None}
    if found["eip"]:
        url = _site()
        try:
            with urllib.request.urlopen(url + "/api/method/ping", timeout=20) as r:
                out["site"] = json.load(r).get("message")
        except (urllib.error.URLError, OSError, ValueError) as e:
            out["site"] = "not answering: " + type(e).__name__
        out["url"] = url
    print(json.dumps(out))
    return out


def _login(url: str, password: str) -> urllib.request.OpenerDirector:
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    body = json.dumps({"usr": "Administrator", "pwd": password}).encode()
    op.open(urllib.request.Request(url + "/api/method/login", body, {"Content-Type": "application/json"}), timeout=60)
    return op


def rotate() -> None:
    """Log in with the one-time password, set the real one from Parameter Store, then drop the one-time one."""
    url, ssm = _site(), _ssm()
    start = ssm.get_parameter(Name=PARAM + "-start", WithDecryption=True)["Parameter"]["Value"]
    real = ssm.get_parameter(Name=PARAM, WithDecryption=True)["Parameter"]["Value"]
    op = _login(url, start)
    body = json.dumps({"new_password": real}).encode()
    op.open(urllib.request.Request(url + "/api/resource/User/Administrator", body,
                                   {"Content-Type": "application/json"}, method="PUT"), timeout=60)
    _login(url, real)  # proves the new password works
    ssm.delete_parameter(Name=PARAM + "-start")
    print("rotated")


def _terminate(ec2, found: dict) -> None:
    if found["instance"]:
        ec2.terminate_instances(InstanceIds=[found["instance"]["InstanceId"]])
        ec2.get_waiter("instance_terminated").wait(InstanceIds=[found["instance"]["InstanceId"]])


def boot_patch(ip: str) -> str:
    """Script run at every boot by `patch`: today's Caddy config (kept only if Caddy accepts it) and the ERPNext
    watchdog. Output goes to the EC2 console log; lines that look like secrets are dropped."""
    return ("#!/bin/bash\n"
            "exec > >(grep --line-buffered -v -i -E '(pass|secret|token|key|jwt)[a-z_]*.? *[=:]' "
            "| sed 's/^/BOOTPATCH /' "
            "> /dev/console) 2>&1\n"
            + DISK_CLEAN +
            "cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak\n"
            + caddyfile(ip) +
            "if ! caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile; then\n"
            "  cp /etc/caddy/Caddyfile.bak /etc/caddy/Caddyfile && systemctl restart caddy && echo CADDY-KEPT-OLD\n"
            "fi\n"
            + WATCHDOG + OCE_DB_SYNC + bidwright_meter() +
            "sleep 90\n/usr/local/bin/erpnext-watchdog\n" + ERPNEXT_HEAL +
            "docker ps --format '{{.Names}} | {{.Status}}'\n"
            "docker logs --tail 200 oce-app-1 2>&1 | grep -i -E 'error|refused|fail|denied|timeout' | tail -15\n"
            "echo PATCH-DONE\n")


def patch() -> None:
    """Apply boot_patch to the running server without a rebuild (no shell needed): stop it, set its user-data to
    a script cloud-init runs at every boot, start it. Data and IP stay. All three apps are down for a few minutes."""
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    ec2 = _ec2()
    found = _find(ec2)
    if not (found["instance"] and found["eip"]):
        raise SystemExit("no trial server")
    msg = MIMEMultipart()
    msg.attach(MIMEText("#cloud-config\ncloud_final_modules:\n- [scripts-user, always]\n", "cloud-config"))
    msg.attach(MIMEText(boot_patch(found["eip"]["PublicIp"]), "x-shellscript"))
    iid = found["instance"]["InstanceId"]
    data = gzip.compress(msg.as_string().encode())   # EC2 takes 16 KB of user-data; cloud-init reads gzip
    if len(data) > 16384:
        raise SystemExit(f"boot patch too big: {len(data)} bytes gzipped")
    ec2.stop_instances(InstanceIds=[iid])
    ec2.get_waiter("instance_stopped").wait(InstanceIds=[iid])
    ec2.modify_instance_attribute(InstanceId=iid, UserData={"Value": data})
    ec2.start_instances(InstanceIds=[iid])
    ec2.get_waiter("instance_running").wait(InstanceIds=[iid])
    print("patched; look for PATCH-DONE in the console log")


def rebuild() -> str:
    """New server from the current start-up script; keeps the IP, so the links stay the same. Data is lost:
    run rotate, erpnext_users.py and erpnext_estimate.py again afterwards."""
    ec2 = _ec2()
    _terminate(ec2, _find(ec2))
    return launch()


def teardown() -> None:
    ec2 = _ec2()
    found = _find(ec2)
    _terminate(ec2, found)
    if found["eip"]:
        ec2.release_address(AllocationId=found["eip"]["AllocationId"])
    if found["sg"]:
        for _ in range(10):
            try:
                ec2.delete_security_group(GroupId=found["sg"]["GroupId"])
                break
            except Exception:  # still attached for a few seconds after terminate
                time.sleep(15)
    print("torn down")


if __name__ == "__main__":
    cmds = {"launch": launch, "rebuild": rebuild, "patch": patch, "status": status, "rotate": rotate, "teardown": teardown}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        raise SystemExit(__doc__)
    cmds[sys.argv[1]]()
