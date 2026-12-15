"""Cost meter for test A (W1.21, ADR 0007): a small proxy between Bidwright and the Claude API.

Bidwright's agent (Claude Agent SDK) honours ANTHROPIC_BASE_URL. Pointed here, each call is passed on to
api.anthropic.com unchanged, streamed back, and its token use is logged (one JSON line per call: time, model,
tokens, cost in dollars; never headers, prompts or answers). Past the cap it refuses new calls.

Plain code, standard library only, so the boot script can copy this file into a python:3.12-alpine container.

    python3 meter.py                  # listen on :8099; LOG, CAP_USD from the environment
    GET  /meter/stats                 totals so far (calls, tokens, dollars, cap)
    *    /v1/...                      passed on to the Claude API
"""
import http.client
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = os.environ.get("UPSTREAM", "api.anthropic.com")
UPSTREAM_TLS = os.environ.get("UPSTREAM_TLS", "1") == "1"   # off only in tests
PORT = int(os.environ.get("PORT", "8099"))
LOG = os.environ.get("LOG", "/data/meter.jsonl")
CAP_USD = float(os.environ.get("CAP_USD", "100"))   # about £80 (ADR 0007)

# Dollars per million tokens: input, output, cache write (5 min), cache read. Seen 15 Dec 2026 (claude-api
# reference, cached 3 Nov 2026). A 1-hour cache write costs 2x input. Unknown models are priced as Sonnet 4.6,
# dearer than Sonnet 5.5, so the meter errs high.
PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    "claude-sonnet-5": (2.00, 10.00, 2.50, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
    "claude-haiku-4-5": (1.00, 5.00, 1.25, 0.10),
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
}
DEFAULT_PRICE = (3.00, 15.00, 3.75, 0.30)
DROP = {"host", "connection", "keep-alive", "transfer-encoding", "content-length", "accept-encoding"}

_lock = threading.Lock()
_totals = {"calls": 0, "input": 0, "output": 0, "cache_write": 0, "cache_read": 0, "usd": 0.0, "refused": 0}


def price(model: str) -> tuple:
    """Prices for a model id; dated or suffixed ids take the longest known prefix."""
    best = ""
    for k in PRICES:
        if (model or "").startswith(k) and len(k) > len(best):
            best = k
    return PRICES.get(best, DEFAULT_PRICE)


def cost(model: str, usage: dict) -> float:
    """Dollars for one call's usage block (input, output, cache write split 5 min / 1 h, cache read)."""
    p_in, p_out, p_w5, p_r = price(model)
    split = usage.get("cache_creation") or {}
    w1h = int(split.get("ephemeral_1h_input_tokens") or 0)
    w5 = int(usage.get("cache_creation_input_tokens") or 0) - w1h
    return (int(usage.get("input_tokens") or 0) * p_in + int(usage.get("output_tokens") or 0) * p_out
            + w5 * p_w5 + w1h * 2 * p_in + int(usage.get("cache_read_input_tokens") or 0) * p_r) / 1e6


class Usage:
    """Collects model and usage from a JSON reply or a stream of server-sent events (message_start, then
    message_delta with the running output count)."""

    def __init__(self):
        self.model, self.usage, self._buf = "", {}, b""

    def _take(self, obj: dict) -> None:
        msg = obj.get("message") if obj.get("type") == "message_start" else obj
        if not isinstance(msg, dict):
            return
        self.model = msg.get("model") or self.model
        for k, v in (msg.get("usage") or {}).items():
            if v is not None:
                self.usage[k] = v

    def feed_sse(self, chunk: bytes) -> None:
        self._buf += chunk
        while b"\n" in self._buf:
            line, self._buf = self._buf.split(b"\n", 1)
            if line.startswith(b"data:"):
                try:
                    self._take(json.loads(line[5:].strip() or b"{}"))
                except ValueError:
                    pass

    def feed_json(self, body: bytes) -> None:
        try:
            obj = json.loads(body or b"{}")
        except ValueError:
            return
        if isinstance(obj, dict):
            self._take(obj)


def record(path: str, model: str, usage: dict, status: int, secs: float) -> dict:
    """Add one call to the totals and the log. Usage fields only."""
    usd = cost(model, usage) if usage else 0.0
    row = {"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "path": path, "status": status,
           "model": model, "input": int(usage.get("input_tokens") or 0),
           "output": int(usage.get("output_tokens") or 0),
           "cache_write": int(usage.get("cache_creation_input_tokens") or 0),
           "cache_read": int(usage.get("cache_read_input_tokens") or 0), "usd": round(usd, 6),
           "secs": round(secs, 1)}
    with _lock:
        _totals["calls"] += 1
        for k in ("input", "output", "cache_write", "cache_read"):
            _totals[k] += row[k]
        _totals["usd"] += usd
        try:
            with open(LOG, "a") as f:
                f.write(json.dumps(row) + "\n")
        except OSError:
            pass
    return row


def load_totals(path: str) -> None:
    """Totals survive a restart: re-add the log."""
    try:
        with open(path) as f:
            for line in f:
                row = json.loads(line)
                _totals["calls"] += 1
                for k in ("input", "output", "cache_write", "cache_read"):
                    _totals[k] += row.get(k, 0)
                _totals["usd"] += row.get("usd", 0.0)
    except (OSError, ValueError):
        pass


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # no request lines in the container log
        pass

    def _send(self, status: int, obj: dict) -> None:
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/meter/stats"):
            with _lock:
                out = dict(_totals, usd=round(_totals["usd"], 4), cap_usd=CAP_USD)
            return self._send(200, out)
        return self._proxy()

    def do_POST(self):
        return self._proxy()

    def _proxy(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(n) if n else b""
        with _lock:
            over = _totals["usd"] >= CAP_USD
            if over:
                _totals["refused"] += 1
        if over:
            return self._send(400, {"type": "error", "error": {
                "type": "invalid_request_error", "message": f"test A meter: cap of ${CAP_USD:.0f} reached"}})
        t0 = time.time()
        up = (http.client.HTTPSConnection if UPSTREAM_TLS else http.client.HTTPConnection)(UPSTREAM, timeout=900)
        headers = {k: v for k, v in self.headers.items() if k.lower() not in DROP}
        up.request(self.command, self.path, body=body or None, headers=headers)
        r = up.getresponse()
        self.send_response(r.status)
        stream = "text/event-stream" in (r.getheader("Content-Type") or "")
        for k, v in r.getheaders():
            if k.lower() not in DROP:
                self.send_header(k, v)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        u, whole = Usage(), b""
        while True:
            chunk = r.read1(65536) if stream else r.read(65536)
            if not chunk:
                break
            if stream:
                u.feed_sse(chunk)
            else:
                whole += chunk
            self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
            self.wfile.flush()
        self.wfile.write(b"0\r\n\r\n")
        up.close()
        if not stream:
            u.feed_json(whole)
        if self.path.startswith("/v1/messages") and "count_tokens" not in self.path:
            record(self.path.split("?")[0], u.model, u.usage, r.status, time.time() - t0)


def main() -> None:
    load_totals(LOG)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
