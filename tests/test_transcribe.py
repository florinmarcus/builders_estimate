"""Source documents to JSON (src/builders_estimate/transcribe.py, W2.24): a made-up schedule.v2 and request.v2
transcript checked against a made-up plain-text export. Faithful passes; a dropped clause, a changed number,
reordered clauses, a missing page, a duplicate ref and a dropped bill item are each caught. Made-up data only."""
import copy
import hashlib
import json
import zipfile
from email.message import EmailMessage

import pytest

from builders_estimate import transcribe as tr
from builders_estimate.schema import check_file, check_schedule

SHA = "a" * 64
EXPORT = ("Schedule of works, made-up job J-900, Rev A\n"
          "1 Supply and fix partition type P1 to the new\nconsulting rooms, 64 m2 in total.\n"
          "2 Form bulkhead along the corridor, length to be measured on site.\n"
          "3 Decoration: two coats emulsion to all new walls, one hundred and twelve square metres.\n"
          "Page 1 of 2\n\f"
          "Schedule of works, made-up job J-900, Rev A\n"
          "4 Ceilings by others.\n"
          "4.1 Provisional sum of £1,500 for making good after M&E.\n"
          "Signed for the main contractor\nPage 2 of 2\n\f")
CLAUSES = [("1", 1, "Supply and fix partition type P1 to the new consulting rooms, 64 m2 in total."),
           ("2", 1, "Form bulkhead along the corridor, length to be measured on site."),
           ("3", 1, "Decoration: two coats emulsion to all new walls, one hundred and twelve square metres."),
           ("4", 2, "Ceilings by others."),
           ("4.1", 2, "Provisional sum of £1,500 for making good after M&E.")]


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def source(prompt="transcribe_schedule.v1", fmt="pdf", pages=2, export=EXPORT, **more):
    out = {"document": "schedule.pdf", "format": fmt, "sha256": SHA, "pages": pages, "numbered": "in text",
           "prompt": prompt, "made_by": "Claude (made-up test)", "made_on": "2026-12-08",
           "text": {"name": "schedule.txt", "sha256": sha(export), "made_by": "pdftotext (made-up test)"},
           "skip": ["Schedule of works, made-up job J-900, Rev A", "Signed for the main contractor"]}
    return out | more


@pytest.fixture
def sched():
    return {"schema": "schedule.v2", "job": "J-900", "return_by": "2026-12-20", "vat_treatment": "not confirmed",
            "documents": [{"name": "schedule.pdf", "kind": "schedule", "sha256": SHA, "pages": 2}],
            "clauses": [{"ref": r, "page": p, "text": t} for r, p, t in CLAUSES], "source": source()}


def problems(doc, text=EXPORT):
    return tr.check(doc, text)[0]


def test_faithful_schedule_passes(sched, tmp_path):
    assert check_schedule(sched) == []           # schedule.v2 is read wherever a schedule.v1 is (pack, schedule.py)
    f = tmp_path / "schedule.json"
    f.write_text(json.dumps(sched))
    assert check_file(f) == []
    assert tr.check(sched, EXPORT) == ([], [])


def test_dropped_clause_is_caught(sched):
    del sched["clauses"][1]
    probs, notes = tr.check(sched, EXPORT)
    assert probs == ["text on page 1 is in no clause and not in source.skip: '2 form bulkhead along the corridor "
                     "length to be measured on site'"]
    assert notes == ["QUESTION: after 1 comes 3: is 2 missing from the source, or from the transcript?"]


def test_dropped_clause_gap_is_a_question_without_text(sched):
    del sched["clauses"][1]
    probs, notes = tr.check(sched)
    assert probs == []
    assert "QUESTION: after 1 comes 3: is 2 missing from the source, or from the transcript?" in notes
    assert any(n.startswith("NOT CHECKED: the words of the clauses") for n in notes)


def test_changed_number_is_caught(sched):
    sched["clauses"][0]["text"] = sched["clauses"][0]["text"].replace("64", "46")
    assert problems(sched) == ["clauses 1: not word for word as the text (page 1): '46' where the text has '64'"]


def test_changed_number_in_words_is_caught(sched):
    sched["clauses"][2]["text"] = sched["clauses"][2]["text"].replace("twelve", "twenty")
    assert problems(sched) == ["clauses 3: not word for word as the text (page 1): 'twenty' where the text has "
                               "'twelve'"]


def test_summarised_clause_is_caught(sched):
    sched["clauses"][1]["text"] = "Form bulkhead along the corridor."
    assert problems(sched) == ["text on page 1 is in no clause and not in source.skip: 'length to be measured on "
                               "site'"]
    sched["clauses"][1]["text"] = "Form bulkhead to the corridor, length to be measured."
    assert problems(sched) == ["clauses 2: not word for word as the text (page 1): 'to' where the text has 'along'",
                               "text on page 1 is in no clause and not in source.skip: 'on site'"]


def test_reordered_clauses_are_caught(sched):
    c = sched["clauses"]
    c[1], c[2] = c[2], c[1]
    assert problems(sched) == ["clauses 2: its words come before 3's in the text: out of order"]


def test_missing_page_is_caught(sched):
    del sched["clauses"][2]["page"]
    assert problems(sched) == ["clauses 3: no page (a pdf has fixed pages)"]


def test_wrong_page_and_page_going_back(sched):
    sched["clauses"][3]["page"] = 1
    assert problems(sched) == ["clauses 4: says page 1, the text has it on page 2"]
    sched["clauses"][4]["page"] = 3
    assert "clauses 4.1: page 3 is past the last page (2)" in problems(sched)
    sched["clauses"][4]["page"] = 2
    sched["clauses"][2]["page"] = 2
    assert "clauses 4: page 1 comes after page 2: out of order?" in problems(sched)


def test_clause_over_a_page_break_is_on_the_page_of_its_ref(sched):
    text = EXPORT.replace("3 Decoration:", "3\nPage 1 of 2\n\fSchedule of works, made-up job J-900, Rev A\nDecoration:")
    text = text.replace("Page 1 of 2\n\fSchedule of works, made-up job J-900, Rev A\n4 ", "4 ")
    sched["source"]["text"]["sha256"] = sha(text)
    assert tr.check(sched, text) == ([], [])     # 3 starts on page 1 (its number), its words are on page 2
    sched["clauses"][2]["page"] = 2
    assert problems(sched, text) == ["clauses 3: says page 2, the text has it on page 1"]


def test_duplicate_ref_is_caught(sched):
    sched["clauses"][4]["ref"] = "4"
    assert problems(sched) == ["clauses: ref '4' is used more than once"]


def test_ref_not_printed_is_caught(sched):
    sched["clauses"][4]["ref"] = "4.2"
    assert problems(sched) == ["clauses 4.2: ref '4.2' is not printed right before its words in the text",
                               "text on page 2 is in no clause and not in source.skip: '4.1'"]
    sched["source"]["numbered"] = "none"     # the reader numbered 1, 2, 3...: no ref in the text
    for n, c in enumerate(sched["clauses"], 1):
        c["ref"] = str(n)
    unnumbered = "".join(line.split(" ", 1)[1] if line[:1].isdigit() else line for line in EXPORT.splitlines(True))
    assert problems(sched, unnumbered) == []


def test_source_block_checks(sched):
    s = copy.deepcopy(sched)
    s["source"].update(sha256="b" * 64, prompt="transcribe_bill.v1", made_on="2026-02-30")
    del s["source"]["numbered"]
    assert problems(s) == ["source.prompt: 'transcribe_bill.v1' is not a transcribe_schedule prompt",
                           "source.made_on: '2026-02-30' is not a real date",
                           "source.sha256 is not the sha256 of 'schedule.pdf' in documents",
                           "source.numbered: say whether the clause refs are printed in the text (in text, auto, none)"]
    s = copy.deepcopy(sched)
    s["source"]["pages"] = 3
    s["documents"][0]["pages"] = 3
    assert problems(s) == ["source.pages 3: the text export has 2 pages"]
    s["source"]["document"] = "other.pdf"
    assert "source.document: 'other.pdf' is not in documents" in problems(s)
    s = copy.deepcopy(sched)
    del s["source"]
    assert problems(s) == ["(top): missing required field 'source'"]


def test_skip_text_left_out_and_questions_carried(sched):
    sched["source"]["skip"] = sched["source"]["skip"][:1]
    assert problems(sched) == ["text on page 2 is in no clause and not in source.skip: 'signed for the main "
                               "contractor'"]
    sched["source"]["skip"].append("Signed for the main contractor")
    sched["source"]["questions"] = [{"ref": "4.1", "page": 2, "text": "the figure after the £ is smudged"},
                                    {"ref": "", "text": "no return date is printed"}]
    assert tr.check(sched, EXPORT) == ([], ["QUESTION: 4.1: the figure after the £ is smudged",
                                            "QUESTION: no return date is printed"])


def test_v1_is_not_a_transcript(sched):
    sched["schema"] = "schedule.v1"
    assert tr.check(sched, EXPORT)[0] == ["schema is 'schedule.v1': a transcript is schedule.v2 or request.v2"]


def test_command_exit_codes(sched, tmp_path, capsys):
    f, t = tmp_path / "schedule.json", tmp_path / "schedule.txt"
    t.write_text(EXPORT, encoding="utf-8")
    f.write_text(json.dumps(sched))
    assert tr.main(["check", str(f), "--text", str(t)]) == 0
    assert "ok, 5 clauses, words checked against" in capsys.readouterr().out
    assert tr.main(["check", str(f)]) == 0
    assert "NOT CHECKED" in capsys.readouterr().out
    t.write_text(EXPORT.replace("64", "46"), encoding="utf-8")
    assert tr.main(["check", str(f), "--text", str(t)]) == 1
    assert "not the export named" in capsys.readouterr().err
    pdf = tmp_path / "schedule.pdf"
    pdf.write_bytes(b"%PDF made up")
    assert tr.main(["check", str(f), "--source", str(pdf)]) == 1
    assert "not the file transcribed" in capsys.readouterr().err
    assert tr.main(["check", str(tmp_path / "none.json")]) == 1
    assert tr.main([]) == 2
    assert tr.main(["check"]) == 2


def test_word_file_and_email_are_read_here(sched, tmp_path):
    body = "\n".join(f"{r} {t}" for r, _, t in CLAUSES)
    paras = "".join(f"<w:p><w:r><w:t>{line.replace('&', '&amp;')}</w:t></w:r></w:p>" for line in body.split("\n"))
    docx = tmp_path / "schedule.docx"
    with zipfile.ZipFile(docx, "w") as z:
        z.writestr("word/document.xml", f'<?xml version="1.0"?><w:document xmlns:w="x"><w:body>{paras}'
                                        f'</w:body></w:document>')
    assert "M&E" in tr.docx_text(docx)
    msg = EmailMessage()
    msg["Subject"] = "Made-up scope J-900"
    msg.set_content("Hello,\n\n" + body + "\n\nRegards\n")
    eml = tmp_path / "scope.eml"
    eml.write_bytes(bytes(msg))
    for path, fmt, skip in ((docx, "docx", []), (eml, "eml", ["Hello", "Regards"])):
        doc = copy.deepcopy(sched)
        doc["documents"][0].update(name=path.name, sha256=tr.sha256(path))
        doc["documents"][0].pop("pages")
        doc["source"] = source(fmt=fmt, export=body, document=path.name, sha256=tr.sha256(path), skip=skip)
        doc["source"].pop("pages")
        doc["source"].pop("text")
        for c in doc["clauses"]:
            c.pop("page")
        assert tr.check(doc, tr.source_text(path, fmt), source_path=path) == ([], []), fmt
        f = tmp_path / f"{fmt}.json"
        f.write_text(json.dumps(doc))
        assert tr.main(["check", str(f), "--source", str(path)]) == 0
        doc["clauses"][0]["text"] = doc["clauses"][0]["text"].replace("P1", "P2")
        assert tr.check(doc, tr.source_text(path, fmt))[0] == [
            "clauses 1: not word for word as the text (page 1): 'p2' where the text has 'p1'"]


# ---- a bill that is not a workbook (request.v2) -----------------------------------------------------------------

BILL = ("BILL No 2 PARTITIONS\nItem Description Qty Unit Rate £\n"
        "A Partition type P1, 100 mm metal stud, 1,250 m2\n  two layers 12.5 mm board each side\n"
        "B Partition type P2 as A but one layer each side 340 m2\n"
        "C Door set, single leaf, 926 mm leaf 12 nr\n"
        "Carried to collection\nPage 1 of 1\n\f")
ITEMS = [("2/A", "A", "Partition type P1, 100 mm metal stud, two layers 12.5 mm board each side", 1250, "1,250", "m2"),
         ("2/B", "B", "Partition type P2 as A but one layer each side", 340, "340", "m2"),
         ("2/C", "C", "Door set, single leaf, 926 mm leaf", 12, "12", "nr")]


@pytest.fixture
def bill():
    return {"schema": "request.v2",
            "request": {"id": "J-901", "case": "B", "return_by": "2026-12-20", "vat_treatment": "not confirmed"},
            "documents": [{"name": "bill.pdf", "kind": "bill", "sha256": SHA, "pages": 1}],
            "items": [{"ref": r, "ref_text": rt, "source": "bill", "description": d, "qty": q, "qty_text": qt,
                       "unit": u, "document": "bill.pdf", "page": 1} for r, rt, d, q, qt, u in ITEMS],
            "mapping": [], "unpriced": [],
            "source": source(prompt="transcribe_bill.v1", pages=1, export=BILL, document="bill.pdf",
                             skip=[], numbered="in text")}


def test_faithful_bill_passes(bill, tmp_path):
    assert tr.check(bill, BILL) == ([], [])
    f = tmp_path / "request.json"
    f.write_text(json.dumps(bill))
    assert check_file(f) == []   # a transcript is not mapped yet


def test_bill_dropped_item_is_caught(bill):
    del bill["items"][1]
    assert problems(bill, BILL) == ["text on page 1 has a qty in no item: 'p2 as a but one layer each side 340 m2'"]


def test_bill_changed_qty_is_caught(bill):
    bill["items"][0]["qty"] = 1205
    assert problems(bill, BILL) == ["items 2/A: qty 1205 is not the qty printed ('1,250')"]
    bill["items"][0].update(qty=125, qty_text="125")
    assert problems(bill, BILL) == ["items 2/A: not word for word as the text (page 1): '1,250' in the text is missing",
                                    "items 2/A: qty '125' is not printed with the item in the text"]


def test_bill_changed_description_and_unit(bill):
    bill["items"][2]["description"] = "Door set, single leaf, 826 mm leaf"
    assert problems(bill, BILL) == ["items 2/C: not word for word as the text (page 1): '826' where the text has "
                                    "'926'"]
    bill["items"][2]["description"] = "Door set, single leaf, 926 mm leaf"
    bill["items"][2]["qty_text"] = "12 m2"
    assert problems(bill, BILL) == ["items 2/C: unit 'nr' is not the unit printed ('12 m2')"]


def test_bill_qty_text_rules_and_gaps(bill):
    del bill["items"][0]["qty_text"]
    assert problems(bill, BILL) == ["items 2/A: no qty_text: copy the qty as printed"]
    bill["items"][0]["qty_text"] = "1,250"
    bill["request"]["case"] = "C"
    assert problems(bill, BILL) == ["request.case: a bill transcript is case B, not C"]
    bill["request"]["case"] = "B"
    bill["items"][2]["ref"] = "2/D"
    assert tr.check(bill)[1][0] == "QUESTION: after 2/B comes 2/D: is 2/C missing from the source, or from the transcript?"
    assert tr.numbering_gaps(["3/H", "3/J"]) == []   # bills leave out I and O
