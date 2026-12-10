"""Client tool Claude uses to fill Draft Estimate Lines (src/builders_estimate/app_client.py, W2.37): what may be sent,
line merging, request shapes for REST and MCP, error parsing, no secret in repr. No network. Made-up data only."""
import json
import urllib.parse

import pytest

from builders_estimate import app_client as ac

EXISTING = [
    {"name": "row1", "idx": 1, "section": "Partitions", "line_ref": "1.1", "description": "Stud wall", "qty": 55.2,
     "unit": "m2", "build_up": "EST-PAR70", "line_status": "priced", "source_ref": "tender item 1",
     "rate": 28.14, "cost_rate": 25.0, "amount": 1553.33, "provisional_sum": 0, "doctype": "Estimate Line"},
    {"name": "row2", "idx": 2, "section": "Provisional", "description": "Ironmongery", "qty": 1, "unit": "item",
     "line_status": "included", "provisional_sum": 1, "provisional_amount": 800.0, "amount": 800.0},
]


@pytest.mark.parametrize("field", ac.MONEY_FIELDS)
def test_money_fields_are_never_sent(field):
    with pytest.raises(ac.ClientError, match="server prices"):
        ac.clean_line({"description": "x", "line_status": "priced", field: 1}, new=True)


def test_unknown_field_refused_and_row_key_not_sent():
    with pytest.raises(ac.ClientError, match="unknown line field: owner"):
        ac.clean_line({"owner": "x"}, new=False)
    assert ac.clean_line({"row": "row1", "qty": 3}, new=False) == {"qty": 3}


@pytest.mark.parametrize("change, msg", [
    ({"line_status": "priced"}, "needs description"),
    ({"description": "x"}, "needs line_status"),
    ({"description": "x", "line_status": "priced", "qty": -1}, "qty must be"),
    ({"description": "x", "line_status": "priced", "qty": "3"}, "qty must be"),
    ({"description": "x", "line_status": "priced", "qty": True}, "qty must be"),
    ({"description": "x", "line_status": "priced", "unit": "sqm"}, "unit must be"),
    ({"description": "x", "line_status": "done"}, "line_status must be"),
    ({"description": "x", "line_status": "priced", "confidence": "maybe"}, "confidence must be"),
])
def test_bad_new_lines_refused(change, msg):
    with pytest.raises(ac.ClientError, match=msg):
        ac.clean_line(change, new=True)


def test_merge_keeps_rows_drops_money_keeps_provisional_sum():
    out = ac.merge_lines(EXISTING, [])
    assert [r["name"] for r in out] == ["row1", "row2"]
    assert all(k not in r for r in out for k in ("rate", "cost_rate", "amount", "idx", "doctype"))
    assert out[1]["provisional_sum"] == 1 and out[1]["provisional_amount"] == 800.0
    assert EXISTING[0]["rate"] == 28.14  # input not changed


def test_merge_updates_named_row_and_appends_new_line():
    out = ac.merge_lines(EXISTING, [{"row": "row1", "qty": 60},
                                    {"description": "Doorsets", "qty": 6, "unit": "nr", "line_status": "TBC"}])
    assert out[0]["qty"] == 60 and out[0]["build_up"] == "EST-PAR70"
    assert out[2] == {"description": "Doorsets", "qty": 6, "unit": "nr", "line_status": "TBC"}


def test_merge_refuses_unknown_row_and_forged_rate_on_update():
    with pytest.raises(ac.ClientError, match="no line row"):
        ac.merge_lines(EXISTING, [{"row": "nope", "qty": 1}])
    with pytest.raises(ac.ClientError, match="server prices"):
        ac.merge_lines(EXISTING, [{"row": "row1", "rate": 999}])
    with pytest.raises(ac.ClientError, match="must be an object"):
        ac.merge_lines(EXISTING, ["row1"])


def test_new_estimate_is_an_empty_draft():
    assert ac.new_estimate("J-1", "Mock", 2) == {"job_ref": "J-1", "job_title": "Mock", "revision": 2,
                                                 "status": "Draft", "lines": []}
    with pytest.raises(ac.ClientError):
        ac.new_estimate("", "Mock")


def test_summary_trims_the_document():
    s = ac.summary({"name": "J-1-R0", "status": "Draft", "grand_total": 10, "owner": "x", "lines": EXISTING})
    assert "owner" not in s and s["grand_total"] == 10
    assert set(s["lines"][0]) == set(ac.SHOW_LINE) and "doctype" not in s["lines"][0]


def test_rest_requests():
    m, path, body = ac.rest_request("build_ups")
    assert m == "GET" and path.startswith("/api/resource/Build-up?") and body is None
    q = urllib.parse.parse_qs(path.split("?", 1)[1])
    assert json.loads(q["filters"][0]) == [["disabled", "=", 0]] and q["limit_page_length"] == ["0"]
    assert ac.rest_request("get", name="J 1") == ("GET", "/api/resource/Estimate/J%201", None)
    assert ac.rest_request("create", data={"a": 1}) == ("POST", "/api/resource/Estimate", {"a": 1})
    assert ac.rest_request("update", name="J-1-R0", data={"lines": []}) == (
        "PUT", "/api/resource/Estimate/J-1-R0", {"lines": []})
    with pytest.raises(ValueError):
        ac.rest_request("delete", name="x")


def test_mcp_requests_are_tools_call():
    r = ac.mcp_request("update", 7, name="J-1-R0", data={"lines": []})
    assert r == {"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                 "params": {"name": "update_document",
                            "arguments": {"doctype": "Estimate", "name": "J-1-R0", "data": {"lines": []}}}}
    assert ac.mcp_request("build_ups")["params"]["name"] == "list_documents"
    assert ac.mcp_request("get", name="x")["params"]["name"] == "get_document"
    assert ac.mcp_request("create", data={})["params"]["name"] == "create_document"
    with pytest.raises(ValueError):
        ac.mcp_request("delete", name="x")


def test_mcp_result_unwraps_and_raises():
    docs = {"result": {"structuredContent": {"documents": [{"name": "A"}], "has_next_page": False}}}
    assert ac.mcp_result(docs) == [{"name": "A"}]
    assert ac.mcp_result({"result": {"structuredContent": {"name": "J"}}}) == {"name": "J"}
    with pytest.raises(ac.ClientError, match="only the Estimator"):
        ac.mcp_result({"result": {"isError": True, "content": [{"type": "text", "text": "only the Estimator role"}]}})
    with pytest.raises(ac.ClientError, match="Invalid"):
        ac.mcp_result({"error": {"code": -32600, "message": "Invalid Request"}})


def test_rest_error_reads_server_messages():
    body = json.dumps({"exception": "frappe.exceptions.ValidationError: x",
                       "_server_messages": json.dumps([json.dumps({"message": "frozen"})])})
    assert ac.rest_error(body) == "frozen"
    assert ac.rest_error(json.dumps({"exc_type": "PermissionError"})) == "PermissionError"
    assert ac.rest_error("<html>bad gateway</html>") == "<html>bad gateway</html>"


def test_site_hides_secret_and_needs_env(monkeypatch):
    s = ac.Site("https://site.example/", "KEY123", "SECRET456", "mcp")
    assert "SECRET456" not in repr(s) and "KEY123" not in repr(s) and s.url == "https://site.example"
    with pytest.raises(ac.ClientError):
        ac.Site("https://x", "k", "s", "ftp")
    for k in ac.ENV:
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(ac.ClientError, match="BE_APP_API_SECRET"):
        ac.Site.from_env()


def test_put_lines_refuses_non_draft_without_saving():
    class Fake:
        calls = []

        def call(self, op, **a):
            self.calls.append(op)
            return {"status": "Approved", "lines": EXISTING}
    f = Fake()
    with pytest.raises(ac.ClientError, match="Draft lines only"):
        ac.put_lines(f, "J-1-R0", [{"row": "row1", "qty": 1}])
    assert f.calls == ["get"]


def test_put_lines_sends_merged_lines_only():
    sent = {}

    class Fake:
        def call(self, op, **a):
            if op == "get":
                return {"status": "Draft", "lines": EXISTING}
            sent.update(a)
            return {"name": a["name"], "status": "Draft", "lines": a["data"]["lines"]}
    ac.put_lines(Fake(), "J-1-R0", [{"row": "row1", "qty": 60}])
    assert list(sent["data"]) == ["lines"]
    assert not any(k in r for r in sent["data"]["lines"] for k in ("rate", "cost_rate", "amount"))


def test_cli_without_env_refuses(monkeypatch, capsys):
    for k in ac.ENV:
        monkeypatch.delenv(k, raising=False)
    assert ac.main(["build-ups"]) == 1
    assert "refused" in capsys.readouterr().err


def test_cli_bad_changes_file_refused_before_login(tmp_path, monkeypatch, capsys):
    for k in ac.ENV:
        monkeypatch.delenv(k, raising=False)
    f = tmp_path / "c.json"
    f.write_text(json.dumps([{"qty": 1}]))
    assert ac.main(["lines", "J-1-R0", str(f)]) == 1
    assert 'must be {"lines"' in capsys.readouterr().err
