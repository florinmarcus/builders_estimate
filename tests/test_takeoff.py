"""Take-off bridge (src/builders_estimate/takeoff.py, W2.14): read a builders-takeoff draft (review.v0 JSON and its
review.xlsx) into lines; case A: lines -> request -> mapping (prompt map_takeoff.v1) -> engine; case C: fill mock
J-008's "to measure" items from a take-off, never over a stated qty. Every take-off here is made up in this file,
in builders-takeoff's format (its review.schema.v0.json and views.py to_xlsx tabs and columns, sibling commit
c4d57f7); none comes from a real job."""
import copy
import io
import json
import zipfile
from decimal import Decimal as D
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

from builders_estimate import evals as ev
from builders_estimate import takeoff as tko
from builders_estimate.engine import EngineError, dumps
from builders_estimate.schedule import price_with_scope
from builders_estimate.schema import check_estimate, check_request, load_json
from builders_estimate.score import score

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
RATES = EVALS / "rates.mock.v1.json"
PROMPT = ROOT / "src" / "builders_estimate" / "prompts" / "map_takeoff.v1.md"

# builders-takeoff's 15 fixed sections (review.v0), in build order
SECTIONS = [("preliminaries", "Preliminaries"), ("demolition_openings", "Demolition and openings"),
            ("groundworks_drainage", "Groundworks and drainage"), ("ground_floor", "Ground floor"),
            ("external_walls", "External walls"), ("frame_upper_floors", "Frame and upper floors"), ("roof", "Roof"),
            ("windows_doors", "Windows and doors"), ("internal_walls_stairs", "Internal walls and stairs"),
            ("insulation", "Insulation"), ("services", "Services"), ("finishes", "Finishes"),
            ("fittings", "Fittings"), ("external_works", "External works"),
            ("provisional_exclusions", "Provisional sums, exclusions and assumptions")]
CONF = {d: {"level": "partial", "reason": "made-up test take-off"}
        for d in ("drawings", "dimensions", "specification", "consistency")}


def ln(ref, desc, qty, unit, basis, how, code=None, page=1, drawing="D1", changes=(), origin="step1", added=1):
    src = {"how_measured": how, "basis": basis}
    if basis not in ("provisional", "builder"):
        src = {"drawing": drawing, "page": page, **src}
    out = {"ref": ref, "description": desc, "quantity": qty, "unit": unit, "source": src, "origin": origin,
           "added_in_version": added, "changes": list(changes)}
    if code:
        out["nrm1_code"] = code
    return out


def review(job, title, lines_by_section, questions, version=1, drawings=None):
    """A made-up review.v0 file: every section, those with lines apply, the rest not applicable."""
    drawings = drawings or [{"id": "D1", "file": f"{job} plan.pdf", "sha256": "a" * 64, "pages": 2,
                             "number": "MK-100", "title": "Floor plan (made up)", "revision": "C",
                             "scale": "1:50 at A1", "scale_check": {"status": "checked", "how": "made up"}}]
    sections = []
    for sid, stitle in SECTIONS:
        if sid in lines_by_section:
            sections.append({"id": sid, "title": stitle, "status": "applies", "confidence": CONF,
                             "lines": lines_by_section[sid], "notes": []})
        else:
            sections.append({"id": sid, "title": stitle, "status": "not_applicable", "reason": "not in the work",
                             "lines": [], "notes": []})
    return {"schema": "review.v0", "version": version, "saved_at": "2026-12-08",
            "made_by": "step1" if version == 1 else "step2",
            "header": {"job": {"id": job, "title": title}, "drawings": drawings},
            "sections": sections, "questions": questions}


# ---- made-up case A take-off: an office floor fit-out --------------------------------------------------------------

def case_a_review():
    return review("MOCK-A", "Office level 2 fit-out (made up)", {
        "windows_doors": [ln("8.1", "FD30 single door set with ironmongery", 5, "nr", "counted",
                             "Five FD30 doors counted on the plan", "2.8")],
        "internal_walls_stairs": [
            ln("9.1", "Partition, 70 mm metal stud, one layer 12.5 mm board each side, to 2.7 m", 84.5, "m2",
               "dimensioned", "NRM 1 2.7: 31.3 m x 2.7 m, openings not deducted", "2.7"),
            ln("9.2", "Fire partition, 92 mm stud, two layers 15 mm fire board each side, 60 min", 36, "m2", "scaled",
               "13.33 m scaled x 2.7 m", "2.7"),
            ln("9.3", "Glazed partition, frameless", 22, "m", "dimensioned", "Length on plan, 22.0 m written",
               "2.7"),
            ln("9.4", "Partition to store, removed by the builder", 10, "m2", "scaled", "3.7 m x 2.7 m", "2.7",
               changes=[{"version": 2, "field": "removed", "was": False, "now": True,
                         "why": "Store wall is by others."}])],
        "finishes": [
            ln("12.1", "MF suspended plasterboard ceiling, one layer 12.5 mm", 140, "m2", "dimensioned",
               "14.0 m x 10.0 m", "3.3",
               changes=[{"version": 2, "field": "quantity", "was": 140, "now": 138,
                         "why": "Answer to Q3: riser is open."}]),
            ln("12.2", "Plasterboard bulkhead 300 x 300 mm", 18, "m", "assumed", "Girth of the bulkhead on plan; "
               "depth not shown, 300 mm assumed", "3.3"),
            ln("12.3", "Skim and two coats emulsion to new partitions", 241, "m2", "dimensioned",
               "Both faces of 9.1 and 9.2: 2 x (84.5 + 36)", "3.1")],
        "provisional_exclusions": [ln("15.1", "Provisional sum: making good after M&E", 1, "item", "provisional",
                                      "As stated in the invitation", "13")],
    }, [
        {"id": "Q1", "section": "finishes", "text": "Ceiling height not shown on the plan.", "asked_in_version": 1,
         "answers": []},
        {"id": "Q2", "section": "finishes", "line_ref": "12.2", "text": "Bulkhead depth not shown: 300 mm assumed.",
         "asked_in_version": 1, "answers": []},
        {"id": "Q3", "section": "finishes", "line_ref": "12.1", "text": "Is the riser boxed in?",
         "asked_in_version": 1, "answers": [{"version": 2, "text": "No, it is open."}]},
    ], version=2)


HEAD_A = {"id": "J-010", "return_by": "2026-12-22", "vat_treatment": "domestic reverse charge"}


def mapping(job, entries):
    items = []
    for e in entries:
        if e[1] == "mapped":
            items.append({"item": e[0], "status": "mapped", "unit": e[2], "system": e[3], "confidence": e[4],
                          "why": "made-up test mapping"})
        else:
            items.append({"item": e[0], "status": "unmapped", "unit": e[2], "reason": e[3], "question": e[4],
                          "to": "estimator"})
    return {"schema": "mapping.v1", "request": job, "library": {"name": "mock rates", "version": 1},
            "prompt": "map_takeoff.v1", "made_by": "test (made up)", "made_on": "2026-12-08", "items": items}


MAP_A = mapping("J-010", [
    ("8.1", "mapped", "nr", "EST-DOOR", "sure"),
    ("9.1", "mapped", "m2", "EST-PAR70", "sure"),
    ("9.2", "mapped", "m2", "EST-PAR92D", "likely"),
    ("9.3", "unmapped", "m", "no glazed partition system in the library", "Price the glazed partition by hand?"),
    ("12.1", "mapped", "m2", "EST-CEIMF", "sure"),
    ("12.2", "mapped", "m", "EST-BLKHD", "guess"),
    ("12.3", "mapped", "m2", "EST-SKMDEC", "sure"),
    ("15.1", "unmapped", "item", "a provisional sum, no qty to price", "Carry the stated sum?"),
])


# ---- a review.xlsx in builders-takeoff's layout (views.py xlsx_sheets / to_xlsx): inline strings ------------------

def _cell(ref, v):
    if v is None or v == "":
        return ""
    if isinstance(v, (int, float, D)) and not isinstance(v, bool):
        return f'<c r="{ref}"><v>{v}</v></c>'
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'


def _col(i):
    return chr(65 + i)


def to_xlsx(doc):
    """The tabs and columns of builders-takeoff's review.xlsx (Summary, one tab per section that applies, Questions,
    Not applicable), written the way its views.py does (zipfile, inline strings). Lines after builder changes."""
    drawings = {d["id"]: d for d in doc["header"]["drawings"]}
    open_q = [q for q in doc["questions"] if not q["answers"]]
    sheets = [("Summary", [["Draft take-off", doc["header"]["job"]["title"]],
                           ["A draft for the estimator to check. Not a price."], [],
                           ["Job", doc["header"]["job"]["id"]], ["Version", doc["version"]],
                           ["Saved", doc["saved_at"]], ["Made by", doc["made_by"]]])]
    cols = ["Ref", "Description", "Specification", "Quantity", "Unit", "Basis", "Drawing", "Page", "How measured",
            "NRM 1 code", "Question"]
    for n, sec in enumerate(doc["sections"], start=1):
        if sec["status"] != "applies":
            continue
        rows = [cols]
        for raw in sec["lines"]:
            line = tko._effective(raw)
            if line["removed"]:
                continue
            src = line["source"]
            d = drawings.get(src.get("drawing"))
            qs = "; ".join(f"{q['id']}: {q['text']}" for q in open_q if q.get("line_ref") == line["ref"])
            rows.append([line["ref"], line["description"], "", line["quantity"], line["unit"],
                         tko.BASIS_WORD[src["basis"]], f"{d['number']} rev {d['revision']}" if d else "",
                         src.get("page", "") if d else "", src["how_measured"], line.get("nrm1_code", ""), qs])
        for q in open_q:
            if q["section"] == sec["id"] and "line_ref" not in q:
                rows.append([""] * 10 + [f"{q['id']}: {q['text']}"])
        sheets.append((f"{n} {sec['title']}"[:31], rows))
    titles = {s["id"]: s["title"] for s in doc["sections"]}
    sheets.append(("Questions", [["Question", "Section", "Line ref", "Text"]] +
                   [[q["id"], titles[q["section"]], q.get("line_ref", ""), q["text"]] for q in open_q]))
    sheets.append(("Not applicable", [["Section", "Reason"]]))
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets>' + "".join(
            f'<sheet name="{escape(name)}" sheetId="{i}" r:id="rId{i}"/>' for i, (name, _) in enumerate(sheets, 1))
            + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", f'<Relationships xmlns="{pkg}">' + "".join(
            f'<Relationship Id="rId{i}" Type="{rel}/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(sheets) + 1)) + "</Relationships>")
        for i, (_, rows) in enumerate(sheets, 1):
            body = "".join(f'<row r="{r}">' + "".join(_cell(f"{_col(c)}{r}", v) for c, v in enumerate(row))
                           + "</row>" for r, row in enumerate(rows, 1))
            z.writestr(f"xl/worksheets/sheet{i}.xml", f'<worksheet xmlns="{main}"><sheetData>{body}</sheetData>'
                                                      f'</worksheet>')
    return buf.getvalue()


@pytest.fixture(scope="module")
def lib():
    return load_json(RATES)


@pytest.fixture
def tk_a():
    return tko.read_review(json.loads(json.dumps(case_a_review()), parse_float=D), "review.v2.json")


# ---- reading ------------------------------------------------------------------------------------------------------

def test_read_review_lines_after_builder_changes(tk_a):
    refs = [x["ref"] for x in tk_a["lines"]]
    assert refs == ["8.1", "9.1", "9.2", "9.3", "12.1", "12.2", "12.3", "15.1"]   # 9.4 removed in v2
    by = {x["ref"]: x for x in tk_a["lines"]}
    assert by["12.1"]["qty"] == 138                                             # builder's change applied
    assert by["9.1"]["element"] == "Internal walls and stairs"
    assert by["9.1"]["nrm1_code"] == "2.7" and by["9.1"]["source"] == "MK-100 rev C, p1"
    assert by["9.1"]["working"].startswith("NRM 1 2.7") and by["9.1"]["document"] == "MOCK-A plan.pdf"
    assert by["15.1"]["source"] == "provisional sum" and by["15.1"]["document"] is None
    assert by["12.2"]["basis"] == "assumed" and by["12.2"]["questions"] == [
        "Q2: Bulkhead depth not shown: 300 mm assumed."]
    assert [q["id"] for q in tk_a["questions"]] == ["Q1", "Q2"]                  # Q3 answered: not open
    assert tk_a["documents"] == [{"name": "MOCK-A plan.pdf", "kind": "drawing", "sha256": "a" * 64, "pages": 2}]


def test_read_xlsx_gives_the_same_lines_as_the_json(tmp_path, tk_a):
    p = tmp_path / "review.xlsx"
    p.write_bytes(to_xlsx(case_a_review()))
    tx = tko.read_takeoff(p)
    assert (tx["job"], tx["version"], tx["format"]) == ("MOCK-A", 2, "review.xlsx")
    keys = ("ref", "nrm1_code", "description", "qty", "unit", "basis", "working", "questions")
    assert [{k: x[k] for k in keys} for x in tx["lines"]] == [{k: x[k] for k in keys} for x in tk_a["lines"]]
    by = {x["ref"]: x for x in tx["lines"]}
    assert by["9.1"]["element"] == "Internal walls and stairs" and by["9.1"]["source"] == "MK-100 rev C, p1"
    assert tx["documents"] == [] and by["9.1"]["document"] is None              # the workbook holds no hashes
    assert [(q["id"], q["line_ref"]) for q in tx["questions"]] == [("Q1", None), ("Q2", "12.2")]


def test_read_folder_takes_the_highest_version(tmp_path):
    v1 = case_a_review()
    v1["version"], v1["made_by"] = 1, "step1"
    (tmp_path / "review.v1.json").write_text(json.dumps(v1))
    (tmp_path / "review.v10.json").write_text(json.dumps(case_a_review()))
    (tmp_path / "review.v2.json").write_text(json.dumps(v1))
    assert tko.read_takeoff(tmp_path)["file"] == "review.v10.json"


@pytest.mark.parametrize("change, problem", [
    (lambda d: d.update(schema="review.v9"), "is not one this reader knows"),
    (lambda d: d.pop("sections"), "not a review file"),
    (lambda d: d["sections"][8]["lines"][0].update(ref="9.2"), "used more than once"),
])
def test_read_refuses(tmp_path, change, problem):
    d = case_a_review()
    change(d)
    p = tmp_path / "review.v1.json"
    p.write_text(json.dumps(d))
    with pytest.raises(tko.TakeoffError, match=problem):
        tko.read_takeoff(p)


def test_read_xlsx_refuses_a_workbook_that_is_not_a_takeoff(tmp_path):
    from builders_estimate.xlsx import write_workbook
    p = write_workbook({"Sheet": [["a", 1]]}, tmp_path / "x.xlsx")
    with pytest.raises(tko.TakeoffError, match="no Summary tab"):
        tko.read_takeoff(p)
    bad = tmp_path / "bad.xlsx"
    bad.write_bytes(b"not a zip")
    with pytest.raises(tko.TakeoffError, match="not an xlsx"):
        tko.read_takeoff(bad)


def test_read_workbook_reads_our_own_writer(tmp_path):
    """Shared and inline strings, numbers and formulas' cached values (xlsx.py writes inline strings)."""
    from builders_estimate.xlsx import Cell, write_workbook
    p = write_workbook({"One": [["Ref", "Qty"], ["A1", Cell(D("2.5"), "1+1.5")]], "Two": [[], ["x"]]},
                       tmp_path / "w.xlsx")
    book = tko.read_workbook(p)
    assert list(book) == ["One", "Two"]
    assert book["One"][1] == ["A1", D("2.5")] and book["Two"][1] == ["x"]


# ---- case A: take-off -> request -> mapping -> engine ---------------------------------------------------------------

def test_case_a_request_passes_the_schema_checks(tk_a):
    req = tko.to_request(tk_a, HEAD_A)
    assert check_request(req, mapped=False) == []
    assert req["request"]["case"] == "A" and {i["source"] for i in req["items"]} == {"take-off"}
    it = {i["ref"]: i for i in req["items"]}
    assert it["9.1"] == {"ref": "9.1", "source": "take-off", "description": it["9.1"]["description"],
                         "qty": D("84.5"), "unit": "m2", "document": "MOCK-A plan.pdf", "page": 1}
    assert check_request(tko.apply_mapping(req, MAP_A)) == []


def test_case_a_prices_with_the_engine(tk_a, lib):
    est = tko.price_case_a(tk_a, HEAD_A, MAP_A, lib)
    est = json.loads(dumps(est), parse_float=D)
    assert check_estimate(est) == []
    lines = {x["ref"]: x for x in est["lines"]}
    assert sorted(lines) == ["12.1", "12.2", "12.3", "8.1", "9.1", "9.2"]
    assert lines["12.1"]["qty"] == 138 and lines["9.1"]["system"] == "EST-PAR70"
    asks = {(q.get("item"), q["text"]) for q in est["questions"]}
    assert ("9.3", "not priced: no glazed partition system in the library. Price the glazed partition by hand?") in asks
    assert (None, "take-off Q1: Ceiling height not shown on the plan.") in asks          # section question
    assert ("12.2", "take-off Q2: Bulkhead depth not shown: 300 mm assumed.") in asks    # line question
    assert not any("Q3" in t for _, t in asks)                                          # answered: not carried
    guess = [a for a in est["assumptions"] if a.get("kind") == "take-off"]
    assert [a["item"] for a in guess] == ["12.2"]
    tr = [t for t in est["trace"] if t["field"] == "take-off"]
    assert len(tr) == 8 and "MK-100 rev C, p1" in tr[1]["source"] and "NRM 1 2.7" in tr[1]["source"]
    assert any("map_takeoff.v1" in a["text"] for a in est["assumptions"])


def test_case_a_from_the_xlsx_prices_the_same(tmp_path, tk_a, lib):
    p = tmp_path / "review.xlsx"
    p.write_bytes(to_xlsx(case_a_review()))
    a = tko.price_case_a(tk_a, HEAD_A, MAP_A, lib)
    b = tko.price_case_a(tko.read_takeoff(p), HEAD_A, MAP_A, lib)
    assert a["totals"] == b["totals"] and a["lines"] == b["lines"]


@pytest.mark.parametrize("change, problem", [
    (lambda m: m["items"].pop(), "has no entry"),
    (lambda m: m["items"][1].update(system="EST-PAR92D", unit="m"), "unit read as m"),
    (lambda m: m["items"][3].update(status="mapped", system="EST-PAR70", confidence="guess", why="x"),
     "is per m, system EST-PAR70 is per m2"),
    (lambda m: m.update(request="J-011"), "mapping is for J-011"),
])
def test_case_a_mapping_problems_stop_the_price(tk_a, lib, change, problem):
    m = copy.deepcopy(MAP_A)
    change(m)
    with pytest.raises(EngineError, match=problem):
        tko.price_case_a(tk_a, HEAD_A, m, lib)


# ---- case C: fill mock J-008's "to measure" items from a made-up take-off ---------------------------------------------

def j008_review():
    d = [{"id": "D1", "file": "J-008 drawing A-201.pdf", "sha256": "b" * 64, "pages": 1, "number": "A-201",
          "title": "First floor plan (mock)", "revision": "-", "scale": "1:50 at A1",
          "scale_check": {"status": "checked", "how": "made up"}}]
    return review("MOCK-C", "Dental practice first floor (made up take-off of mock J-008)", {
        "windows_doors": [ln("8.1", "FD30 door sets", 6, "nr", "counted", "Six doors counted", "2.8")],
        "internal_walls_stairs": [
            ln("9.1", "Surgery partitions 70 mm stud", 98.4, "m2", "dimensioned", "36.4 m x 2.7 m", "2.7"),
            ln("9.2", "Plant room enclosure 92 mm stud, 60 min", 112, "m2", "dimensioned", "41.5 m x 2.7 m", "2.7")],
        "finishes": [
            ln("12.1", "Dry lining on dabs, surgeries 1 and 2", 72.5, "m2", "dimensioned", "26.9 m x 2.7 m", "3.1"),
            ln("12.2", "Dry lining on dabs, surgeries 3 and 4", 67.5, "m2", "dimensioned", "25.0 m x 2.7 m", "3.1"),
            ln("12.3", "Bulkhead 300 x 300 mm around reception ceiling", 24, "m", "assumed",
               "Girth on plan; size not shown on A-201, 300 x 300 from the schedule", "3.3"),
            ln("12.4", "Skim and emulsion, new partitions both faces", 420.8, "m2", "dimensioned",
               "2 x (98.4 + 112)", "3.1"),
            ln("12.5", "Skim and emulsion to linings", 140, "m2", "dimensioned", "12.1 + 12.2", "3.1"),
            ln("12.6", "MF ceiling, corridor and reception", 64, "m2", "dimensioned", "16.0 m x 4.0 m", "3.3"),
            ln("12.7", "Grid ceiling 600 x 600, surgeries", 58, "m2", "dimensioned", "4 x 14.5 m2", "3.3")],
    }, [{"id": "Q1", "section": "finishes", "line_ref": "12.3", "text": "Bulkhead size not on A-201.",
         "asked_in_version": 1, "answers": []},
        {"id": "Q2", "section": "internal_walls_stairs", "text": "Partition heights not dimensioned.",
         "asked_in_version": 1, "answers": []}], drawings=d)


MAP_C = mapping("J-008", [
    ("8.1", "mapped", "nr", "EST-DOOR", "sure"), ("9.1", "mapped", "m2", "EST-PAR70", "sure"),
    ("9.2", "mapped", "m2", "EST-PAR92D", "sure"), ("12.1", "mapped", "m2", "EST-LINDD", "sure"),
    ("12.2", "mapped", "m2", "EST-LINDD", "sure"), ("12.3", "mapped", "m", "EST-BLKHD", "likely"),
    ("12.4", "mapped", "m2", "EST-SKMDEC", "sure"), ("12.5", "mapped", "m2", "EST-SKMDEC", "sure"),
    ("12.6", "mapped", "m2", "EST-CEIMF", "sure"), ("12.7", "mapped", "m2", "EST-CEIGR", "sure"),
])


@pytest.fixture(scope="module")
def j008():
    return {j["id"]: j for j in ev.load_mock(EVALS / "mock.v3.json")["jobs"]}["J-008"]


@pytest.fixture
def tk_c():
    return tko.read_review(json.loads(json.dumps(j008_review()), parse_float=D), "review.v1.json")


def scope_008():
    return load_json(EVALS / "scopes" / "J-008.blind.v1.json")


def test_fill_fills_to_measure_and_never_a_stated_qty(j008, tk_c, lib):
    sp = scope_008()
    before = copy.deepcopy(sp)
    req, rep = tko.fill_scope(j008["schedule"], sp, tk_c, MAP_C, lib)
    assert sp == before                                                       # the scope file is not changed
    assert check_request(req) == []
    assert {r: (f["qty"], f["lines"]) for r, f in rep["filled"].items()} == {
        "2.3": (D("140.0"), ["12.1", "12.2"]), "3.2": (D("24"), ["12.3"]), "4.2": (D("560.8"), ["12.4", "12.5"])}
    assert rep["filled"]["4.2"]["confidence"] == "likely"                     # the scope item's own "likely"
    assert rep["filled"]["3.2"]["confidence"] == "likely"                     # the take-off line's mapping
    items = {i["ref"]: i for i in req["items"]}
    assert items["2.1"]["qty"] == 96 and items["3.1"]["qty"] == 64           # stated qtys kept
    assert [c["item"] for c in rep["checks"]] == ["2.1"]                      # 98.4 measured vs 96 stated
    assert rep["unused"] == ["12.7"]                                          # grid ceiling: excluded by the MC
    assert {u["item"] for u in req["unpriced"]} == {"5.1"}                    # provisional sum stays a question


def test_fill_prices_and_closes_most_of_the_gap(j008, tk_c, lib):
    prelims = load_json(EVALS / "prelims.mock.v3.json")
    base = price_with_scope(j008["schedule"], scope_008(), lib, prelims)
    est, rep = tko.price_case_c(j008["schedule"], scope_008(), tk_c, MAP_C, lib, prelims)
    est = json.loads(dumps(est), parse_float=D)
    assert check_estimate(est) == []
    assert len(est["lines"]) == 7 and len(base["lines"]) == 4
    s0 = score(json.loads(dumps(base), parse_float=D), j008["sent"])
    s1 = score(est, j008["sent"])
    assert (s0.matched, s0.missed) == (4, 4) and (s1.matched, s1.missed) == (7, 1)   # only the provisional sum missed
    assert abs(s1.price_delta_pct) < abs(s0.price_delta_pct)
    asks = [(q.get("item"), q["text"]) for q in est["questions"]]
    assert any(i == "2.1" and "take-off measures 98.4 m2" in t for i, t in asks)
    assert ("12.3", "take-off Q1: Bulkhead size not on A-201.") in asks
    assert not any("Q2" in t for _, t in asks)                                # partitions section: no line used
    texts = [a["text"] for a in est["assumptions"]]
    assert any(t.startswith("qty 560.8 from take-off MOCK-C v1 lines 12.4, 12.5") for t in texts)
    assert any("12.7" in t and "no scope item uses" in t for t in texts)


def test_fill_leaves_a_shared_system_and_a_missing_line_as_questions(j008, tk_c, lib):
    sp = scope_008()
    extra = copy.deepcopy(next(e for e in sp["items"] if e["ref"] == "2.3"))
    extra.update(ref="6", clause="6", text="Dry lining to the plant room")
    sp["items"].append(extra)
    m = copy.deepcopy(MAP_C)
    m["items"] = [e for e in m["items"] if e["item"] != "12.3"] + [
        {"item": "12.3", "status": "unmapped", "unit": "m", "reason": "size not known", "question": "Which?",
         "to": "estimator"}]
    req, rep = tko.fill_scope(j008["schedule"], sp, tk_c, m, lib)
    assert set(rep["filled"]) == {"4.2"}
    assert "cannot be split between scope items 2.3, 6" in rep["not_filled"]["2.3"]
    assert rep["not_filled"]["3.2"] == "the take-off has no line mapped to EST-BLKHD"
    est, _ = tko.price_case_c(j008["schedule"], sp, tk_c, m, lib)
    q32 = next(q["text"] for q in est["questions"] if q.get("item") == "3.2")
    assert q32.startswith("to measure:") and q32.endswith("Not filled from the take-off: the take-off has no line "
                                                          "mapped to EST-BLKHD.")


def test_fill_refuses_a_bad_mapping(j008, tk_c, lib):
    m = copy.deepcopy(MAP_C)
    m["items"][3]["system"] = "EST-NONE"
    with pytest.raises(EngineError, match="system EST-NONE is not in the library"):
        tko.fill_scope(j008["schedule"], scope_008(), tk_c, m, lib)


# ---- command line and prompt ------------------------------------------------------------------------------------------

def test_command_line_lines_check_price_fill(tmp_path, capsys):
    tk = tmp_path / "review.v2.json"
    tk.write_text(json.dumps(case_a_review()))
    m = tmp_path / "m.json"
    m.write_text(json.dumps(MAP_A))
    assert tko.main(["lines", str(tk)]) == 0
    assert json.loads(capsys.readouterr().out)["lines"][0]["ref"] == "8.1"
    assert tko.main(["check", str(tk), "--job", "J-010", "--mapping", str(m), "--rates", str(RATES)]) == 0
    assert "6 mapped, 2 unmapped" in capsys.readouterr().out
    out = tmp_path / "est.json"
    assert tko.main(["price", str(tk), "--job", "J-010", "--return-by", "2026-12-22", "--mapping", str(m),
                     "--rates", str(RATES), "-o", str(out), "--xlsx", str(tmp_path / "d.xlsx")]) == 3
    assert check_estimate(load_json(out)) == [] and (tmp_path / "d.xlsx").exists()
    assert capsys.readouterr().err.count("NOT PRICED: ") == 2                  # the 2 unmapped lines (ADR 0020)
    assert tko.main(["price", str(tk), "--job", "J-010", "--mapping", str(m), "--rates", str(RATES)]) == 2
    assert tko.main(["price", str(tk), "--job", "J-010", "--return-by", "2026-12-22", "--mapping", str(m),
                     "--rates", str(RATES), "-o", str(m)]) == 2                      # never write an input
    tc, mc = tmp_path / "c.json", tmp_path / "mc.json"
    tc.write_text(json.dumps(j008_review()))
    mc.write_text(json.dumps(MAP_C))
    assert tko.main(["fill", str(tc), "--schedule", str(EVALS / "mock.v3.json"), "--job", "J-008",
                     "--scope", str(EVALS / "scopes" / "J-008.blind.v1.json"), "--mapping", str(mc),
                     "--rates", str(RATES), "-o", str(tmp_path / "c.est.json")]) == 3
    assert "2.3 filled: 140.0 from take-off lines 12.1, 12.2" in capsys.readouterr().out


def test_prompt_names_its_output_and_check():
    text = PROMPT.read_text()
    for must in ("mapping.v1", "map_takeoff.v1", "takeoff check", "NRM 1", "never copy NRM text"):
        assert must in text
