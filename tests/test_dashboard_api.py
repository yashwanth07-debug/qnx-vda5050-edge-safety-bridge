"""Real HTTP transport and local-only dashboard security/export regression tests."""
import hashlib
import io
import json
import re
import threading
import unittest
import urllib.error
import urllib.request
import zipfile

from dashboard.server import ACTIONS, export_files, render_offline, start

class FakeLab:
    """Only a stub for focused HTTP boundary tests; full native integration tested separately."""
    def __init__(self):
        self.calls = []
        self.running = True
        self.accept_controls = True
        self.simulation_only = True
        self.payload = {
            "events": [{"event_id":"demo:1","index":1,"timestamp":"2026-01-01T00:00:00Z",
                        "reason_code":"UNSAFE_SPEED","reason":"=HYPERLINK(\"malicious\")",
                        "event":"decision","source":"bridge","state":"REJECT"}],
            "bridge":{"state":"REJECT","safety_state":"READY","decision":"REJECT"},
            "robot":{"position":0.1,"target_position":1.0},"total_events":1,
            "scenario_results":[{"scenario":"B","passed":True,"evidence_event_indices":[1]}]
        }

    def snapshot(self):
        return {**self.payload, "running":self.running, "accept_controls":self.accept_controls,
                "simulation_only":self.simulation_only}

    def call(self, *args):
        self.calls.append(args)
        return len(self.calls)

class DashboardBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.lab=FakeLab()
        self.server=start(self.lab,0)
        self.url=f"http://127.0.0.1:{self.server.server_address[1]}"
        self.client=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        page=self.client.open(self.url,timeout=3).read().decode()
        self.csrf=re.search(r'id="bridgeCsrf" content="([^"]+)"',page).group(1)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def req(self, path, body=None, headers=None):
        request=urllib.request.Request(self.url+path,data=body,headers=headers or {})
        try:
            with self.client.open(request,timeout=3) as response:
                return response.status,response.headers,response.read()
        except urllib.error.HTTPError as response:
            return response.code,response.headers,response.read()
    
    def submit(self,payload=None,extra=None,raw=None):
        headers={"Origin":self.url,"X-Bridge-CSRF":self.csrf,"Content-Type":"application/json"}
        headers.update(extra or {})
        return self.req("/api/action",json.dumps(payload).encode() if raw is None else raw,headers)

    def test_loopback_and_state(self):
        """Server binds only IPv4 loopback and returns actual snapshot shape."""
        self.assertEqual(self.server.server_address[0],"127.0.0.1")
        status,headers,body=self.req("/api/state")
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body)["bridge"]["safety_state"],"READY")
        self.assertEqual(headers.get("Cache-Control"),"no-store")
        self.assertEqual(headers.get("X-Frame-Options"),"DENY")

    def test_exports_full_bounded_journal_not_live_tail(self):
        """The full export retains events beyond the API's recent 1,000-event window."""
        source = [{"index": i, "event_id": f"EV-{i:06d}", "event": "telemetry"}
                  for i in range(1, 1202)]
        self.lab.cv = threading.Condition()
        self.lab.payload.update(events=source[-1000:], total_events=len(source))
        self.lab.all_events = lambda: list(source)
        self.assertEqual(len(json.loads(self.req("/api/state")[2])["events"]), 1000)
        status, _, body = self.req("/exports/evidence.zip")
        self.assertEqual(status, 200)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            exported = json.loads(archive.read("snapshot.json"))
            self.assertEqual(exported["events"], source)
            self.assertEqual(exported["total_events"], len(source))
            import csv
            rows = list(csv.DictReader(io.StringIO(archive.read("events.csv").decode())))
            self.assertEqual(len(rows), len(source))
            self.assertEqual(rows[0]["event_id"], source[0]["event_id"])
            self.assertEqual(rows[-1]["event_id"], source[-1]["event_id"])

    def test_invalid_host_is_denied(self):
        """Reject DNS-rebinding/non-loopback Host before exposing state."""
        self.assertEqual(self.req("/api/state",headers={"Host":"example.invalid"})[0],403)

    def test_missing_csrf_or_other_origin(self):
        """Cross-site requests cannot invoke simulator controls."""
        self.assertEqual(self.submit({"action":"valid_order"},{"Origin":"https://example.invalid"})[0],403)
        self.assertEqual(self.submit({"action":"valid_order"},{"X-Bridge-CSRF":""})[0],403)
        self.assertEqual(self.lab.calls,[])

    def test_fetch_site_cross_origin(self):
        self.assertEqual(self.submit({"action":"valid_order"},{"Sec-Fetch-Site":"cross-site"})[0],403)
        self.assertEqual(self.lab.calls,[])

    def test_unknown_and_injected_actions_rejected(self):
        """Allowlist blocks arbitrary commands and additional arguments."""
        for payload in ({"action":"kill_robot;sh"}, {"action":"recover","args":["bad"]},
                        {"action":123}, {"action":"raw"}):
            self.assertEqual(self.submit(payload)[0],400,payload)
        self.assertEqual(self.lab.calls,[])

    def test_invalid_json_and_duplicate_fields(self):
        for payload in (b"{",b'{"action":"recover","action":"reset_simulation"}',b'[1,2]'):
            self.assertEqual(self.submit(raw=payload)[0],400)
        self.assertEqual(self.lab.calls,[])

    def test_size_limit(self):
        self.assertEqual(self.submit({"action":"a"*1000})[0],413)
        self.assertEqual(self.lab.calls,[])

    def test_form_content_type_rejected(self):
        self.assertEqual(self.submit({"action":"valid_order"},{"Content-Type":"application/x-www-form-urlencoded"})[0],415)
        self.assertEqual(self.lab.calls,[])

    def test_accept_allowlisted_action(self):
        """The API forwards exactly the expected simulation call, not shell input."""
        status,_,body=self.submit({"action":"valid_order"})
        self.assertEqual(status,202)
        self.assertEqual(json.loads(body)["status"],"submitted")
        self.assertEqual(self.lab.calls,[("order","valid")])

    def test_controls_disabled_during_run_or_after_shutdown(self):
        self.lab.accept_controls=False
        self.assertEqual(self.submit({"action":"reset_simulation"})[0],409)
        self.lab.accept_controls=True
        self.lab.running=False
        self.assertEqual(self.submit({"action":"valid_order"})[0],409)
        self.assertEqual(self.lab.calls,[])

    def test_simulation_only(self):
        self.lab.simulation_only=False
        self.assertEqual(self.submit({"action":"valid_order"})[0],403)

    def test_rate_limit(self):
        """Bound the dashboard submission path independently of native rate limit."""
        for _ in range(5):
            self.assertEqual(self.submit({"action":"recover"})[0],202)
        self.assertEqual(self.submit({"action":"recover"})[0],429)
        self.assertEqual(len(self.lab.calls),5)

    def test_export_bundle_integrity(self):
        """ZIP contains JSON/CSV/HTML and hashes of exact bytes from one snapshot."""
        status,headers,body=self.req("/exports/evidence.zip")
        self.assertEqual(status,200)
        self.assertIn("attachment",headers.get("Content-Disposition"))
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            self.assertEqual(set(archive.namelist()),{"snapshot.json","events.csv","report.html","manifest.sha256"})
            self.assertEqual(archive.testzip(),None)
            for line in archive.read("manifest.sha256").decode().splitlines():
                digest,name=line.split("  ",1)
                self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(),digest,name)
            self.assertEqual(json.loads(archive.read("snapshot.json"))["total_events"],1)
            self.assertIn('RECORDED TEST EVIDENCE',archive.read("report.html").decode())

    def test_paths_not_exposed(self):
        """The HTTP API never serves file paths supplied by the caller."""
        for path in ("/../README.md","/exports/../../README.md","/evidence/events.jsonl","/api/action"):
            self.assertEqual(self.req(path)[0],404,path)

    def test_csv_and_html_injection_safe(self):
        """Event content is data, not spreadsheet formulas or embedded scripts."""
        snapshot=self.lab.snapshot()
        snapshot["events"][0]["reason"]="=1+1"
        snapshot["events"][0]["raw"]="</script><script>evil()</script>"
        files=export_files(snapshot)
        self.assertIn("'=1+1",files["events.csv"].decode())
        html=files["report.html"].decode()
        self.assertNotIn("</script><script>evil()",html)
        self.assertIn("\\u003c/script>",html)

if __name__=="__main__":
    unittest.main()
