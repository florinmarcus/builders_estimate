"""Tests for the OCE trial users and mock job (no network, no AWS)."""
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trial"))
import oce_users  # noqa: E402


def test_users_cover_the_commercial_team_with_reserved_emails_and_valid_roles():
    for key in ("trial.admin", "commercial.manager", "qs", "estimator", "assistant.estimator1",
                "assistant.estimator2", "buyer", "procurement.manager"):
        assert key in oce_users.USERS
    for key, (name, role, project_role) in oce_users.USERS.items():
        assert oce_users.email(key).endswith("@example.com")
        assert "(mock)" in name
        assert role in oce_users.OCE_ROLES and project_role in oce_users.PROJECT_ROLES
    assert oce_users.USERS[oce_users.ADMIN][1] == "admin"


def test_new_password_meets_the_site_policy():
    for _ in range(50):
        pw = oce_users.new_password()
        assert len(pw) >= 12 and any(c.isalpha() for c in pw) and any(c.isdigit() for c in pw)


def test_mock_job_lines_are_marked_mock_and_priced():
    lines = [line for _, _, ls in oce_users.SECTIONS for line in ls]
    assert len({o for o, *_ in lines}) == len(lines)
    for _, desc, unit, qty, rate in lines:
        assert "(mock)" in desc and unit in {"m2", "m", "nr"} and qty > 0 and Decimal(rate) > 0
    assert all("(mock)" in m[0] for m in oce_users.MARKUPS)
    assert "(mock)" in oce_users.ASSEMBLY[1]


def test_rate_build_up_adds_up():
    total = sum(Decimal(str(q)) * Decimal(c) for _, _, _, q, c in oce_users.COMPONENTS)
    assert total == Decimal("37.44")
