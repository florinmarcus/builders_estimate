"""ERPNext v16 trial server on AWS (W1.7). Mock data only; one EC2, thrown away after the trial.

  python3 trial/erpnext_aws.py launch     # fixed IP, firewall group, server; prints the web address
  python3 trial/erpnext_aws.py status     # server state and whether the site answers
  python3 trial/erpnext_aws.py rotate     # swap the start-up password for the one in Parameter Store
  python3 trial/erpnext_aws.py teardown   # delete server, IP and group (by tag)

Needs boto3 and AWS keys in the environment. Secrets are never printed: the admin password lives in Parameter
Store (PARAM). The start-up password in the user-data is one-time and is replaced by `rotate`.
"""
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

TAG = "builders-estimate-erpnext-trial"
REGION = "eu-west-2"
INSTANCE_TYPE = "t3.large"  # 2 vCPU, 8 GB; ERPNext wants about 8 GB
DISK_GB = 60
PARAM = "/builders-lab/erpnext-trial/admin-password"
UBUNTU_OWNER = "099720109477"  # Canonical
UBUNTU_NAME = "ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"
PWD_YML = "https://raw.githubusercontent.com/frappe/frappe_docker/main/pwd.yml"


def hostname(ip: str) -> str:
    """Public name for the server: sslip.io maps it to the IP, so Caddy can get an HTTPS certificate."""
    return "erpnext." + ip.replace(".", "-") + ".sslip.io"


def user_data(host: str, start_password: str) -> str:
    """Start-up script: Docker + Frappe's official pwd.yml (ERPNext v16), Caddy in front for HTTPS.

    ERPNext listens on 127.0.0.1:8080 only; the database password is made on the server and never leaves it.
    """
    return f"""#!/bin/bash
set -euxo pipefail
(while true; do echo "DISKWATCH $(df -h / | tail -1) $(du -sh /var/lib/docker /var/log /var/cache 2>/dev/null | tr '\\n' ' ')" > /dev/console; sleep 30; done) &
export DEBIAN_FRONTEND=noninteractive
growpart /dev/nvme0n1 1 || true
resize2fs /dev/nvme0n1p1 || true
df -h / > /dev/console; lsblk > /dev/console
apt-get -qq update
apt-get -qq install -y docker.io docker-compose-v2 caddy openssl curl
systemctl enable --now docker
mkdir -p /opt/erpnext && cd /opt/erpnext
curl -sSfL {PWD_YML} -o pwd.yml
set +x  # keep passwords out of the console log
DBPW=$(openssl rand -hex 24)
sed -i "s/_ROOT_PASSWORD: admin/_ROOT_PASSWORD: $DBPW/; s/--db-root-password=admin/--db-root-password=$DBPW/" pwd.yml
test "$(grep -c ': admin$\\|=admin ' pwd.yml)" = 0  # no default password left
sed -i "s/--admin-password=admin/--admin-password={start_password}/" pwd.yml
sed -i 's/- "8080:8080"/- "127.0.0.1:8080:8080"/' pwd.yml
set -x
df -h /
docker compose -p erpnext -f pwd.yml pull --quiet
docker compose -p erpnext -f pwd.yml up -d --quiet-pull
df -h / ; docker system df
cat > /etc/caddy/Caddyfile <<'EOF'
{host} {{
    reverse_proxy 127.0.0.1:8080
}}
EOF
systemctl restart caddy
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
        UserData=user_data(host, start_password),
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


def teardown() -> None:
    ec2 = _ec2()
    found = _find(ec2)
    if found["instance"]:
        ec2.terminate_instances(InstanceIds=[found["instance"]["InstanceId"]])
        ec2.get_waiter("instance_terminated").wait(InstanceIds=[found["instance"]["InstanceId"]])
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
    cmds = {"launch": launch, "status": status, "rotate": rotate, "teardown": teardown}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        raise SystemExit(__doc__)
    cmds[sys.argv[1]]()
