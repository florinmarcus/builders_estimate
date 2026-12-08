"""request.json and estimate.json checks (src/builders_estimate/schema.py): valid passes, each check fails."""
import json
from decimal import Decimal as D

import pytest

from builders_estimate import schema
from eval_fixtures import candidate, request, sent


def dump(doc, path):
    path.write_text(json.dumps(doc, default=float))
    return path


def test_valid_files_pass():
    assert schema.check_request(request()) == []
    assert schema.check_estimate(sent()) == []
    assert schema.check_estimate(candidate()) == []


def test_load_json_reads_money_as_decimal(tmp_path):
    doc = schema.load_json(dump(sent(), tmp_path / "s.json"))
    assert isinstance(doc["totals"]["net_total"], D)
    assert schema.check_estimate(doc) == []


def test_schemas_use_only_known_keywords():
    def walk(node):
        if isinstance(node, dict):
            if "type" in node or "enum" in node or "properties" in node:
                assert set(node) <= schema.KEYWORDS | schema.ANNOTATIONS, sorted(set(node))
            for k, v in node.items():
                if k == "properties":
                    for sub in v.values():
                        walk(sub)
                elif k == "items":
                    walk(v)
    for name in schema.NAMES:
        walk(schema.load_schema(name))
    with pytest.raises(ValueError, match="does not know"):
        schema.check_shape(1, {"type": "number", "maximum": 3})
    with pytest.raises(ValueError, match="unknown schema"):
        schema.load_schema("quote.v1")


@pytest.mark.parametrize("change, expect", [
    (lambda d: d.pop("totals"), "missing required field 'totals'"),
    (lambda d: d.update(extra=1), "unknown field 'extra'"),
    (lambda d: d.update(schema="estimate.v2"), "is not one of estimate.v1"),
    (lambda d: d["lines"][0].update(qty="100"), "lines[0].qty: should be number"),
    (lambda d: d["lines"][0].update(qty=True), "lines[0].qty: should be number, not bool"),
    (lambda d: d["lines"][0].update(qty=D("-1")), "lines[0].qty: -1 is below 0"),
    (lambda d: d["lines"][0].update(unit="sqm"), "lines[0].unit: 'sqm' is not one of"),
    (lambda d: d["lines"][0].update(description=""), "lines[0].description: is empty"),
    (lambda d: d["estimate"].update(request="job one"), "does not match"),
    (lambda d: d["estimate"].update(version=D("1.5")), "estimate.version: should be integer"),
    (lambda d: d.update(lines=[]), "lines: needs at least 1 entries"),
])
def test_estimate_shape_checks_fail(change, expect):
    doc = sent()
    change(doc)
    problems = schema.check_estimate(doc)
    assert any(expect in p for p in problems), problems


def test_estimate_sums_and_refs():
    doc = sent()
    doc["lines"][1]["ref"] = "1/A"
    assert schema.check_estimate(doc) == ["lines: ref '1/A' is used more than once"]

    doc = sent()
    doc["lines"][0]["total"] = D("3000.02")
    doc["totals"]["lines"] = D("5000.02")
    assert schema.check_estimate(doc)[0].startswith("lines 1/A: total 3000.02 is not qty")

    doc = sent()
    doc["totals"]["lines"] = D("5000.50")
    doc["totals"]["net_total"] = D("6000.50")
    assert schema.check_estimate(doc) == ["totals.lines 5000.50 is not the sum of line totals 5000.00"]

    doc = sent()
    doc["totals"]["net_total"] = D("6000.02")
    assert schema.check_estimate(doc) == ["totals.net_total 6000.02 is not lines + prelims + overheads + profit 6000.00"]

    doc = candidate()
    doc["labour"][0]["total"] = D("301")
    doc["materials"][0]["order_qty"] = D("190")
    doc["estimate"]["rates_as_at"] = "2026-02-30"
    assert schema.check_estimate(doc) == ["estimate.rates_as_at: '2026-02-30' is not a real date",
                                          "labour drylining (mock): total 301 is not hours x rate",
                                          "materials board (mock): order qty 190 is below net qty 200"]


def test_within_a_penny_passes():
    doc = sent()
    doc["lines"][0]["total"] = D("3000.01")
    doc["totals"]["net_total"] = D("6000.01")
    assert schema.check_estimate(doc) == []


def test_request_checks_fail():
    doc = request()
    doc["items"][1]["ref"] = "1/A"
    assert "items: ref '1/A' is used more than once" in schema.check_request(doc)

    doc = request()
    doc["mapping"].append({"item": "9/Z", "system": "EST-X", "confidence": "sure"})
    doc["unpriced"].append({"item": "1/A", "reason": "test"})
    doc["items"][0]["document"] = "spec.pdf"
    doc["request"]["return_by"] = "2026-13-01"
    assert schema.check_request(doc) == [
        "request.return_by: '2026-13-01' is not a real date",
        "items 1/A: document 'spec.pdf' is not in documents",
        "mapping: item '9/Z' is not in items",
        "item '1/A' is both mapped and unpriced",
    ]

    doc = request()
    doc["unpriced"] = []
    assert schema.check_request(doc) == ["items 1/E: neither mapped to a system nor listed as unpriced",
                                         "items 1/E: has no qty, so it must be listed as unpriced"]

    doc = request()
    doc["request"]["case"] = "D"
    doc["documents"][0]["sha256"] = "abc"
    problems = schema.check_request(doc)
    assert any("request.case: 'D' is not one of A, B, C" in p for p in problems)
    assert any("documents[0].sha256" in p for p in problems)


def test_estimate_against_request():
    assert schema.check_estimate_against_request(sent(), request()) == []
    assert schema.check_estimate_against_request(candidate(), request()) == [
        "lines 1/D: not an item in the request", "items 1/C: mapped but has no estimate line"]
    other = sent()
    other["estimate"].update(request="J-902", case="A")
    assert len(schema.check_estimate_against_request(other, request())) == 2


def test_check_file_and_cli(tmp_path, capsys):
    good = dump(request(), tmp_path / "r.json")
    bad = tmp_path / "b.json"
    bad.write_text('{"schema": "quote.v1"}')
    assert schema.check_file(good) == []
    assert schema.check_file(bad) == ["schema field is 'quote.v1'; expected one of request.v1, estimate.v1, mapping.v1, jobs.v1, schedule.v1, scope.v1, bill_layout.v1, "
                                    "bill_layout.v2, request.v2, schedule.v2"]
    assert schema.check_file(tmp_path / "missing.json")[0].startswith("cannot read")
    assert schema.main([str(good)]) == 0
    assert schema.main([str(good), str(bad)]) == 1
    assert "b.json: 1 problem(s)" in capsys.readouterr().out


@pytest.mark.parametrize("word", ["NaN", "Infinity", "-Infinity"])
def test_nan_and_infinity_are_refused_at_load(tmp_path, word):
    """W2.16: NaN passed load_json and crashed check_estimate's penny check with decimal.InvalidOperation."""
    path = tmp_path / "e.json"
    path.write_text('{"schema": "estimate.v1", "totals": {"net_total": %s}}' % word)
    with pytest.raises(ValueError, match=f"{word} is not a number"):
        schema.load_json(path)
    assert schema.check_file(path) == [f"cannot read: {path}: {word} is not a number (NaN and Infinity are refused)"]
