"""Direction 3, case C (src/builders_estimate/schedule.py, W2.13): scope file checks (each failure), qty read from the
clause's own words, request made from a scope file, exclusions and questions in the draft, the blind scope files
pass and their recorded scores and key comparison reproduce. Made-up data only."""
import ast
import copy
import re
from decimal import Decimal as D
from pathlib import Path

import pytest

from builders_estimate import evals as ev
from builders_estimate import schedule as sc
from builders_estimate.engine import EngineError
from builders_estimate.schema import check_file, check_request, check_schedule, load_json

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
MOCK3 = EVALS / "mock.v3.json"
RATES = EVALS / "rates.mock.v1.json"
PRELIMS3 = EVALS / "prelims.mock.v3.json"
KEY = EVALS / "answers" / "case-c-key.v1.json"
# recorded in architecture/design/schedule.md#blind-test: net, price delta (2 dp), matched, missed, missed value,
# counts by status, key (right, wrong, missing, extra), rate delta (2 dp; ADR 0026: 3 dp rates)
BLIND = {"J-008": ("18344.48", "-45.07", 4, 4, "51.92",
                   {"priced": 4, "to measure": 3, "excluded": 2, "provisional": 1}, (10, 0, 0, 0), "0.00"),
         "J-009": ("10890.71", "-25.29", 6, 2, "32.10",
                   {"priced": 6, "to measure": 1, "excluded": 1, "provisional": 1, "unmapped": 1}, (10, 0, 0, 0),
                   "0.01")}


@pytest.fixture(scope="module")
def mock3():
    return {j["id"]: j for j in ev.load_mock(MOCK3)["jobs"]}


@pytest.fixture(scope="module")
def lib():
    return load_json(RATES)


def scope_of(jid):
    return load_json(EVALS / "scopes" / f"{jid}.blind.v1.json")


@pytest.fixture
def sched(mock3):
    return copy.deepcopy(mock3["J-009"]["schedule"])


@pytest.fixture
def sp():
    return scope_of("J-009")


def item(sp, ref):
    return next(e for e in sp["items"] if e["ref"] == ref)


@pytest.mark.parametrize("text, value, unit", [
    ("96 m2", "96", "m2"), ("96m2", "96", "m2"), ("one hundred and twelve square metres", "112", "m2"),
    ("twenty-eight square metres", "28", "m2"), ("24 linear metres", "24", "m"), ("38 metres on plan", "38", "m"),
    ("4 nr", "4", "nr"), ("six", "6", None), ("one item", "1", "item"), ("1,250.5 sq m", "1250.5", "m2"),
    ("16 hours", "16", "hour"), ("three thousand and five m", "3005", "m"), ("no number here", None, None),
])
def test_read_qty_digits_and_words(text, value, unit):
    got = sc.read_qty(text)
    assert got == ((D(value) if value else None), unit)


def test_mock_v3_checks_clean_ids_new_and_schedules_hold_no_answer(mock3):
    assert ev.check_mock(ev.load_mock(MOCK3)) == []
    assert set(mock3) == set(BLIND)
    older = {j["id"] for p in ("mock.v1.json", "mock.v2.json") for j in ev.load_mock(EVALS / p)["jobs"]}
    assert not set(mock3) & older
    for job in mock3.values():
        assert "request" not in job and job["matches"] == {}
        assert check_schedule(job["schedule"]) == []
        assert "EST-" not in str(job["schedule"])


def test_answer_key_uses_clause_refs_and_library_codes(mock3, lib):
    key, systems = load_json(KEY), {s["code"]: s["unit"] for s in lib["systems"]}
    for jid, job in mock3.items():
        clauses = {c["ref"] for c in job["schedule"]["clauses"]}
        for k in key["jobs"][jid]:
            assert sc.clause_of(k["item"]) in clauses
            assert k["expect"] in sc.NEEDS
            if k["expect"] in ("priced", "to measure"):
                assert systems[k["system"]] == k["unit"]
        sent = {ln["ref"] for ln in job["sent"]["lines"]}
        assert sent <= {k["item"] for k in key["jobs"][jid]}


@pytest.mark.parametrize("jid", sorted(BLIND))
def test_blind_scope_passes_checks_and_scores_reproduce(mock3, lib, jid):
    from builders_estimate.run import score_record
    from builders_estimate.score import score
    job, scope = mock3[jid], scope_of(jid)
    assert check_file(EVALS / "scopes" / f"{jid}.blind.v1.json") == []
    assert "blind reader" in scope["made_by"] and scope["prompt"] == "read_schedule.v1"
    assert sc.check_scope(scope, job["schedule"], lib) == []
    net, delta, matched, missed, missed_v, counts, keyed, rate = BLIND[jid]
    assert {k: len(v) for k, v in sc.summary(scope).items()} == counts
    est = sc.price_with_scope(job["schedule"], scope, lib, load_json(PRELIMS3))
    assert est["totals"]["net_total"] == D(net)
    s = score_record(score(est, job["sent"]))
    assert (s["price_delta_pct"], s["matched"], s["missed"], s["extra"], s["missed_value_pct"],
            s["rate_delta_pct"]) == (delta, matched, missed, 0, missed_v, rate)
    got = sc.compare_to_key(scope, load_json(KEY)["jobs"][jid])
    assert (got["right"], got["wrong"], got["missing"], got["extra"]) == keyed
    assert got["misses"] == [] and all(got["traps"].values()) and len(got["traps"]) == 8


def test_compare_to_key_counts_wrong_missing_and_extra(mock3):
    key = load_json(KEY)["jobs"]["J-009"]
    bad = scope_of("J-009")
    item(bad, "9")["qty"] = 27                                          # wrong qty
    item(bad, "7").update(status="priced", system="EST-SKMDEC")         # priced an exclusion
    bad["items"] = [e for e in bad["items"] if e["ref"] != "10"]        # missing
    bad["items"].append({"ref": "11", "clause": "11", "text": "t", "status": "excluded", "unit": "item",
                         "reason": "r"})                                # extra
    item(bad, "2")["status"] = "unmapped"                               # also ok for the unit trap
    got = sc.compare_to_key(bad, key)
    assert (got["right"], got["wrong"], got["missing"], got["extra"]) == (7, 2, 1, 1)
    assert got["traps"]["9"] is False and got["traps"]["7"] is False and got["traps"]["2"] is True
    assert got["extras"] == ["11"]


@pytest.mark.parametrize("change, expect", [
    (lambda s: s.update(job="J-008"), "scope is for J-008, schedule is J-009"),
    (lambda s: s["library"].update(version=2), "scope read library mock rates v2, pricing uses mock rates v1"),
    (lambda s: s["items"].append(copy.deepcopy(s["items"][0])), "items: 2 has more than one entry"),
    (lambda s: s.update(items=[e for e in s["items"] if e["clause"] != "10"]),
     "clause 10: has no item and no note"),
    (lambda s: s["notes"].append({"clause": "99", "kind": "info", "text": "t"}), "note: clause 99 is not in"),
    (lambda s: item(s, "3").update(clause="99", ref="99"), "99: clause 99 is not in the schedule"),
    (lambda s: item(s, "3").update(ref="4/a"), "4/a: ref should be the clause ref 3"),
    (lambda s: item(s, "3").pop("qty_text"), "3: priced, so it needs 'qty_text'"),
    (lambda s: item(s, "3").update(question="q"), "3: priced, so it should have no 'question'"),
    (lambda s: item(s, "2").update(qty=38), "2: to measure, so it should have no 'qty'"),
    (lambda s: item(s, "2").pop("system"), "2: to measure, so it needs 'system'"),
    (lambda s: item(s, "10").pop("question"), "10: unmapped, so it needs 'question'"),
    (lambda s: item(s, "10").update(system="EST-MKGD"), "10: unmapped, so it should have no 'system'"),
    (lambda s: item(s, "7").pop("reason"), "7: excluded, so it needs 'reason'"),
    (lambda s: item(s, "7").update(question="q"), "7: excluded: give both 'question' and 'to', or neither"),
    (lambda s: item(s, "8").update(qty=2, qty_text="two days"), "8: provisional, so it should have no 'qty'"),
    (lambda s: item(s, "3").update(system="EST-NOPE"), "3: system EST-NOPE is not in the library"),
    (lambda s: item(s, "3").update(considered=["EST-GONE"]), "3: considered system EST-GONE is not"),
    (lambda s: item(s, "2").update(unit="m"), "2: item is per m, system EST-PAR70 is per m2"),
    (lambda s: item(s, "3").update(qty_text="46 m2", qty=46), "3: qty_text '46 m2' is not in clause 3"),
    (lambda s: item(s, "3").update(qty=54), "3: qty_text '45 m2' reads as 45, qty is 54"),
    (lambda s: item(s, "3").update(qty_text="Comms room"), "3: qty_text 'Comms room' holds no number"),
    (lambda s: item(s, "5").update(unit="m2", system="EST-CEIMF", qty_text="24 linear metres"),
     "5: qty_text '24 linear metres' is in m, the item is per m2"),
    (lambda s: item(s, "3").update(confidence="certain"), "items[1].confidence: 'certain' is not one of"),
    (lambda s: item(s, "3").update(status="done"), "items[1].status: 'done' is not one of"),
    (lambda s: s.pop("notes"), "missing required field 'notes'"),
])
def test_each_scope_problem_is_found(sched, sp, lib, change, expect):
    change(sp)
    problems = sc.check_scope(sp, sched, lib)
    assert any(expect in p for p in problems), problems


def test_a_qty_in_a_unit_the_check_reads_is_refused_even_if_the_system_unit_agrees(sched, sp, lib):
    """Clause 2 gives 38 m on plan: priced as EST-PAR70 per m2 at 38 is caught by the unit in the words."""
    item(sp, "2").update(status="priced", qty=38, qty_text="38 metres on plan")
    for k in ("reason", "question", "to"):
        item(sp, "2").pop(k)
    problems = sc.check_scope(sp, sched, lib)
    assert any("'38 metres on plan' is in m, the item is per m2" in p for p in problems), problems


def test_request_from_scope_leaves_out_exclusions_and_checks_clean(sched, sp):
    req = sc.to_request(sched, sp)
    assert check_request(req) == []
    refs = [it["ref"] for it in req["items"]]
    assert "7" not in refs and refs == [e["ref"] for e in sp["items"] if e["status"] != "excluded"]
    assert {m["item"] for m in req["mapping"]} == {"3", "4", "5", "6/a", "6/b", "9"}
    assert {u["item"] for u in req["unpriced"]} == {"2", "8", "10"}
    assert req["request"]["case"] == "C" and all(it["source"] == "schedule" for it in req["items"])


def test_draft_carries_questions_exclusions_and_assumptions(sched, sp, lib):
    est = sc.price_with_scope(sched, sp, lib, load_json(PRELIMS3))
    qs = {q.get("item"): q for q in est["questions"]}
    assert qs["2"]["to"] == "estimator" and qs["2"]["text"].startswith("to measure:")
    assert "take-off" in qs["2"]["text"] and "EST-PAR70 per m2" in qs["2"]["text"]
    assert qs["10"]["to"] == "main contractor" and qs["8"]["text"].startswith("provisional:")
    exc = {a["item"] for a in est["assumptions"] if a["kind"] == "exclusion"}
    assert exc == {"7", "4"}
    assert any(a["kind"] == "assumption" and a["item"] == "11" for a in est["assumptions"])
    assert est["estimate"]["option"] == sc.OPTION and {ln["ref"] for ln in est["lines"]} == {
        "3", "4", "5", "6/a", "6/b", "9"}


def test_bad_scope_prices_nothing(sched, sp, lib):
    item(sp, "3")["system"] = "EST-NOPE"
    with pytest.raises(EngineError, match="scope: 3: system EST-NOPE"):
        sc.price_with_scope(sched, sp, lib)


def test_inputs_are_not_changed(sched, sp, lib):
    before = (copy.deepcopy(sched), copy.deepcopy(sp))
    sc.price_with_scope(sched, sp, lib, load_json(PRELIMS3))
    assert (sched, sp) == before


def test_cli_check_run_and_refuses_to_write_over_an_input(tmp_path, capsys):
    scope = EVALS / "scopes" / "J-008.blind.v1.json"
    base = [str(MOCK3), "--job", "J-008", "--scope", str(scope), "--rates", str(RATES)]
    assert sc.main(base + ["--check"]) == 0
    assert "ok, 4 priced, 3 to measure, 2 excluded, 1 provisional" in capsys.readouterr().out
    out = tmp_path / "e.json"
    assert sc.main(base + ["--prelims", str(PRELIMS3), "-o", str(out), "--xlsx", str(tmp_path / "d.xlsx"),
                           "--quote", str(tmp_path / "q.txt")]) == 3  # ADR 0020: to measure, provisional
    text, err = capsys.readouterr()
    assert "NOT PRICED: 2.3: " in err and "NOT PRICED: 5.1: " in err   # to measure, provisional (ADR 0020)
    assert "-45.1%" in text and "x 3.3" in text and "? 2.3 [estimator] to measure" in text
    assert check_file(out) == [] and "Exclusions" in (tmp_path / "q.txt").read_text()
    assert sc.main(base + ["-o", str(scope)]) == 2
    assert sc.main([str(MOCK3), "--job", "J-404", "--scope", str(scope), "--rates", str(RATES), "--check"]) == 1


def test_schedule_has_no_way_to_send():
    """Rules 5 and 6: no mail, network, HTTP or model client imported; no send function."""
    banned = {"smtplib", "email", "urllib", "http", "socket", "requests", "imaplib", "ftplib", "anthropic", "openai"}
    text = (ROOT / "src" / "builders_estimate" / "schedule.py").read_text()
    tree = ast.parse(text)
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not names & banned, names & banned
    assert not re.search(r"def\s+send", text)


L2 = "Partitions to Level 2: 120 m2 of 70 mm stud partition."


@pytest.mark.parametrize("qty_text, qty, unit, expect", [
    ("12", 12, "m2", "is not in clause 1 word for word"),          # part of 120, not a whole token
    ("20 m", 20, "m", "is not in clause 1 word for word"),
    ("2", 2, "m2", "level 2 names a place or a document"),         # a label, not a qty
    ("120", 120, "m", "is in m2, the item is per m"),               # the clause names the unit after the number
    ("120", 12, "m2", "reads as 120, qty is 12"),
])
def test_qty_text_must_be_whole_words_and_the_clause_unit_must_agree(qty_text, qty, unit, expect):
    """W2.16: a substring match let '12', '20 m' and '2' through on a clause that says 120 m2."""
    e = {"clause": "1", "qty_text": qty_text, "qty": qty, "unit": unit}
    problems = sc._check_qty("1", e, L2)
    assert any(expect in p for p in problems), problems


@pytest.mark.parametrize("clause, qty_text, qty, unit", [
    (L2, "120 m2", 120, "m2"), (L2, "120", 120, "m2"),
    ("Fix one hundred and twelve square metres of board.", "one hundred and twelve square metres", 112, "m2"),
    ("Supply six FD30 door sets.", "six", 6, "nr"), ("Ceiling on grid, 85 m2.", "85 m2", 85, "m2"),
    ("Skirting, 1,250 linear metres.", "1,250 linear metres", 1250, "m"),
])
def test_qty_text_stated_in_the_clause_passes(clause, qty_text, qty, unit):
    assert sc._check_qty("1", {"clause": "1", "qty_text": qty_text, "qty": qty, "unit": unit}, clause) == []


@pytest.mark.parametrize("clause, qty_text, qty, unit", [
    ("Doors: 12, all FD30.", "12", 12, "nr"),                    # a comma after a number is punctuation
    ("Ceiling, about 1,250, measured on site.", "1,250", 1250, "m2"),
    ("Room 3: supply 3 chairs.", "3", 3, "nr"),                  # the second 3 passes every rule
    ("Drawing ref A-10 shows 10 m2 of lining.", "10 m2", 10, "m2"),
    ("1.5.2 Supply 30 m2 of lining.", "30 m2", 30, "m2"),
])
def test_w219_qty_regressions_pass(clause, qty_text, qty, unit):
    """W2.19: "12," was one token, so "12" in "Doors: 12, all FD30" was refused; only the first "3" was checked."""
    assert sc._check_qty("1", {"clause": "1", "qty_text": qty_text, "qty": qty, "unit": unit}, clause) == []


@pytest.mark.parametrize("clause, qty_text, qty, unit", [
    ("1.5.2 Supply 30 m2 of lining.", "1.5", "1.5", "m2"),         # a clause number, not a qty
    ("Lining to 2 x 30 m2 rooms.", "2", 2, "m2"),                   # one side of a product
    ("Lining to 2 x 30 m2 rooms.", "30 m2", 30, "m2"),
    ("Lining, see A-10.", "10", 10, "m2"),                          # a drawing ref
    ("Partition, 1 250 m2.", "250 m2", 250, "m2"),                  # a thousands group
])
def test_w219_wrong_qty_is_refused(clause, qty_text, qty, unit):
    assert sc._check_qty("1", {"clause": "1", "qty_text": qty_text, "qty": qty, "unit": unit}, clause)


@pytest.mark.parametrize("clause, qty_text", [
    ("Fix one hundred and twenty square metres.", "twenty square metres"),
    ("Fix one hundred and twelve square metres.", "one hundred"),
])
def test_number_words_inside_a_bigger_number_are_refused(clause, qty_text):
    from builders_estimate.schedule import read_qty
    qty = read_qty(qty_text)[0]
    problems = sc._check_qty("1", {"clause": "1", "qty_text": qty_text, "qty": int(qty), "unit": "m2"}, clause)
    assert problems, qty_text
