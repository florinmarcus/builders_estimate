"""Tests for the ERPNext AWS start-up script (no AWS calls)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trial"))
import erpnext_aws  # noqa: E402


def test_hostname_maps_ip_to_sslip():
    assert erpnext_aws.hostname("18.1.2.3") == "erpnext.18-1-2-3.sslip.io"


def test_user_data_binds_localhost_and_replaces_default_passwords():
    ud = erpnext_aws.user_data("1.2.3.4", "start123")
    assert ud.startswith("#!/bin/bash")
    assert "127.0.0.1:8080:8080" in ud
    assert "--admin-password=start123" in ud
    assert "_ROOT_PASSWORD: $DBPW" in ud  # MYSQL_ and MARIADB_ both
    assert "erpnext.1-2-3-4.sslip.io {" in ud


def test_mock_users_use_reserved_domain_and_cover_the_commercial_team():
    import erpnext_users
    emails = [erpnext_users.email(k) for k in erpnext_users.USERS]
    assert all(e.endswith("@example.com") for e in emails)
    for role in ("commercial.manager", "qs", "estimator", "buyer", "procurement.manager", "learning.agent"):
        assert role in erpnext_users.USERS


def test_user_data_serves_all_three_apps_on_localhost_and_is_valid_bash():
    import subprocess
    ud = erpnext_aws.user_data("1.2.3.4", "start123")
    assert "erpnext.1-2-3-4.sslip.io {\n    reverse_proxy 127.0.0.1:8080" in ud
    caddy = erpnext_aws.caddyfile("1.2.3.4")
    bw = caddy[caddy.index("bidwright.1-2-3-4"):caddy.index("bidwright-api.1-2-3-4")]
    assert "handle /api/* {\n        reverse_proxy 127.0.0.1:3001" in bw  # web app calls its API on its own host
    assert "reverse_proxy 127.0.0.1:3000" in bw
    assert caddy.count("handle /api/auth/signup* {\n        respond 403") == 2  # open sign-up refused
    oce = caddy[caddy.index("oce.1-2-3-4"):caddy.index("bidwright.1-2-3-4")]
    assert "handle /api/v1/users/auth/demo-login* {\n        respond 403" in oce  # password-free admin login
    assert "reverse_proxy 127.0.0.1:8081" in oce
    assert "OE_BIND=127.0.0.1" in ud and "API_PUBLIC_PORT=127.0.0.1:3001" in ud
    assert "set-config host_name https://erpnext.1-2-3-4.sslip.io" in ud
    assert subprocess.run(["bash", "-n"], input=ud, text=True).returncode == 0


def test_user_data_trusts_caddy_https_header_for_oauth_links():
    ud = erpnext_aws.user_data("1.2.3.4", "start123")
    assert 'FORWARDED_ALLOW_IPS: "*"' in ud  # gunicorn trusts nginx's X-Forwarded-Proto
    assert 'TRUST_UPSTREAM_FORWARDED_PROTO: "on"' in ud  # nginx keeps Caddy's https


def test_user_data_installs_erpnext_watchdog():
    ud = erpnext_aws.user_data("1.2.3.4", "start123")
    assert "/etc/cron.d/erpnext-watchdog" in ud
    assert "-w '%{http_code}'" in ud and "restart frontend" in ud


def test_boot_patch_keeps_old_caddy_config_if_invalid_and_is_valid_bash():
    import subprocess
    bp = erpnext_aws.boot_patch("1.2.3.4")
    assert "caddy validate" in bp and "Caddyfile.bak /etc/caddy/Caddyfile" in bp
    assert "/etc/cron.d/erpnext-watchdog" in bp
    assert subprocess.run(["bash", "-n"], input=bp, text=True).returncode == 0


def test_boot_patch_resyncs_oce_db_password_from_env_on_the_server():
    bp = erpnext_aws.boot_patch("1.2.3.4")
    assert ". /opt/oce/.env" in bp and "ALTER USER oe PASSWORD" in bp
    assert "docker exec -i oce-postgres-1 psql" in bp  # stdin, so the password is not on a command line
