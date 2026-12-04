"""Tests for the ERPNext AWS start-up script (no AWS calls)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trial"))
import erpnext_aws  # noqa: E402


def test_hostname_maps_ip_to_sslip():
    assert erpnext_aws.hostname("18.1.2.3") == "erpnext.18-1-2-3.sslip.io"


def test_user_data_binds_localhost_and_replaces_default_passwords():
    ud = erpnext_aws.user_data("erpnext.1-2-3-4.sslip.io", "start123")
    assert ud.startswith("#!/bin/bash")
    assert "127.0.0.1:8080:8080" in ud
    assert "--admin-password=start123" in ud
    assert "_ROOT_PASSWORD: $DBPW" in ud  # MYSQL_ and MARIADB_ both
    assert "erpnext.1-2-3-4.sslip.io {" in ud


def test_mock_users_use_reserved_domain_and_cover_the_commercial_team():
    import erpnext_users
    emails = [erpnext_users.email(k) for k in erpnext_users.USERS]
    assert all(e.endswith("@example.invalid") for e in emails)
    for role in ("commercial.manager", "qs", "estimator", "buyer", "procurement.manager", "learning.agent"):
        assert role in erpnext_users.USERS
