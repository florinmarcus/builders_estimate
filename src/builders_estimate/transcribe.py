"""Source documents to JSON: check that Claude's transcript of a schedule or a bill is faithful to the source (W2.24).
Plain code, standard library only, no model, no network.

Claude (on the firm's plan, rule 6) follows prompts/transcribe_schedule.v1.md to copy a schedule of works, scope
email or tender letter (PDF, Word, email) into a schedule.v2 file, or prompts/transcribe_bill.v1.md to copy a bill
that is not a workbook (PDF, scan) into a request.v2 file. Each holds a source block: the file's sha256, the prompt,
a page per clause or item, the text left out on purpose (skip) and the reader's questions.

Plain code cannot read a PDF's words reliably with the standard library, so the words are checked against a
plain-text export of the source: pdftotext's output (or Word's "Save as plain text"), given with --text. A Word file,
an email (.eml) or a text file is read by this module itself (--source). Each clause or item must be in the export
word for word and in order, on the page it says; every other word of a schedule must be in source.skip; a bill line
with a qty that is not in the transcript is refused. Without an export, only the shape, sha256, pages, refs and
qty-as-printed checks run, and the output says the words were NOT CHECKED.

  python3 -m builders_estimate.transcribe check FILE.json [--text EXPORT.txt] [--source ORIGINAL]

Exit codes (ADR 0020): 0 the transcript passes (QUESTION and NOT CHECKED lines may follow); 1 it has a problem (each
listed); 2 the command is wrong. Design: architecture/design/schedule.md#transcript, priced-bill.md#transcript.
"""
from __future__ import annotations

import argparse
import difflib
import email
import email.policy
import hashlib
import re
import sys
import zipfile
from decimal import Decimal
from pathlib import Path

from builders_estimate.schedule import _unit_at, read_qty, tokens
from builders_estimate.schema import _date_ok, check_request, check_schedule, load_json

FIXED_PAGES = ("pdf", "image")      # formats with fixed pages: every clause or item needs a page
READS = ("docx", "eml", "txt")      # formats this module reads itself
LETTERS_LEFT_OUT = "io"             # bills often skip item letters I and O: H then J is not a gap
MAX_SKIPPED = 8                     # bill: most column words (ref, qty, unit) one description may be split by


def kind_of(doc: dict) -> str:
    """'schedule' for a schedule.v2, 'bill' for a request.v2, else ''."""
    return {"schedule.v2": "schedule", "request.v2": "bill"}.get(doc.get("schema") if isinstance(doc, dict) else None, "")


def entries(doc: dict) -> tuple[str, list[dict]]:
    """('clauses', clauses) of a schedule or ('items', items) of a bill."""
    return ("clauses", doc["clauses"]) if kind_of(doc) == "schedule" else ("items", doc["items"])


def sha256(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---- checks without the source file -----------------------------------------------------------------------------

def check_source(doc: dict) -> list[str]:
    """The source block of a schedule.v2 or request.v2 (shape already checked): the prompt fits the file kind, a real
    date, the document is in documents with the same sha256 and pages, a page for every clause or item of a PDF or
    scan (within the page count, never going back), and for a bill each qty as printed reads as the item's qty."""
    kind, src = kind_of(doc), doc["source"]
    label, rows = entries(doc)
    out = []
    if not src["prompt"].startswith(f"transcribe_{kind}."):
        out.append(f"source.prompt: {src['prompt']!r} is not a transcribe_{kind} prompt")
    out += _date_ok(src["made_on"], "source.made_on")
    named = {d["name"]: d for d in doc["documents"]}
    d = named.get(src["document"])
    if d is None:
        out.append(f"source.document: {src['document']!r} is not in documents")
    else:
        if d["sha256"] != src["sha256"]:
            out.append(f"source.sha256 is not the sha256 of {src['document']!r} in documents")
        if "pages" in d and "pages" in src and d["pages"] != src["pages"]:
            out.append(f"source.pages {src['pages']} is not the page count of {src['document']!r} in documents")
    if kind == "schedule" and "numbered" not in src:
        out.append("source.numbered: say whether the clause refs are printed in the text (in text, auto, none)")
    fixed = src["format"] in FIXED_PAGES
    if fixed and "pages" not in src:
        out.append(f"source.pages: a {src['format']} has fixed pages; give the page count")
    last = 0
    for e in rows:
        page = e.get("page")
        if page is None:
            if fixed:
                out.append(f"{label} {e['ref']}: no page (a {src['format']} has fixed pages)")
            continue
        if "pages" in src and page > src["pages"]:
            out.append(f"{label} {e['ref']}: page {page} is past the last page ({src['pages']})")
        if page < last:
            out.append(f"{label} {e['ref']}: page {page} comes after page {last}: out of order?")
        last = max(last, page)
    if kind == "bill":
        out += _check_bill_rows(doc)
    return out


def _check_bill_rows(doc: dict) -> list[str]:
    out = []
    if doc["request"]["case"] != "B":
        out.append(f"request.case: a bill transcript is case B, not {doc['request']['case']}")
    for it in doc["items"]:
        at = f"items {it['ref']}"
        if it["source"] != "bill":
            out.append(f"{at}: source {it['source']!r}; a bill transcript holds bill items only")
        if it["qty"] is None:
            if "qty_text" in it:
                out.append(f"{at}: qty_text {it['qty_text']!r} but no qty")
            continue
        if "qty_text" not in it:
            out.append(f"{at}: no qty_text: copy the qty as printed")
            continue
        value, unit = read_qty(it["qty_text"])
        if value is None or value != Decimal(str(it["qty"])):
            out.append(f"{at}: qty {it['qty']} is not the qty printed ({it['qty_text']!r})")
        if unit is not None and unit != it["unit"]:
            out.append(f"{at}: unit {it['unit']!r} is not the unit printed ({it['qty_text']!r})")
    return out


def _ref_parts(ref: str) -> tuple[str, str] | None:
    """(parent, last part) of a ref: '2.3' -> ('2', '3'), '4/B' -> ('4', 'b'), '7' -> ('', '7'); None if the last
    part is neither a number nor one letter."""
    m = re.fullmatch(r"(?:(.*)[./])?([0-9]+|[A-Za-z])", ref)
    return (m.group(1) or "", m.group(2).lower()) if m else None


def numbering_gaps(refs: list[str]) -> list[str]:
    """Questions, not problems: a number or letter skipped between two refs with the same parent, in the order
    given (2.3 then 2.5: is 2.4 missing?). Letters I and O are not counted (bills often leave them out)."""
    out, last = [], {}
    for ref in refs:
        parts = _ref_parts(ref)
        if parts is None:
            continue
        parent, part = parts
        prev = last.get(parent)
        last[parent] = (ref, part)
        if prev is None or prev[1].isdigit() != part.isdigit():
            continue
        if part.isdigit():
            missing = [str(n) for n in range(int(prev[1]) + 1, int(part))]
        else:
            missing = [chr(c) for c in range(ord(prev[1]) + 1, ord(part)) if chr(c) not in LETTERS_LEFT_OUT]
            missing = [m.upper() if ref[-1].isupper() else m for m in missing]
        missing = [ref[:-1 if not part.isdigit() else -len(part)] + m for m in missing]
        if missing:
            out.append(f"after {prev[0]} comes {ref}: is {', '.join(missing)} missing from the source, or from the "
                       f"transcript?")
    return out


# ---- reading the text of a source the standard library can read -------------------------------------------------

def docx_text(path: str | Path) -> str:
    """The words of a Word .docx, one paragraph a line (tables cell by cell). Word's list numbering is not in the
    text (source.numbered 'auto')."""
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    lines = []
    for para in re.findall(r"<w:p[ >].*?</w:p>|<w:p/>", xml, flags=re.S):
        para = re.sub(r"<w:tab/>|<w:br[^>]*/>", " ", para)
        words = "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", para))
        lines.append(_unescape(words))
    return "\n".join(lines)


def _unescape(text: str) -> str:
    for a, b in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'"), ("&amp;", "&")):
        text = text.replace(a, b)
    return text


def eml_text(path: str | Path) -> str:
    """The plain text part of an email (.eml). Its headers (subject, from) are not part of it."""
    msg = email.message_from_bytes(Path(path).read_bytes(), policy=email.policy.default)
    body = msg.get_body(preferencelist=("plain",))
    if body is None:
        raise ValueError(f"{path}: no plain text part; give a text export with --text")
    return body.get_content()


def source_text(path: str | Path, fmt: str) -> str:
    """The text of a docx, eml or txt source, read here."""
    if fmt == "docx":
        return docx_text(path)
    if fmt == "eml":
        return eml_text(path)
    return Path(path).read_text(encoding="utf-8")


# ---- the words: the transcript against the text -----------------------------------------------------------------

def _page_tokens(text: str) -> tuple[list[str], list[int], int]:
    """(tokens, page of each, page count). Pages are split at form feeds, as pdftotext writes them."""
    toks, pages = [], []
    parts = text.split("\f")
    if len(parts) > 1 and not parts[-1].strip():
        parts = parts[:-1]
    for n, part in enumerate(parts, 1):
        t = tokens(part)
        toks += t
        pages += [n] * len(t)
    return toks, pages, len(parts)


def _find(seq: list[str], sub: list[str], start: int, stop: int | None = None) -> int | None:
    stop = len(seq) if stop is None else stop
    for i in range(start, stop - len(sub) + 1):
        if seq[i:i + len(sub)] == sub:
            return i
    return None


def _skip_marks(toks: list[str], skip: list[str]) -> list[bool]:
    """True for each token that is in source.skip (every place it is) or in a page number line (page 2 of 5)."""
    marks = [False] * len(toks)
    for text in skip:
        sub = tokens(text)
        i = _find(toks, sub, 0) if sub else None
        while i is not None:
            marks[i:i + len(sub)] = [True] * len(sub)
            i = _find(toks, sub, i + len(sub))
    for i, t in enumerate(toks):
        if t == "page" and i + 1 < len(toks) and toks[i + 1].isdigit():
            n = 4 if i + 3 < len(toks) and toks[i + 2] == "of" and toks[i + 3].isdigit() else 2
            marks[i:i + n] = [True] * n
    return marks


def _loose_find(seq: list[str], sub: list[str], start: int, allowed: set[str]) -> tuple[int, int] | None:
    """(start, end) of sub in seq from start, in order, with at most MAX_SKIPPED column words (allowed: the item's
    ref, qty and unit) between its words, as a table's text export interleaves them."""
    for i in range(start, len(seq)):
        if seq[i] != sub[0]:
            continue
        j, k, skipped = i, 0, 0
        while j < len(seq) and k < len(sub):
            if seq[j] == sub[k]:
                k += 1
            elif seq[j] in allowed and skipped < MAX_SKIPPED:
                skipped += 1
            else:
                break
            j += 1
        if k == len(sub):
            return i, j
    return None


def _diff(want: list[str], seq: list[str], start: int, ignore: set[str]) -> tuple[int, int, list[str]] | None:
    """The nearest place after start where most of want's words are, and how it differs: (start, end, differences).
    None when less than half of want is there. Words of the text in ignore (a bill's column words) are no
    difference."""
    window = seq[start:start + 2 * len(want) + 10]
    blocks = [b for b in difflib.SequenceMatcher(None, want, window, autojunk=False).get_matching_blocks() if b.size]
    while len(blocks) > 1 and blocks[-1].size == 1 and blocks[-1].b - (blocks[-2].b + blocks[-2].size) > 3:
        blocks.pop()                                # one word far off (m2 of the next clause) is not this one
    if sum(b.size for b in blocks) < max(2, len(want) / 2):
        return None
    lo, hi = blocks[0].b, blocks[-1].b + blocks[-1].size
    diffs = []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, want, window[lo:hi], autojunk=False).get_opcodes():
        a, b = " ".join(want[a1:a2]), " ".join(w for w in window[lo + b1:lo + b2] if w not in ignore)
        if op == "replace" and not b:
            op = "delete"
        if op == "insert" and not b:
            continue
        if op == "replace":
            diffs.append(f"{a!r} where the text has {b!r}")
        elif op == "delete":
            diffs.append(f"{a!r} is not in the text")
        elif op == "insert":
            diffs.append(f"{b!r} in the text is missing")
    return start + lo, start + hi, diffs


def check_words(doc: dict, text: str) -> list[str]:
    """Every clause or item of the transcript against the source's plain text: found word for word (case, spacing
    and punctuation aside: schedule.py:tokens), in order, on its page; the ref printed with it (a schedule numbered
    in the text; a bill's ref_text). A bill item's qty as printed comes with it and reads as its qty. Words of a
    schedule that are in no clause and not in source.skip are refused; in a bill, a qty and unit in no item are."""
    kind, src = kind_of(doc), doc["source"]
    label, rows = entries(doc)
    raw, raw_pages, count = _page_tokens(text)
    out = []
    if src["format"] in FIXED_PAGES and "\f" in text and "pages" in src and count != src["pages"]:
        out.append(f"source.pages {src['pages']}: the text export has {count} pages")
    marks = _skip_marks(raw, src.get("skip", []))
    keep = [i for i, m in enumerate(marks) if not m]
    seq, pages = [raw[i] for i in keep], [raw_pages[i] for i in keep]
    covered = [False] * len(seq)
    cursor, prev = 0, None

    def cover(a: int, b: int) -> None:
        covered[a:b] = [True] * (b - a)

    units = {t for t in seq if _unit_at([t], 0)}
    for e in rows:
        at = f"{label} {e['ref']}"
        words = tokens(e["text"] if kind == "schedule" else e["description"])
        if not words:
            continue
        if kind == "schedule":
            def find(start, words=words):
                pos = _find(seq, words, start)
                return None if pos is None else (pos, pos + len(words))
        else:
            allowed = set(tokens(e.get("ref_text", "")) + tokens(e.get("qty_text", ""))) | units

            def find(start, words=words, allowed=allowed):
                return _loose_find(seq, words, start, allowed)
        span, moves = find(cursor), True
        if span is None:
            earlier = find(0)
            if earlier is not None and earlier[0] < cursor:
                out.append(f"{at}: its words come before {prev}'s in the text: out of order")
                span, moves = earlier, False
            else:
                near = _diff(words, seq, cursor, allowed if kind == "bill" else set())
                if near is None:
                    out.append(f"{at}: its words are not in the text export")
                    continue
                a, b, diffs = near
                out.append(f"{at}: not word for word as the text (page {pages[a]}): {'; '.join(diffs[:4])}")
                span = (a, b)
        a, b = span
        cover(a, b)
        starts = a                                  # the page of the ref when it is printed, else of the words
        ref_words = tokens(e.get("ref_text", e["ref"]) if kind == "bill" else e["ref"])
        if ref_words and (kind == "bill" or src.get("numbered") == "in text"):
            r = _find(seq, ref_words, max(0, a - len(ref_words) - 3), a)
            if r is not None:
                cover(r, r + len(ref_words))
                starts = r
            elif words[:len(ref_words)] != ref_words:
                shown = e.get("ref_text", e["ref"]) if kind == "bill" else e["ref"]
                out.append(f"{at}: ref {shown!r} is not printed right before its words in the text")
        if e.get("page") is not None and pages[starts] != e["page"]:
            out.append(f"{at}: says page {e['page']}, the text has it on page {pages[starts]}")
        if kind == "bill" and e.get("qty_text"):
            qty = tokens(e["qty_text"])
            q = _find(seq, qty, max(0, a - len(qty) - 4), min(len(seq), b + len(qty) + 4))
            if q is None:
                out.append(f"{at}: qty {e['qty_text']!r} is not printed with the item in the text")
            else:
                cover(q, q + len(qty))
                if _unit_at(seq, q + len(qty)):
                    cover(q + len(qty), q + len(qty) + 1)
                b = max(b, q + len(qty))
        if moves:
            cursor, prev = b, e["ref"]
    out += _left_over(kind, seq, pages, covered)
    return out


def _left_over(kind: str, seq: list[str], pages: list[int], covered: list[bool]) -> list[str]:
    """Stretches of the text in no clause or item: a schedule's are refused unless in source.skip; a bill's only
    when they hold a qty and a unit (an item left out)."""
    out, i = [], 0
    while i < len(seq):
        if covered[i]:
            i += 1
            continue
        j = i
        while j < len(seq) and not covered[j]:
            j += 1
        words = seq[i:j]
        if kind == "schedule":
            shown = " ".join(words[:12]) + (" ..." if len(words) > 12 else "")
            out.append(f"text on page {pages[i]} is in no clause and not in source.skip: {shown!r}")
        else:
            for k in range(i, j):
                if seq[k][0].isdigit() and _unit_at(seq, k + 1):
                    shown = " ".join(seq[max(i, k - 8):k + 2])
                    out.append(f"text on page {pages[k]} has a qty in no item: {shown!r}")
        i = j
    return out


# ---- all checks, command line -----------------------------------------------------------------------------------

def check(doc: dict, text: str | None = None, text_path: str | Path | None = None,
          source_path: str | Path | None = None) -> tuple[list[str], list[str]]:
    """(problems, notes) for one transcript. text: the source's plain text (from --text, or read from a docx, eml or
    txt source); text_path: the export file, checked against source.text; source_path: the file transcribed, checked
    against source.sha256. Notes are QUESTION and NOT CHECKED lines: they do not fail the check."""
    kind = kind_of(doc)
    if not kind:
        return [f"schema is {doc.get('schema') if isinstance(doc, dict) else None!r}: a transcript is schedule.v2 or "
                f"request.v2"], []
    problems = check_schedule(doc) if kind == "schedule" else check_request(doc, mapped=False)
    if problems:
        return problems, []
    src = doc["source"]
    label, rows = entries(doc)
    notes = [f"QUESTION: {q}" for q in numbering_gaps([e["ref"] for e in rows])]
    notes += [f"QUESTION: {(q['ref'] + ': ') if q.get('ref') else ''}{q['text']}" for q in src.get("questions", [])]
    if source_path is not None and sha256(source_path) != src["sha256"]:
        problems.append(f"{source_path}: its sha256 is not source.sha256: not the file transcribed")
    if text_path is not None:
        if "text" not in src:
            problems.append("source.text: name the text export the words were checked against (name, sha256, made_by)")
        elif sha256(text_path) != src["text"]["sha256"]:
            problems.append(f"{text_path}: its sha256 is not source.text.sha256: not the export named")
    if text is None:
        notes.append(f"NOT CHECKED: the words of the {label} against the source (no text export: give --text, or "
                     f"--source for a Word file, email or text file)")
    else:
        problems += check_words(doc, text)
        if text_path is not None and "the reader" in src.get("text", {}).get("made_by", "").lower():
            notes.append("NOT CHECKED: the reader wrote the text export itself, so a word it misread is in both")
    return problems, notes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.transcribe", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check a schedule.v2 or request.v2 transcript")
    c.add_argument("file", help="schedule.v2 or request.v2 file written by Claude")
    c.add_argument("--text", help="plain-text export of the source (pdftotext output, Word saved as text)")
    c.add_argument("--source", help="the source file itself: sha256 checked; a docx, eml or txt is read here")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        doc = load_json(a.file)
        text = None
        if a.text:
            text = Path(a.text).read_text(encoding="utf-8")
        elif a.source and isinstance(doc, dict) and doc.get("source", {}).get("format") in READS:
            text = source_text(a.source, doc["source"]["format"])
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
        print(f"cannot read: {e}", file=sys.stderr)
        return 1
    problems, notes = check(doc, text, a.text, a.source)
    if problems:
        for p in problems:
            print(f"- {p}", file=sys.stderr)
        return 1
    label, rows = entries(doc)
    how = f"words checked against {a.text or a.source}" if text is not None else "words not checked"
    print(f"{a.file}: ok, {len(rows)} {label}, {how}")
    for n in notes:
        print(n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
