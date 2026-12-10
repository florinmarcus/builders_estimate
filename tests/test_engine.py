"""Build-up engine (src/builders_estimate/engine.py, W2.6): reproduces the trial model's J-002 net, waste and pack
rounding, Decimal pennies, schema checks, a trace for every number, and scores on the mock jobs. Made-up data only."""
import copy
import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from builders_estimate import engine as en
from builders_estimate import evals as ev
from builders_estimate import score as sc
from builders_estimate.schema import check_estimate, check_estimate_against_request, load_json

ROOT = Path(__file__).resolve().parents[1]
RATES = ROOT / "evals" / "rates.mock.v1.json"
PRELIMS = ROOT / "evals" / "prelims.mock.v1.json"


@pytest.fixture(scope="module")
def mock():
    return ev.load_mock()


@pytest.fixture(scope="module")
def lib():
    return load_json(RATES)


@pytest.fixture(scope="module")
def pre():
    return load_json(PRELIMS)


def job(mock, job_id):
    return copy.deepcopy(next(j for j in mock["jobs"] if j["id"] == job_id))


def reread(est):
    """The estimate as it is on disk: through our JSON writer and back, numbers as Decimal."""
    return json.loads(en.dumps(est), parse_float=D)


def tiny_lib(**markups):
    """A small made-up library for rule tests."""
    mk = {"overheads_pct": 0, "profit_pct": 0, "show": "in rates"} | markups
    return {"schema": "rates.v1", "name": "test", "version": 1, "priced_on": "2026-12-01", "note": "made up",
            "markups": mk, "prelims_default_pct": 0,
            "resources": [
                {"code": "B", "name": "board (test)", "kind": "material", "unit": "m2", "price": D("3.20"),
                 "pack": D("2.88"), "pack_name": "sheet"},
                {"code": "S", "name": "sundry (test)", "kind": "material", "unit": "m2", "price": D("0.333")},
                {"code": "L", "name": "labour (test)", "kind": "labour", "unit": "hour", "price": 30},
                {"code": "P", "name": "tower hire (test)", "kind": "plant", "unit": "week", "price": D("12.5")},
                {"code": "SC", "name": "fire stopping by others (test)", "kind": "subcontract", "unit": "m2",
                 "price": 4}],
            "systems": [{"code": "SYS", "name": "test system", "unit": "m2", "version": 1, "lines": [
                {"resource": "B", "qty_per_unit": 2, "waste_pct": 10},
                {"resource": "S", "qty_per_unit": 1},
                {"resource": "L", "qty_per_unit": D("0.5")},
                {"resource": "P", "qty_per_unit": D("0.01")},
                {"resource": "SC", "qty_per_unit": 1}]}]}


def tiny_request(qty=100):
    return {"schema": "request.v1",
            "request": {"id": "J-900", "case": "B", "return_by": "2026-12-01", "vat_treatment": "standard"},
            "documents": [], "items": [{"ref": "1", "source": "bill", "description": "test item", "qty": qty,
                                        "unit": "m2"}],
            "mapping": [{"item": "1", "system": "SYS", "confidence": "sure"}], "unpriced": []}


# ---- the trial model's job -------------------------------------------------------------------------------------

def test_j002_reproduces_the_trial_model_net(mock, lib, pre):
    """ADR 0026: rates to 3 decimals, so 47p over the trial model's 2 dp rates (£36,437.54)."""
    est = en.price(job(mock, "J-002")["request"], lib, pre)
    assert est["totals"]["net_total"] == D("36438.01")
    assert est["totals"]["lines"] == D("29569.21")
    assert est["totals"]["prelims"] == D("6868.80")
    assert (est["totals"]["overheads"], est["totals"]["profit"]) == (0, 0)


def test_j002_rates_match_the_trial_model_line_by_line(mock, lib, pre):
    from trial import estimate_model as tm  # the test may read the trial; the engine never imports it
    trial = {u["item"]: D(str(u["sell_rate"])) for u in (tm.build_up(i) for i in tm.ITEMS)}
    est = en.price(job(mock, "J-002")["request"], lib, pre)
    # ADR 0026: the engine keeps 3 decimals; to the penny each rate is the trial's
    assert {ln["system"]: en.money(ln["unit_rate"]) for ln in est["lines"]} == trial
    assert D(str(tm.estimate()["net_total"])) == D("36437.54")


def test_j002_packs_match_the_trial_model(mock, lib, pre):
    from trial import estimate_model as tm
    trial = {o["resource"]: o for o in tm.material_orders()}
    est = en.price(job(mock, "J-002")["request"], lib, pre)
    for m in est["materials"]:
        code = m["resource"].split()[0]
        if code == "MAT-PAINT":  # per 10 litre tub here, per litre in the trial: same money, packs x 10
            assert m["order_qty"] * 10 == D(str(trial[code]["order_qty"]))
            continue
        assert m["order_qty"] == D(str(trial[code]["order_qty"])), code


def test_j002_is_scored_equal_to_the_sent_estimate(mock, lib, pre):
    j = job(mock, "J-002")
    s = sc.score(reread(en.price(j["request"], lib, pre)), j["sent"])
    assert (round(s.price_delta_pct, 2), s.matched, s.missed, s.extra, round(s.rate_delta_pct, 2)) == \
        (0, 5, 0, 0, D("0.01"))  # ADR 0026: 3 dp rates vs the sent 2 dp rates


# ---- rules ------------------------------------------------------------------------------------------------------

def test_waste_goes_into_the_rate_and_packs_are_rounded_up_per_job():
    est = en.price(tiny_request(100), tiny_lib(), None)
    board = next(m for m in est["materials"] if m["resource"].startswith("B "))
    assert board["net_qty"] == D("200.000")
    assert board["waste_pct"] == D("10.00")
    # 220 m2 with waste / 2.88 m2 a sheet = 76.39 -> 77 sheets = 221.76 m2
    assert board["order_qty"] == D("221.760")
    assert board["total"] == D("709.63")
    sundry = next(m for m in est["materials"] if m["resource"].startswith("S "))
    assert sundry["order_qty"] == sundry["net_qty"] == D("100.000") and "pack_name" not in sundry


def test_packs_are_summed_over_the_job_before_rounding():
    req = tiny_request(1)
    req["items"].append({"ref": "2", "source": "bill", "description": "second", "qty": 1, "unit": "m2"})
    req["mapping"].append({"item": "2", "system": "SYS", "confidence": "sure"})
    est = en.price(req, tiny_lib(), None)
    board = next(m for m in est["materials"] if m["resource"].startswith("B "))
    assert board["order_qty"] == D("5.760")  # 2.2 + 2.2 = 4.4 m2 -> 2 sheets
    # 1.32 m2 each would be 1 sheet each (2) if rounded per line; 2.64 m2 together is 1 sheet
    req["items"][0]["qty"] = req["items"][1]["qty"] = D("0.6")
    est = en.price(req, tiny_lib(), None)
    board = next(m for m in est["materials"] if m["resource"].startswith("B "))
    assert board["order_qty"] == D("2.880")


def test_packs_needed():
    assert en.packs_needed(D("0"), D("2.88")) == 0
    assert en.packs_needed(D("2.88"), D("2.88")) == 1
    assert en.packs_needed(D("2.8801"), D("2.88")) == 2
    assert en.packs_needed(D("156.75"), D("10")) == 16
    with pytest.raises(ValueError):
        en.packs_needed(D("1"), D("0"))


def test_money_rounds_half_up_to_the_penny():
    assert en.money(D("0.125")) == D("0.13")
    assert en.money(D("0.124999")) == D("0.12")
    assert en.money(D("2.675")) == D("2.68")  # 2.675 as a float rounds down; as Decimal half up it is 2.68
    assert en.D(0.1) + en.D(0.2) == D("0.3")


def test_rate_is_rounded_once_then_line_total_to_the_penny():
    req = tiny_request(D("12.5"))
    est = en.price(req, tiny_lib(), None)
    ln = est["lines"][0]
    # cost per unit: 2 x 1.1 x 3.20 + 0.333 + 0.5 x 30 + 0.01 x 12.5 + 4 = 26.498 (3 decimals, ADR 0026)
    assert ln["unit_rate"] == D("26.498")
    assert ln["total"] == D("331.23")  # 12.5 x 26.498 = 331.225 -> 331.23, half up
    assert ln["materials_per_unit"] == D("7.37") and ln["labour_per_unit"] == D("15.00")
    assert ln["labour_hours_per_unit"] == D("0.500")


def test_markups_in_rates_and_apart():
    inr = en.price(tiny_request(100), tiny_lib(overheads_pct=8, profit_pct=6), None)
    # 26.498 x 1.08 x 1.06 = 30.33491... -> 30.335
    assert inr["lines"][0]["unit_rate"] == D("30.335")
    assert (inr["totals"]["overheads"], inr["totals"]["profit"]) == (0, 0)
    apart = en.price(tiny_request(100), tiny_lib(overheads_pct=8, profit_pct=6, show="apart"), None)
    t = apart["totals"]
    assert apart["lines"][0]["unit_rate"] == D("26.498") and t["lines"] == D("2649.80")
    assert t["overheads"] == D("211.98") and t["profit"] == D("171.71")
    assert t["net_total"] == D("3033.49")
    assert check_estimate(reread(apart)) == []


def test_prelims_default_rule_when_the_job_has_none(mock, lib):
    est = en.price(job(mock, "J-002")["request"], lib, None)
    # 20% of measured cost, marked up: a question asks the estimator to set the job's own
    assert est["totals"]["prelims"] > 0
    assert any("prelims" in q["text"] for q in est["questions"])


def test_unknown_system_becomes_a_question_not_a_crash():
    req = tiny_request()
    req["items"].append({"ref": "2", "source": "bill", "description": "other", "qty": 1, "unit": "m2"})
    req["mapping"].append({"item": "2", "system": "NOPE", "confidence": "guess"})
    est = en.price(req, tiny_lib(), None)
    assert [ln["ref"] for ln in est["lines"]] == ["1"]
    assert any("NOPE" in q["text"] for q in est["questions"])
    assert check_estimate_against_request(est, req) == ["items 2: mapped but has no estimate line"]
    # W2.16: never dropped silently: a "not priced" entry the quote lists
    assert {"item": "2", "kind": "not priced",
            "text": "other: not priced in this draft (mapped, but system NOPE is not in the library test v1)"} in \
        est["assumptions"]


def test_bad_inputs_are_refused():
    lib = tiny_lib()
    lib["systems"][0]["lines"].append({"resource": "L", "qty_per_unit": 1, "waste_pct": 5})
    lib["resources"].append({"code": "B", "name": "dup", "kind": "magic", "unit": "litre", "price": -1})
    problems = en.check_library(lib)
    assert any("used more than once" in p for p in problems)
    assert any("waste only applies to materials" in p for p in problems)
    assert any("kind should be" in p for p in problems) and any("unit 'litre'" in p for p in problems)
    with pytest.raises(en.EngineError):
        en.price(tiny_request(), lib, None)
    req = tiny_request()
    req["mapping"] = []
    with pytest.raises(en.EngineError):
        en.price(req, tiny_lib(), None)


def test_the_mock_library_passes_its_checks_and_covers_every_mock_system(mock, lib):
    assert en.check_library(lib) == []
    assert "made-up mock data" in lib["note"]
    systems = {s["code"] for s in lib["systems"]}
    used = {m["system"] for j in mock["jobs"] for m in j["request"]["mapping"]}
    assert used <= systems, sorted(used - systems)


# ---- output checks ----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("job_id", ["J-002", "J-003", "J-004"])
def test_output_passes_the_schema_checks(mock, lib, pre, job_id):
    j = job(mock, job_id)
    est = reread(en.price(j["request"], lib, pre))
    assert check_estimate(est) == []
    assert check_estimate_against_request(est, j["request"]) == []
    assert est["estimate"]["rates_as_at"] == lib["priced_on"]


@pytest.mark.parametrize("job_id", ["J-002", "J-003", "J-004"])
def test_every_number_has_a_trace_entry(mock, lib, pre, job_id):
    est = en.price(job(mock, job_id)["request"], lib, pre)
    traced = {(e["ref"], e["field"]) for e in est["trace"]}
    for part, key in (("lines", "ref"), ("materials", "resource"), ("labour", "grade")):
        for row in est[part]:
            for field, value in row.items():
                if isinstance(value, (int, D)) and not isinstance(value, bool):
                    assert (row[key], field) in traced, (part, row[key], field)
    for field, value in est["totals"].items():
        if isinstance(value, D):
            assert ("totals", field) in traced, field
    assert all(e["formula"] and e["source"] for e in est["trace"])
    for ln in est["lines"]:  # the build-up itself is traced line by line
        assert any(e["ref"] == ln["ref"] and e["field"].startswith("build_up:") for e in est["trace"])


def test_scores_on_the_mock_jobs(mock, lib, pre):
    """The engine with the mock library against the made-up sent estimates (recorded in engine.md)."""
    got = {}
    for j in mock["jobs"]:
        s = sc.score(reread(en.price(j["request"], lib, pre)), j["sent"], j["matches"] or None)
        got[j["id"]] = (round(s.price_delta_pct, 2), s.matched, s.missed, s.extra, round(s.rate_delta_pct, 2),
                        None if s.qty_delta_pct is None else round(s.qty_delta_pct, 2))
    assert got == {"J-002": (0, 5, 0, 0, D("0.01"), None),
                   "J-003": (D("-0.75"), 5, 0, 0, D("0.01"), 0),
                   "J-004": (D("-5.16"), 5, 0, 0, D("0.02"), 0)}


def test_cli_writes_json_xlsx_and_quote(tmp_path, capsys):
    out, x, q = tmp_path / "e.json", tmp_path / "e.xlsx", tmp_path / "q.txt"
    rc = en.main([str(ROOT / "evals" / "mock.v1.json"), "--job", "J-002", "--rates", str(RATES),
                  "--prelims", str(PRELIMS), "-o", str(out), "--xlsx", str(x), "--quote", str(q)])
    assert rc == 3                                       # ADR 0020 (W2.20): 2/B/6 is unpriced in the request
    out_text, err = capsys.readouterr()
    assert "36,438.01" in out_text and err.count("NOT PRICED: ") == 1 and "NOT PRICED: 2/B/6: " in err
    assert check_estimate(load_json(out)) == []
    assert x.stat().st_size > 0 and "DRAFT" in q.read_text()


def test_cli_exits_0_when_every_item_is_priced(tmp_path, capsys):
    """ADR 0020: 0 only when nothing is left not priced (J-002 without its unpriced provisional sum)."""
    doc = load_json(ROOT / "evals" / "mock.v1.json")
    req = next(j for j in doc["jobs"] if j["id"] == "J-002")["request"]
    gone = {u["item"] for u in req["unpriced"]}
    req["items"] = [it for it in req["items"] if it["ref"] not in gone]
    req["unpriced"] = []
    src = tmp_path / "req.json"
    src.write_text(en.dumps(req))
    assert en.main([str(src), "--rates", str(RATES), "--prelims", str(PRELIMS), "-o", str(tmp_path / "e.json")]) == 0
    assert "NOT PRICED" not in capsys.readouterr().err


def test_dumps_writes_decimals_exactly():
    text = en.dumps({"a": D("36437.54"), "b": [D("0.10"), 3], "c": "x"})
    assert json.loads(text, parse_float=D) == {"a": D("36437.54"), "b": [D("0.10"), 3], "c": "x"}
    assert '"a": 36437.54' in text and "0.10" in text


def test_cli_lists_a_mapped_item_it_cannot_price_in_the_quote_and_exits_3(tmp_path, capsys):
    """W2.16: J-002 with mapping[0] on a system the library lacks: no line, but a 'not priced' entry the quote
    lists, a question, a NOT PRICED line and exit 3. Before, the item vanished from the quote and the exit was 0."""
    doc = load_json(ROOT / "evals" / "mock.v1.json")
    req = next(j for j in doc["jobs"] if j["id"] == "J-002")["request"]
    ref = req["mapping"][0]["item"]
    req["mapping"][0]["system"] = "EST-NOPE"
    src, out, q = tmp_path / "req.json", tmp_path / "e.json", tmp_path / "q.txt"
    src.write_text(en.dumps(req))
    rc = en.main([str(src), "--rates", str(RATES), "--prelims", str(PRELIMS), "-o", str(out), "--quote", str(q)])
    assert rc == 3
    err = capsys.readouterr().err
    assert f"NOT PRICED: {ref}: " in err and "EST-NOPE" in err and "has no estimate line" not in err  # once each
    est = load_json(out)
    assert check_estimate(est) == [] and ref not in {ln["ref"] for ln in est["lines"]}
    assert any(a.get("item") == ref and a["kind"] == "not priced" and "EST-NOPE" in a["text"]
               for a in est["assumptions"])
    quote = q.read_text()
    exclusions = quote.split("Exclusions and items not priced")[1].split("Qualifications:")[0]
    assert f"- {ref}: " in exclusions and "EST-NOPE" in exclusions


def test_cli_refuses_to_write_over_its_input(tmp_path, capsys):
    """W2.16: engine REQ.json -o REQ.json overwrote the request."""
    doc = load_json(ROOT / "evals" / "mock.v1.json")
    src = tmp_path / "req.json"
    src.write_text(en.dumps(next(j for j in doc["jobs"] if j["id"] == "J-002")["request"]))
    before = src.read_bytes()
    assert en.main([str(src), "--rates", str(RATES), "-o", str(src)]) == 2
    assert src.read_bytes() == before and "inputs are never written" in capsys.readouterr().err
