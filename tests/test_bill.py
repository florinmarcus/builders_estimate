"""Direction 3, case B (src/builders_estimate/bill.py, W2.7): mapping checks, priced bill copy, unmapped items,
end to end on mock J-002, inputs never edited, no way to send. Made-up data only."""
import ast
import copy
import hashlib
import json
import re
import zipfile
from decimal import Decimal as D
from pathlib import Path

import pytest

from builders_estimate import bill as bl
from builders_estimate import evals as ev
from builders_estimate.engine import EngineError
from builders_estimate.schema import check_file, check_request, load_json

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
MOCK = EVALS / "mock.v1.json"
RATES = EVALS / "rates.mock.v1.json"
PRELIMS = EVALS / "prelims.mock.v1.json"
MAPPING = EVALS / "mappings" / "J-002.mock.v1.json"


@pytest.fixture(scope="module")
def j002():
    return next(j for j in ev.load_mock()["jobs"] if j["id"] == "J-002")


@pytest.fixture
def req(j002):
    return copy.deepcopy(j002["request"])


@pytest.fixture
def mp():
    return load_json(MAPPING)


@pytest.fixture(scope="module")
def lib():
    return load_json(RATES)


def entry(mp, ref):
    return next(e for e in mp["items"] if e["item"] == ref)


def test_recorded_mapping_passes_its_checks(req, mp, lib):
    assert check_file(MAPPING) == []
    assert bl.check_mapping(mp, req, lib) == []
    assert mp["prompt"] == "map_bill.v1"
    assert (ROOT / "src" / "builders_estimate" / "prompts" / "map_bill.v1.md").exists()


def _drop(mp, ref):
    mp["items"] = [e for e in mp["items"] if e["item"] != ref]


@pytest.mark.parametrize("change, expect", [
    (lambda m: _drop(m, "2/B/4"), "bill item 2/B/4: has no entry"),
    (lambda m: m["items"].append(copy.deepcopy(m["items"][0])), "items: 2/B/1 has more than one entry"),
    (lambda m: m["items"].append({"item": "9/Z/9", "status": "unmapped", "unit": "m2", "reason": "r",
                                  "question": "q", "to": "estimator"}), "items: 9/Z/9 is not a bill item"),
    (lambda m: entry(m, "2/B/1").update(system="EST-NOPE"), "2/B/1: system EST-NOPE is not in the library"),
    (lambda m: entry(m, "2/B/1").update(considered=["EST-GONE"]), "2/B/1: considered system EST-GONE is not"),
    (lambda m: entry(m, "2/B/1").update(unit="m"), "2/B/1: unit read as m, the bill says m2"),
    (lambda m: entry(m, "2/B/5").update(system="EST-PAR70"), "2/B/5: item is per nr, system EST-PAR70 is per m2"),
    (lambda m: entry(m, "2/B/1").pop("why"), "2/B/1: mapped, so it needs 'why'"),
    (lambda m: entry(m, "2/B/1").update(question="q"), "2/B/1: mapped, so it should have no 'question'"),
    (lambda m: entry(m, "2/B/6").pop("question"), "2/B/6: unmapped, so it needs 'question'"),
    (lambda m: entry(m, "2/B/6").update(system="EST-MKGD"), "2/B/6: unmapped, so it should have no 'system'"),
    (lambda m: entry(m, "2/B/6").update(status="mapped", system="EST-MKGD", confidence="guess", why="w"),
     "2/B/6: has no qty in the bill, so it cannot be mapped"),
    (lambda m: m.update(request="J-003"), "mapping is for J-003, request is J-002"),
    (lambda m: m["library"].update(version=2), "mapping read library mock rates v2, pricing uses mock rates v1"),
    (lambda m: entry(m, "2/B/1").update(confidence="certain"), "items[0].confidence: 'certain' is not one of"),
    (lambda m: m.pop("prompt"), "missing required field 'prompt'"),
])
def test_each_mapping_problem_is_found(req, mp, lib, change, expect):
    change(mp)
    problems = bl.check_mapping(mp, req, lib)
    assert any(expect in p for p in problems), problems


def test_apply_mapping_replaces_the_requests_own_and_leaves_it_alone(req, mp):
    before = json.dumps(req, default=str)
    req["mapping"] = [{"item": "2/B/1", "system": "EST-CEIGR", "confidence": "guess"}]
    applied = bl.apply_mapping(req, mp)
    assert check_request(applied) == []
    assert [m["item"] for m in applied["mapping"]] == ["2/B/1", "2/B/2", "2/B/3", "2/B/4", "2/B/5"]
    assert applied["mapping"][0]["system"] == "EST-CEIMF"
    assert applied["unpriced"] == [{"item": "2/B/6", "reason": entry(mp, "2/B/6")["reason"]}]
    assert req["mapping"][0]["system"] == "EST-CEIGR" and before != json.dumps(req, default=str)


def test_bad_mapping_prices_nothing(req, mp, lib):
    entry(mp, "2/B/1")["system"] = "EST-NOPE"
    with pytest.raises(EngineError, match="EST-NOPE is not in the library"):
        bl.price_with_mapping(req, mp, lib)


def sheet_rows(path, n=1):
    xml = zipfile.ZipFile(path).read(f"xl/worksheets/sheet{n}.xml").decode()
    rows = []
    for row in re.findall(r"<row r=\"\d+\">(.*?)</row>", xml):
        cells = {}
        for ref, body in re.findall(r"<c r=\"([A-Z]+)\d+\"[^>]*>(.*?)</c>", row):
            v = re.search(r"<t[^>]*>(.*?)</t>|<v>(.*?)</v>", body)
            f = re.search(r"<f>(.*?)</f>", body)
            cells[ref] = (v.group(1) if v.group(1) is not None else v.group(2), f.group(1) if f else None)
        rows.append(cells)
    return rows


def test_priced_bill_keeps_rows_in_order_and_fills_rates(req, mp, lib, tmp_path):
    est = bl.run(req, mp, lib, load_json(PRELIMS), tmp_path / "e.json", tmp_path / "b.xlsx")
    rows = sheet_rows(tmp_path / "b.xlsx")
    assert rows[0]["A"][0].startswith("DRAFT")
    body = rows[3:3 + len(req["items"])]
    assert [r["A"][0] for r in body] == [it["ref"] for it in req["items"]]  # every bill row, bill order
    assert [r["B"][0] for r in body] == [it["description"] for it in req["items"]]
    lines = {ln["ref"]: ln for ln in est["lines"]}
    for i, r in enumerate(body[:5], start=4):
        ln = lines[r["A"][0]]
        assert D(r["E"][0]) == ln["unit_rate"] and D(r["F"][0]) == ln["total"]
        assert r["F"][1] == f"ROUND(C{i}*E{i},2)" and r["G"][0] == ln["system"]
    net = next(r for r in rows if r.get("A", ("",))[0].startswith("Net total"))
    assert D(net["F"][0]) == est["totals"]["net_total"]
    assert sheet_rows(tmp_path / "b.xlsx", 2)[0]["A"][0].startswith("DRAFT")


def test_unmapped_item_is_flagged_not_priced(req, mp, lib, tmp_path):
    e = entry(mp, "2/B/2")
    for k in ("system", "confidence", "why"):
        e.pop(k)
    e.update(status="unmapped", reason="backing not known (test)", question="Which backing?", to="main contractor")
    est = bl.run(req, mp, lib, None, tmp_path / "e.json", tmp_path / "b.xlsx")
    assert "2/B/2" not in {ln["ref"] for ln in est["lines"]}
    q = next(q for q in est["questions"] if q.get("item") == "2/B/2")
    assert q["to"] == "main contractor" and q["text"].endswith("Which backing?")
    row = next(r for r in sheet_rows(tmp_path / "b.xlsx") if r.get("A", ("",))[0] == "2/B/2")
    assert "E" not in row and "F" not in row
    assert row["H"][0] == "NOT PRICED: backing not known (test)"


def test_j002_end_to_end_reproduces_the_sent_net(j002, tmp_path):
    out = tmp_path / "e.json"
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in (MOCK, MAPPING, RATES, PRELIMS)}
    assert bl.main([str(MOCK), "--job", "J-002", "--mapping", str(MAPPING), "--rates", str(RATES),
                    "--prelims", str(PRELIMS), "-o", str(out), "--bill", str(tmp_path / "b.xlsx"),
                    "--xlsx", str(tmp_path / "d.xlsx"), "--quote", str(tmp_path / "q.txt")]) == 3  # 2/B/6 not priced
    est = load_json(out)
    assert check_file(out) == []
    # ADR 0026: 3 dp rates, 47p over the sent net (the trial model's 2 dp rates)
    assert (est["totals"]["net_total"], j002["sent"]["totals"]["net_total"]) == (D("36438.01"), D("36437.54"))
    assert est["estimate"]["option"] == bl.OPTION
    from builders_estimate.score import score
    s = score(est, j002["sent"])
    assert (round(s.price_delta_pct, 2), s.matched, s.missed, s.extra, round(s.rate_delta_pct, 2)) == \
        (0, 5, 0, 0, D("0.01"))
    assert {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in before} == before  # inputs never edited


def test_cli_exits_3_naming_items_not_priced_and_0_when_all_are(req, mp, tmp_path, capsys):
    """ADR 0020 (W2.20, P72): the draft is written either way; 3 tells Claude some items are not priced."""
    r, m = tmp_path / "r.json", tmp_path / "m.json"
    r.write_text(json.dumps(req))
    m.write_text(json.dumps(mp))
    args = ["--mapping", str(m), "--rates", str(RATES), "-o", str(tmp_path / "e.json"),
            "--bill", str(tmp_path / "b.xlsx")]
    assert bl.main([str(r)] + args) == 3
    assert (tmp_path / "e.json").exists()
    assert "NOT PRICED: 2/B/6: " in capsys.readouterr().err
    req["items"] = [it for it in req["items"] if it["ref"] != "2/B/6"]
    for k in ("mapping", "unpriced"):
        req[k] = [x for x in req.get(k, []) if x["item"] != "2/B/6"]
    _drop(mp, "2/B/6")
    r.write_text(json.dumps(req))
    m.write_text(json.dumps(mp))
    assert bl.main([str(r)] + args + ["--prelims", str(PRELIMS)]) == 0
    assert "NOT PRICED" not in capsys.readouterr().err


def test_cli_check_and_refuses_to_write_over_an_input(tmp_path, capsys):
    base = [str(MOCK), "--job", "J-002", "--mapping", str(MAPPING), "--rates", str(RATES)]
    assert bl.main(base + ["--check"]) == 0
    assert "5 mapped, 1 unmapped" in capsys.readouterr().out
    before = MAPPING.read_bytes()
    assert bl.main(base + ["-o", str(tmp_path / "e.json"), "--bill", str(MAPPING)]) == 2
    assert MAPPING.read_bytes() == before and not (tmp_path / "e.json").exists()
    bad = tmp_path / "m.json"
    bad.write_text(MAPPING.read_text().replace('"EST-DOOR"', '"EST-NOPE"'))
    assert bl.main([str(MOCK), "--job", "J-002", "--mapping", str(bad), "--rates", str(RATES), "--check"]) == 1


def test_same_inputs_same_bill_bytes(req, mp, lib, tmp_path):
    for n in (1, 2):
        bl.run(req, mp, lib, None, tmp_path / f"e{n}.json", tmp_path / f"b{n}.xlsx")
    assert (tmp_path / "b1.xlsx").read_bytes() == (tmp_path / "b2.xlsx").read_bytes()


def test_bill_has_no_way_to_send():
    """Rules 5 and 6: no mail, network, HTTP or model client imported; no send function."""
    banned = {"smtplib", "email", "urllib", "http", "socket", "requests", "imaplib", "ftplib", "anthropic", "openai"}
    text = (ROOT / "src" / "builders_estimate" / "bill.py").read_text()
    tree = ast.parse(text)
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not names & banned, names & banned
    assert not re.search(r"def\s+send", text)


# ---- W2.10: blind case B test on mock.v2 (J-005, J-006, J-007) ----------------------------------------------------

MOCK2 = EVALS / "mock.v2.json"
PRELIMS2 = EVALS / "prelims.mock.v2.json"
KEY = EVALS / "answers" / "case-b-key.v1.json"
# recorded in architecture/design/priced-bill.md#blind-test: net, price delta (1 dp), matched, missed, key counts
BLIND = {"J-005": ("29436.50", "-12.7", 5, 2, (5, 0, 3, 0)),
         "J-006": ("26374.75", "-30.9", 5, 3, (5, 0, 3, 0)),
         "J-007": ("22591.37", "-0.4", 6, 0, (6, 0, 1, 0))}


@pytest.fixture(scope="module")
def mock2():
    return {j["id"]: j for j in ev.load_mock(MOCK2)["jobs"]}


def test_mock_v2_checks_clean_and_ids_are_new(mock2):
    assert ev.check_mock(ev.load_mock(MOCK2)) == []
    assert set(mock2) == set(BLIND)
    assert not set(mock2) & {j["id"] for j in ev.load_mock()["jobs"]}


def test_blind_bills_carry_no_answer(mock2):
    for job in mock2.values():
        req = job["request"]
        assert req["mapping"] == [] and req["unpriced"] == []
        assert check_request(req, mapped=False) == []
        assert any("neither mapped" in p for p in check_request(req))


def test_answer_key_covers_every_bill_item(mock2):
    key, lib = load_json(KEY), load_json(RATES)
    systems = {s["code"] for s in lib["systems"]}
    for jid, job in mock2.items():
        assert [k["item"] for k in key["jobs"][jid]] == [it["ref"] for it in job["request"]["items"]]
        for k in key["jobs"][jid]:
            assert {k["expect"], *k["also_ok"]} <= systems | {"unmapped"}


@pytest.mark.parametrize("jid", sorted(BLIND))
def test_blind_mapping_passes_checks_and_scores_reproduce(mock2, jid):
    from builders_estimate.score import score
    job, lib = mock2[jid], load_json(RATES)
    mapping = load_json(EVALS / "mappings" / f"{jid}.blind.v1.json")
    assert "blind reader" in mapping["made_by"] and mapping["prompt"] == "map_bill.v1"
    assert bl.check_mapping(mapping, job["request"], lib) == []
    est = bl.price_with_mapping(job["request"], mapping, lib, load_json(PRELIMS2))
    net, delta, matched, missed, counts = BLIND[jid]
    assert est["totals"]["net_total"] == D(net)
    s = score(est, job["sent"])
    assert (round(s.price_delta_pct, 1), s.matched, s.missed, s.extra) == (D(delta), matched, missed, 0)
    got = ev.compare_to_key(mapping, load_json(KEY)["jobs"][jid])
    assert (got["right"], got["wrong"], got["unmapped_right"], got["unmapped_wrong"]) == counts
    assert got["misses"] == [] and all(got["traps"].values())


def test_compare_to_key_counts_wrong_and_wrongly_unmapped(mock2):
    mapping = load_json(EVALS / "mappings" / "J-006.blind.v1.json")
    key = load_json(KEY)["jobs"]["J-006"]
    bad = copy.deepcopy(mapping)
    bad["items"][1] = {"item": "B4.2", "status": "mapped", "unit": "m", "system": "EST-BLKHD", "confidence": "guess",
                       "why": "test"}
    bad["items"][0] = {"item": "B4.1", "status": "unmapped", "unit": "m2", "reason": "t", "question": "t",
                       "to": "estimator"}
    got = ev.compare_to_key(bad, key)
    assert (got["right"], got["wrong"], got["unmapped_right"], got["unmapped_wrong"]) == (4, 1, 2, 1)
    assert got["traps"]["B4.2"] is False


def test_a_failed_write_leaves_no_output(req, mp, lib, tmp_path, monkeypatch):
    """W2.16: bill.run wrote estimate.json, then failed on the priced bill: a half set of outputs. Now every output
    goes to a temporary file first; a failure removes them and nothing is written."""
    def broken(*a, **k):
        raise OSError("disk full (test)")
    monkeypatch.setattr(bl, "write_priced_bill", broken)
    with pytest.raises(OSError, match="disk full"):
        bl.run(req, mp, lib, load_json(PRELIMS), tmp_path / "e.json", tmp_path / "b.xlsx", tmp_path / "d.xlsx",
               tmp_path / "q.txt")
    assert list(tmp_path.iterdir()) == []
