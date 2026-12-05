"""Tests for the Bidwright trial users and mock bid (W1.12). No network, no AWS."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trial"))
import bidwright_bid  # noqa: E402
import bidwright_users  # noqa: E402


def test_users_cover_the_commercial_team_with_bidwright_roles():
    keys = set(bidwright_users.USERS)
    assert keys == {"admin", "commercial.manager", "qs", "estimator", "assistant.estimator1",
                    "assistant.estimator2", "buyer", "procurement.manager"}
    assert {role for _, role in bidwright_users.USERS.values()} <= {"admin", "estimator", "viewer"}
    assert all(name.endswith("(mock)") for name, _ in bidwright_users.USERS.values())
    assert all(bidwright_users.email(k).endswith("@example.com") for k in keys)


def test_plan_creates_missing_users_updates_existing_and_skips_the_first_admin():
    stored = {bidwright_users.email(k): "pw-" + k for k in bidwright_users.USERS}
    existing = [{"id": "u1", "email": "QS@example.com"}, {"id": "u0", "email": "admin@example.com"}]
    steps = {key: (action, payload) for action, key, payload in bidwright_users.plan(stored, existing)}
    assert "admin" not in steps
    assert steps["qs"][0] == "update" and steps["qs"][1]["id"] == "u1"
    assert steps["buyer"] == ("create", {"email": "buyer@example.com", "name": "Buyer (mock)", "role": "viewer",
                                         "password": "pw-buyer"})


def test_load_passwords_keeps_stored_ones_and_makes_the_rest():
    class FakeSsm:
        class exceptions:
            class ParameterNotFound(Exception):
                pass

        def get_parameter(self, **_):
            return {"Parameter": {"Value": '{"qs@example.com": "kept"}'}}

    out = bidwright_users.load_passwords(FakeSsm())
    assert out["qs@example.com"] == "kept"
    assert len(out) == len(bidwright_users.USERS)
    assert all(len(v) >= 20 for k, v in out.items() if k != "qs@example.com")


def test_mock_bid_sums_match_the_live_quote():
    # Seen on the live site, 5 Dec 2026: cost 22,925.40, total 26,245.00, 308.4 hours.
    t = bidwright_bid.totals()
    assert round(bidwright_bid.assembly_rate(), 2) == 14.39  # 3.70 + 1.07 + 6.72 + 2.90 per m2
    assert t["direct"] == 22925.41  # the site rounds each assembly line first: 22,925.40
    assert t["Overheads"] == 1834.03 and t["Profit"] == 1485.57
    assert abs(t["total"] - 26245.00) < 0.02
    hours = sum(q * bidwright_bid.LABOUR_UNITS[code][2] for kind, _, q, _, code, _ in bidwright_bid.LINES
                if kind == "labour")
    assert round(hours, 1) == 308.4
