"""Loopback-only, dependency-free dashboard for the *simulated* robot.

The browser submits a named demonstration action, not a shell command or raw
protocol message. Host/Origin validation and an ephemeral CSRF token protect
against ordinary cross-site and DNS-rebinding requests. This is not production
authentication: other trusted applications on the same computer can connect.
"""
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import csv
import hashlib
import hmac
import io
import json
import secrets
import threading
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "dashboard/index.html").read_text(encoding="utf-8")
MAX_ACTION_BYTES = 512
ACTIONS = {
    "valid_order": ("order", "valid"),
    "unsafe_speed": ("order", "speed"),
    "restricted_zone": ("order", "zone"),
    "late_order": ("order", "late"),
    "disconnect_fleet": ("disconnect",),
    "reconnect_fleet": ("reconnect",),
    "recover": ("recover",),
    "crash_robot": ("kill_robot",),
    "freeze_robot": ("freeze_robot",),
    "reset_simulation": ("reset",),
}
EVENT_COLUMNS = (
    "event_id", "timestamp", "monotonic_sequence", "sequence", "index", "event_type", "event",
    "robot_id", "order_id", "previous_state", "new_state", "state",
    "decision", "reason_code", "reason", "human_reason", "policy_rule", "policy_version", "policy", "command_age_ms",
    "pid", "process_id", "build_identifier", "source_component", "source",
    "elapsed_ms", "payload_json",
)

def _json_bytes(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")

def render_offline(snapshot):
    # Escaping '<' prevents any recorded payload from terminating the data tag.
    data = _json_bytes(snapshot).decode("ascii").replace("<", "\\u003c")
    return TEMPLATE.replace(
        '<script id="offline-data" type="application/json">null</script>',
        '<script id="offline-data" type="application/json">' + data + '</script>',
    ).replace('content="__BRIDGE_CSRF__"', 'content=""')

def write_offline(snapshot, directory=None):
    path = Path(directory or ROOT / "evidence") / "Dashboard-Recorded-Test.html"
    path.write_text(render_offline(snapshot), encoding="utf-8")
    return path

def _safe_csv_cell(value):
    if isinstance(value, (list, dict)):
        value = _json_bytes(value).decode("ascii")
    elif value is None:
        value = ""
    elif not isinstance(value, str):
        return value
    # Prevent a textual value being interpreted as an executable spreadsheet cell.
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else value

def export_snapshot(lab):
    # A real Lab exposes its reentrant condition, so the full bounded journal
    # and summary can be captured from one atomic state. Test doubles can use
    # the snapshot-only contract, without requiring a supervisor.
    if hasattr(lab, "cv") and callable(getattr(lab, "all_events", None)):
        with lab.cv:
            snapshot = lab.snapshot()
            snapshot["events"] = lab.all_events()
            return snapshot
    return lab.snapshot()

def export_files(snapshot):
    """The export ZIP hashes the exact files from one coherent retained snapshot."""
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=EVENT_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for event in snapshot.get("events", []):
        row = {k: _safe_csv_cell(event.get(k, "")) for k in EVENT_COLUMNS}
        row["payload_json"] = _safe_csv_cell(_json_bytes(event).decode("ascii"))
        writer.writerow(row)
    files = {
        "snapshot.json": _json_bytes(snapshot) + b"\n",
        "events.csv": buf.getvalue().encode("utf-8"),
        "report.html": render_offline(snapshot).encode("utf-8"),
    }
    files["manifest.sha256"] = "".join(
        f"{hashlib.sha256(contents).hexdigest()}  {name}\n"
        for name, contents in sorted(files.items())
    ).encode("ascii")
    return files

def _archive(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, payload)
    return buf.getvalue()

def _strict_object(raw):
    def pairs(items):
        value = {}
        for key, v in items:
            if key in value:
                raise ValueError("duplicate field")
            value[key] = v
        return value
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)

def start(lab, port=8080):
    csrf = secrets.token_urlsafe(32)
    page = TEMPLATE.replace("__BRIDGE_CSRF__", csrf).encode("utf-8")
    action_times = deque()
    action_lock = threading.Lock()
    cache_lock = threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        server_version = "SafetyBridgeDemo/2"
        sys_version = ""
        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def host_valid(self):
            expected_port = self.server.server_address[1]
            allowed = {f"127.0.0.1:{expected_port}", f"localhost:{expected_port}"}
            if expected_port == 80:
                allowed.update({"127.0.0.1", "localhost"})
            return (len(self.headers.get_all("Host", [])) == 1 and
                    self.headers.get("Host", "").lower() in allowed)

        def reply(self, status, payload, mime, filename=None):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'unsafe-inline'; "
                             "script-src 'unsafe-inline'; connect-src 'self'; "
                             "img-src 'self' data:; frame-ancestors 'none'; "
                             "base-uri 'none'; form-action 'none'")
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(payload)

        def error_json(self, status, code, message):
            self.reply(status, _json_bytes({"ok": False, "code": code, "message": message}),
                       "application/json")

        def do_GET(self):
            if not self.host_valid():
                return self.error_json(403, "HOST_DENIED", "Use the advertised localhost address.")
            if self.path == "/":
                return self.reply(200, page, "text/html; charset=utf-8")
            if self.path == "/api/state":
                return self.reply(200, _json_bytes(lab.snapshot()), "application/json")
            allowed_exports = {
                "/exports/snapshot.json": ("snapshot.json", "application/json"),
                "/exports/events.csv": ("events.csv", "text/csv; charset=utf-8"),
                "/exports/report.html": ("report.html", "text/html; charset=utf-8"),
                "/exports/evidence.zip": ("evidence.zip", "application/zip"),
            }
            if self.path not in allowed_exports:
                return self.error_json(404, "NOT_FOUND", "Unknown dashboard route.")
            filename, mime = allowed_exports[self.path]
            # Serialize evidence generation; full-journal snapshot is copied under the Lab lock.
            with cache_lock:
                files = export_files(export_snapshot(lab))
                payload = _archive(files) if filename == "evidence.zip" else files[filename]
            self.reply(200, payload, mime, filename)

        def do_POST(self):
            if not self.host_valid():
                return self.error_json(403, "HOST_DENIED", "Use the advertised localhost address.")
            if self.path != "/api/action":
                return self.error_json(404, "NOT_FOUND", "Unknown action route.")
            origin = self.headers.get("Origin", "")
            expected = "http://" + self.headers.get("Host", "").lower()
            token = self.headers.get("X-Bridge-CSRF", "")
            if (len(self.headers.get_all("Origin", [])) != 1 or
                len(self.headers.get_all("X-Bridge-CSRF", [])) != 1 or
                origin.lower() != expected or not token.isascii() or
                not hmac.compare_digest(token, csrf)):
                return self.error_json(403, "ORIGIN_DENIED", "Same-origin dashboard token required.")
            if self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
                return self.error_json(403, "ORIGIN_DENIED", "Cross-origin requests are denied.")
            if self.headers.get("Transfer-Encoding"):
                return self.error_json(400, "BAD_ENCODING", "Chunked input is not supported.")
            content_type = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if content_type != "application/json":
                return self.error_json(415, "JSON_REQUIRED", "Send a JSON object.")
            try:
                if len(self.headers.get_all("Content-Length", [])) != 1:
                    raise ValueError
                length = int(self.headers.get("Content-Length", ""))
                if length < 1:
                    raise ValueError
            except ValueError:
                return self.error_json(400, "BAD_LENGTH", "A positive Content-Length is required.")
            if length > MAX_ACTION_BYTES:
                return self.error_json(413, "ACTION_TOO_LARGE", "Action request exceeds 512 bytes.")
            try:
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise ValueError("incomplete request")
                payload = _strict_object(raw)
                if (not isinstance(payload, dict) or set(payload) != {"action"} or
                    not isinstance(payload["action"], str)):
                    raise ValueError
            except (TypeError, ValueError, UnicodeDecodeError):
                return self.error_json(400, "MALFORMED_ACTION", "Expected exactly one action name.")
            action = ACTIONS.get(payload["action"])
            if action is None:
                return self.error_json(400, "UNKNOWN_ACTION", "Choose a listed simulator control.")
            # Disallow manual interference with the automated scenario runner.
            snapshot = lab.snapshot()
            if not snapshot.get("simulation_only", False):
                return self.error_json(403, "SIMULATION_REQUIRED", "Only simulated hardware is supported.")
            if not snapshot.get("running") or snapshot.get("accept_controls", True) is False:
                return self.error_json(409, "CONTROLS_UNAVAILABLE", "Simulation is stopped or an automated run is active.")
            with action_lock:
                now = time.monotonic()
                while action_times and now - action_times[0] >= 1.0:
                    action_times.popleft()
                if len(action_times) >= 5:
                    return self.error_json(429, "RATE_LIMIT", "Wait before issuing more simulator actions.")
                action_times.append(now)
                try:
                    result = lab.call(*action)
                except (RuntimeError, ValueError, KeyError, TimeoutError):
                    return self.error_json(409, "ACTION_UNAVAILABLE", "Simulator action could not be performed. Inspect the event log.")
                except Exception:
                    return self.error_json(503, "ACTION_FAILED", "Simulator action failed. Inspect the event log.")
            # Queued means request reached the simulator; NOT a safety-engine ACCEPT.
            self.reply(202, _json_bytes({"ok": True, "action": payload["action"],
                                         "result": result, "status": "submitted"}),
                       "application/json")

        def log_message(self, *_):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
    return server
