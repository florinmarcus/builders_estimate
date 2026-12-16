"""Tests for the test A cost meter (no network)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trial"))
import meter  # noqa: E402


def test_cost_sonnet_5_5_counts_every_token_kind():
    usage = {"input_tokens": 1_000_000, "output_tokens": 100_000, "cache_creation_input_tokens": 200_000,
             "cache_read_input_tokens": 1_000_000}
    # 2.00 + 1.00 + 0.50 + 0.10
    assert abs(meter.cost("claude-sonnet-5-5", usage) - 3.60) < 1e-9


def test_one_hour_cache_writes_cost_twice_input():
    usage = {"cache_creation_input_tokens": 1_000_000,
             "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000, "ephemeral_5m_input_tokens": 0}}
    assert abs(meter.cost("claude-sonnet-5-5", usage) - 4.00) < 1e-9


def test_unknown_model_priced_high():
    assert meter.price("claude-sonnet-4-20250514") == meter.DEFAULT_PRICE
    assert meter.price("claude-haiku-5-5-20261101") == meter.PRICES["claude-haiku-5-5"]


def test_stream_usage_split_across_chunks():
    start = {"type": "message_start", "message": {"model": "claude-sonnet-5-5", "usage": {
        "input_tokens": 10, "cache_read_input_tokens": 500, "output_tokens": 1}}}
    delta = {"type": "message_delta", "usage": {"output_tokens": 42}}
    raw = (f"event: message_start\ndata: {json.dumps(start)}\n\n"
           f"event: message_delta\ndata: {json.dumps(delta)}\n\n").encode()
    u = meter.Usage()
    for i in range(0, len(raw), 7):
        u.feed_sse(raw[i:i + 7])
    assert u.model == "claude-sonnet-5-5"
    assert u.usage["input_tokens"] == 10 and u.usage["output_tokens"] == 42
    assert u.usage["cache_read_input_tokens"] == 500


def test_record_logs_counts_only(tmp_path, monkeypatch):
    log = tmp_path / "m.jsonl"
    monkeypatch.setattr(meter, "LOG", str(log))
    row = meter.record("/v1/messages", "claude-sonnet-5-5", {"input_tokens": 1000, "output_tokens": 100}, 200, 1.0)
    assert row["usd"] == round((1000 * 2 + 100 * 10) / 1e6, 6)
    saved = json.loads(log.read_text())
    assert set(saved) == {"t", "path", "status", "model", "input", "output", "cache_write", "cache_read", "usd",
                          "secs"}


def test_proxy_streams_and_logs_then_refuses_past_cap(tmp_path, monkeypatch):
    import http.client
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    events = (b'data: {"type":"message_start","message":{"model":"claude-sonnet-5-5","usage":'
              b'{"input_tokens":1000000,"output_tokens":1}}}\n\n'
              b'data: {"type":"message_delta","usage":{"output_tokens":100000}}\n\n')

    class Fake(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            assert self.headers.get("x-api-key") == "k"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(events)))
            self.end_headers()
            self.wfile.write(events)

    up = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=up.serve_forever, daemon=True).start()
    monkeypatch.setattr(meter, "UPSTREAM", f"127.0.0.1:{up.server_port}")
    monkeypatch.setattr(meter, "UPSTREAM_TLS", False)
    monkeypatch.setattr(meter, "LOG", str(tmp_path / "m.jsonl"))
    monkeypatch.setattr(meter, "CAP_USD", 2.5)
    monkeypatch.setattr(meter, "_totals", dict.fromkeys(meter._totals, 0) | {"usd": 0.0})
    me = ThreadingHTTPServer(("127.0.0.1", 0), meter.Handler)
    threading.Thread(target=me.serve_forever, daemon=True).start()

    def post():
        c = http.client.HTTPConnection("127.0.0.1", me.server_port, timeout=10)
        c.request("POST", "/v1/messages", body=b"{}", headers={"x-api-key": "k", "Content-Type": "application/json"})
        r = c.getresponse()
        return r.status, r.read()

    status, body = post()
    assert status == 200 and body == events
    assert abs(meter._totals["usd"] - 3.0) < 1e-9          # 1M in at $2 + 100k out at $10
    status, body = post()                                   # $3 >= cap $2.50
    assert status == 400 and b"cap" in body and meter._totals["refused"] == 1


def test_boot_patch_installs_meter_and_points_bidwright_at_it():
    import subprocess

    import erpnext_aws
    import yaml
    script = erpnext_aws.boot_patch("1.2.3.4")
    assert subprocess.run(["bash", "-n"], input=script, text=True).returncode == 0
    override = script.split("docker-compose.override.yml <<'METER'\n")[1].split("METER\n")[0]
    cfg = yaml.safe_load(override)
    assert cfg["services"]["api"]["environment"]["ANTHROPIC_BASE_URL"] == "http://meter:8099"
    assert cfg["services"]["api"]["user"] == "1000:1000"           # not root (P34), no safety check turned off
    assert "IS_SANDBOX" not in script
    assert cfg["services"]["meter"]["ports"] == ["127.0.0.1:8099:8099"]
    assert "handle /meter/stats" in erpnext_aws.caddyfile("1.2.3.4")
    assert "sk-ant" not in script  # no key on the server's user-data
    assert "test A meter" in script  # meter.py copied whole


def test_boot_patch_raises_oce_cap_through_an_override_file():
    import erpnext_aws
    import yaml
    script = erpnext_aws.boot_patch("1.2.3.4")
    over = yaml.safe_load(script.split("testa.yml <<'OCECAP'\n")[1].split("OCECAP\n")[0])
    assert over["services"]["app"]["environment"]["TAKEOFF_AI_MAX_COST_USD"] == "30"
    assert script.index("OCE-CAP-SET") < script.index("OCE-DB-PASSWORD-SYNCED")


def test_rescue_script_grows_disk_and_never_touches_app_data():
    import subprocess

    import erpnext_aws
    s = erpnext_aws.rescue_script()
    assert subprocess.run(["bash", "-n"], input=s, text=True).returncode == 0
    assert "growpart /dev/nvme1n1 1" in s and "resize2fs /dev/nvme1n1p1" in s
    assert "dockerd" not in s and "volumes" not in s      # no daemon (it would start the apps), no data volumes
    assert s.rstrip().endswith("RESCUE-UNMOUNT-FAILED")


def test_boot_patch_guards_the_disk_and_never_recreates_erpnext():
    import subprocess

    import erpnext_aws
    s = erpnext_aws.boot_patch("1.2.3.4")
    assert subprocess.run(["bash", "-n"], input=s, text=True).returncode == 0
    assert s.index("DISK-ALARM") < s.index("caddy validate")          # 85% guard comes first
    assert "/usr/local/bin/erpnext-watchdog\n" not in s and "rm -f /etc/cron.d/erpnext-watchdog" in s
    heal = erpnext_aws.ERPNEXT_HEAL
    assert "migrate" not in heal and "restart backend" not in heal and "--no-recreate" in heal
    assert "on-failure:3" in s and "*/10 * * * * root /usr/local/bin/disk-alarm" in s
