"""Tests for the test A runner and scorer helpers (no network)."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trial"))
import testa  # noqa: E402
import testa_score  # noqa: E402


def test_points_per_metre_matches_oce_scale_helper():
    assert abs(testa.points_per_metre(100) - 28.3465) < 1e-3
    assert testa.points_per_metre(None) is None and testa.points_per_metre(0) is None


def test_rows_from_both_tools_in_judge_shape(tmp_path):
    ws = {"workspace": {"worksheets": [{"name": "Walls", "items": [
        {"entityName": "Partition", "description": "type A", "quantity": 12.5, "uom": "m2"}]}]}}
    ms = [{"type": "count", "count_value": 4, "measurement_value": None, "measurement_unit": "pcs",
           "annotation": "door", "page": 1, "document_name": "GF.pdf"}]
    rows = testa.bidwright_rows(ws) + testa.oce_rows(ms)
    testa.write_csv(tmp_path / "t.csv", rows)
    got = list(csv.DictReader(open(tmp_path / "t.csv")))
    assert got[0] == {"section": "Walls", "description": "Partition - type A", "quantity": "12.5", "unit": "m2"}
    assert got[1]["quantity"] == "4" and got[1]["section"] == "GF.pdf p1"


def test_names_keep_folders(monkeypatch, tmp_path):
    monkeypatch.setattr(testa, "ROOT", tmp_path)
    assert testa.name(tmp_path / "A" / "x.pdf") == "A/x.pdf"


def test_draft_from_csv_is_a_valid_draft(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "golden"))
    import judge
    p = tmp_path / "t.csv"
    p.write_text("section,description,quantity,unit\nWalls,Partition,120,m²\nDoors,door,4,pcs\nX,note,,\n")
    d = testa_score.draft_from_csv(p, "job-x")
    assert judge.check_draft(d) == []
    assert [ln["unit"] for ln in d["lines"]] == ["m2", "nr", None]
    p.write_text("section,description,quantity,unit\nA,prelims,1,LS\nB,fill,3,m3\n")
    d = testa_score.draft_from_csv(p, "job-x")
    assert judge.check_draft(d) == [] and [ln["unit"] for ln in d["lines"]] == ["sum", None]


def test_us_units_become_uk_names_at_export(tmp_path):
    rows = [{"section": "s", "description": "d", "quantity": 1, "unit": u} for u in ("EA", "LS", "pcs", "m2", "HR")]
    testa.write_csv(tmp_path / "t.csv", rows)
    assert [r["unit"] for r in csv.DictReader(open(tmp_path / "t.csv"))] == ["nr", "item", "nr", "m2", "HR"]


def test_resume_only_a_run_that_started_but_never_ended(tmp_path):
    import json
    assert testa._resumable(tmp_path) is None
    (tmp_path / "run.json").write_text(json.dumps({"project_id": "p1", "started": 1.0}))
    assert testa._resumable(tmp_path)["project_id"] == "p1"
    (tmp_path / "run.json").write_text(json.dumps({"project_id": "p1", "started": 1.0, "ended": 2.0}))
    assert testa._resumable(tmp_path) is None
    (tmp_path / "run.json").write_text(json.dumps({"project_id": "p1"}))
    assert testa._resumable(tmp_path) is None
