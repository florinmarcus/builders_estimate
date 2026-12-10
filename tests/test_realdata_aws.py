"""Pure parts of deploy/realdata_aws.py: user-data, firewall, launch arguments, plan, price. No network, no AWS."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "deploy"))
sys.path.insert(0, str(ROOT / "trial"))
import erpnext_aws  # noqa: E402
import realdata_aws as r  # noqa: E402

HOST = "estimate.1-2-3-4.sslip.io"


def _bash_ok(text, tmp_path):
    if not shutil.which("bash"):
        pytest.skip("no bash")
    f = tmp_path / "s.sh"
    f.write_text(text)
    return subprocess.run(["bash", "-n", str(f)], capture_output=True, text=True)


def test_user_data_has_no_secret_or_default_password():
    ud = r.user_data(HOST)
    # pwd.yml's "admin" defaults are replaced by values made on the server, and checked gone
    assert "s/--admin-password=admin/--admin-password=$STARTPW/" in ud
    assert "s/_ROOT_PASSWORD: admin/_ROOT_PASSWORD: $DBPW/" in ud
    assert "test \"$(grep -c ': admin$\\|=admin ' pwd.yml)\" = 0" in ud
    assert "set -x" not in ud
    # secrets come from Parameter Store or are made on the server, never written into the text
    assert r.ADMIN_PARAM in ud and r.KEY_PARAM in ud
    assert not re.search(r"(?i)(password|key)\s*[=:]\s*['\"]?[A-Za-z0-9_\-]{16,}", ud)
    assert "AKIA" not in ud


def test_user_data_is_valid_bash(tmp_path):
    res = _bash_ok(r.user_data(HOST), tmp_path)
    assert res.returncode == 0, res.stderr


def test_server_scripts_are_valid_bash(tmp_path):
    for s in (r.backup_script(), r.restore_check_script(), r.watchdog()):
        res = _bash_ok(s, tmp_path)
        assert res.returncode == 0, res.stderr


def test_user_data_pins_erpnext_and_app():
    ud = r.user_data(HOST)
    assert re.fullmatch(r"[0-9a-f]{40}", r.APP_COMMIT)
    assert re.fullmatch(r"[0-9a-f]{40}", r.FRAPPE_DOCKER_COMMIT)
    assert f"checkout --quiet {r.APP_COMMIT}" in ud
    assert r.PWD_SHA256 in ud and "sha256sum pwd.yml" in ud
    assert "install-app be_estimating" in ud
    assert "127.0.0.1:8080:8080" in ud  # ERPNext only behind Caddy
    assert "disable_signup" in ud


def test_caddy_https_and_signup_blocked():
    c = r.caddyfile(HOST)
    assert c.splitlines()[1] == HOST + " {"
    assert "Strict-Transport-Security" in c and "respond 403" in c and "sign_up" in c


def test_compose_override_mounts_app_read_only():
    o = r.compose_override()
    assert "/opt/be/src/erpnext_app:" + r.BENCH + "/apps/be_estimating:ro" in o
    for s in r.APP_SERVICES:
        assert f"  {s}: *be" in o


def test_backup_is_encrypted_twice_and_under_prefix():
    b = r.backup_script()
    assert "-pass env:BE_BACKUP_KEY" in b and "-aes-256-cbc -pbkdf2" in b
    assert "--sse AES256" in b and r.BACKUP_PREFIX in b
    assert "BACKUP-OK" in b
    assert f"{r.BACKUP_CRON} root /usr/local/bin/be-backup" in r.user_data(HOST)


def test_restore_check_prints_counts_only_and_cleans_up():
    s = r.restore_check_script()
    assert "restore-check.local" in s and "drop-site" in s and "trap cleanup EXIT" in s
    assert "RESTORE-CHECK $d=$n" in s


def test_firewall_web_only():
    rules = r.sg_rules()
    assert sorted(x["FromPort"] for x in rules) == [80, 443]
    assert all(x["FromPort"] == x["ToPort"] for x in rules)
    assert 22 not in [x["FromPort"] for x in rules]


def test_launch_spec_hardened():
    s = r.launch_spec("ami-1", "sg-1", HOST)
    ebs = s["BlockDeviceMappings"][0]["Ebs"]
    assert ebs["Encrypted"] is True and ebs["VolumeType"] == "gp3" and ebs["VolumeSize"] == r.DISK_GB
    assert s["MetadataOptions"]["HttpTokens"] == "required"
    assert s["MetadataOptions"]["HttpPutResponseHopLimit"] == 1
    assert "KeyName" not in s
    assert s["IamInstanceProfile"] == {"Name": r.PROFILE}
    assert s["DisableApiTermination"] is True
    assert s["SecurityGroupIds"] == ["sg-1"]


def test_tags_differ_from_trial():
    assert r.TAG != erpnext_aws.TAG
    vals = {t["Value"] for spec in r.tags("instance") for t in spec["Tags"]}
    assert r.TAG in vals and erpnext_aws.TAG not in vals
    assert r.PARAMS.startswith("/builders-lab/realdata/")


def test_monthly_prices():
    m = r.monthly()
    assert m["usd"] == 69.45 and m["gbp"] == 53.23
    assert r.monthly(term="reserved-1y")["usd"] == 46.46
    assert r.monthly("t3a.medium")["usd"] == 38.43


def test_plan_makes_nothing_and_shows_price():
    p = r.plan()
    assert "Nothing made" in p and "$69.45 = £53.23" in p
    assert "tcp 80, 443 only" in p and r.TAG in p


def test_markers_keep_only_marker_lines():
    out = "noise\nBACKUP-OK be-x.tar.gz.enc 10 bytes\nsecret row\n RESTORE-CHECK Estimate=3\n"
    assert r.markers(out) == ["BACKUP-OK be-x.tar.gz.enc 10 bytes", "RESTORE-CHECK Estimate=3"]


def test_hostname():
    assert r.hostname("1.2.3.4") == HOST


def test_teardown_needs_yes():
    with pytest.raises(SystemExit):
        r.teardown(yes=False)
