"""Tests for golden/key.py with a made-up quote (mock data only)."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "golden"))
import key  # noqa: E402


def _line(i, amount, **kw):
    ln = {"line_id": f"Drylining!R{i}", "source": {"file": "quote.xlsx", "sheet": "Drylining", "row": i},
          "section": "Drylining", "storey": "Ground", "type_code": "WT-01", "type_sheet": "A-500",
          "type_revision": "P02", "description": "Mock partition, 2 x 12.5 mm board each side", "layer": None,
          "unit": "m2", "qty": "100", "rate": "30", "amount": amount, "fit": "a", "kind": "measured",
          "position": "in_total", "note": None}
    ln.update(kw)
    return ln


def _key():
    return {"schema": "answer_key.v0", "job": "mock-a", "version": 1,
            "quote": {"file": "quote/mock.xlsx", "sha256": "0" * 64, "sheet_total_cell": "Summary!F20"},
            "sweet_spot": {"drawing_state": "2026-01-15", "input_view": [{"key": "input/A-500.pdf",
                                                                          "sha256": "1" * 64, "revision": "P02"}]},
            "totals": {"total": "3500.00"}, "built": {"commit": "abc1234"},
            "lines": [_line(10, "3000"),
                      _line(11, "500", unit="week", qty="2", rate="250", kind="running", type_code=None,
                            description="Preliminaries"),
                      _line(12, "200", position="below_line", fit="c", qty="2", rate="100", unit="nr"),
                      _line(13, None, position="rate_only", qty=None, unit="nr", rate="45", kind="allowance")]}


def test_a_good_key_is_valid_and_reconciles():
    assert key.check(_key()) == []


def test_lines_must_add_up_to_the_quote_total():
    k = _key()
    k["totals"]["total"] = "3700.00"  # as if the below-the-line extra were counted
    assert any("add up to 3500" in p for p in key.check(k))


def test_qty_times_rate_must_match_amount():
    k = _key()
    k["lines"][0]["qty"] = "90"
    assert any("qty x rate" in p for p in key.check(k))


def test_labels_units_ids_and_sources_are_checked():
    k = _key()
    bad = copy.deepcopy(k["lines"][0])
    bad.update(fit="e", kind="guess", position="maybe", unit="sqft")
    bad["source"] = {"file": "quote.xlsx"}
    k["lines"].append(bad)  # also a duplicate line_id
    probs = " | ".join(key.check(k))
    for word in ["fit='e'", "kind='guess'", "position='maybe'", "unit 'sqft'", "duplicate line_id",
                 "source needs"]:
        assert word in probs, word


def test_rate_only_lines_carry_no_amount_and_money_is_exact():
    k = _key()
    k["lines"][3]["amount"] = "45"
    assert any("rate_only" in p for p in key.check(k))
    assert key.money("0.1") + key.money("0.2") == key.money("0.3")  # Decimal, not float


class _S3:
    def __init__(self):
        self.o = {}

    def head_object(self, Bucket, Key):
        if Key not in self.o:
            raise KeyError(Key)
        return {}

    def put_object(self, Bucket, Key, Body, **kw):
        self.o[Key] = Body


def test_publish_is_write_once_and_git_index_has_no_job_name(tmp_path):
    s3, idx = _S3(), tmp_path / "index.json"
    assert key.publish(_key(), s3, "b", idx) == "golden/mock-a/v1/key.json"
    try:
        key.publish(_key(), s3, "b", idx)
        raise AssertionError("second publish of v1 must fail")
    except FileExistsError:
        pass
    k2 = _key()
    k2["version"] = 2
    key.publish(k2, s3, "b", idx)
    text = idx.read_text()
    assert "mock-a" not in text and text.count('"version"') == 2


def test_publish_refuses_an_invalid_key(tmp_path):
    k = _key()
    k["totals"]["total"] = "1"
    try:
        key.publish(k, _S3(), "b", tmp_path / "i.json")
        raise AssertionError("must refuse")
    except ValueError as e:
        assert "add up" in str(e)


def test_score_field_optional_and_only_on_a_lines():
    k = _key()
    assert key.check(k) == []
    k["lines"][0]["score"] = "no_type"
    k["lines"][0]["fit"] = "a"
    assert key.check(k) == []
    k["lines"][0]["score"] = "half"
    assert any("score=" in p for p in key.check(k))
    k["lines"][0]["score"] = "no_qty"
    k["lines"][0]["fit"] = "c"
    assert any("narrows" in p for p in key.check(k))
