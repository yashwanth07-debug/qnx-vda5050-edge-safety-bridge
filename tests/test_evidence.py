"""Evidence validation and end-to-end deterministic exporter tests."""
import csv
import io
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from simulator.evidence import EvidenceError, generate_report, read_events, verify_manifest, verify_report_totals


class EvidenceTests(unittest.TestCase):
    """Synthetic fixtures exercise the exporter, not subprocess execution."""
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.events = []
        self.results = []

    def event(self, source, event, reason=None, state=None, decision=None, **fields):
        index = len(self.events) + 1
        row = {
            "index": index, "elapsed_ms": index * 10, "source": source, "event": event,
            "event_id": f"test-run-{index}", "timestamp": "2026-01-01T00:00:00.000Z",
            "monotonic_sequence": index, "event_type": event, "source_component": source,
            "robot_id": "sim-001", "order_id": None, "previous_state": None,
            "new_state": state, "decision": decision, "reason_code": reason,
            "policy_version": "test-policy", "build_identifier": "test-build",
            "pid": None, "command_age_ms": None, "state": state, "reason": reason,
            **fields,
        }
        self.events.append(row)
        return index

    def scenario(self, name, *indices, passed=True):
        self.results.append({"scenario": name, "passed": passed, "evidence_event_indices": list(indices)})

    def marker(self, name):
        self.event("scenario", "marker", label=name + " — fixture")

    def a(self):
        self.marker("A")
        self.event("bridge", "command_received")
        ir = self.event("bridge", "decision", "ORDER_ACCEPTED", "MOVING", "ACCEPT")
        it = self.event("robot", "telemetry", speed_mm_s=500, distance_m=0.15)
        self.scenario("A", ir, it)

    def all_scenarios(self):
        self.a()
        for name, code in [("B", "UNSAFE_SPEED"), ("C", "RESTRICTED_ZONE"), ("D", "LATE_COMMAND")]:
            self.marker(name)
            self.event("bridge", "command_received")
            i = self.event("bridge", "decision", code, "HOLD", "REJECT")
            self.scenario(name, i)
        self.marker("E")
        i = self.event("bridge", "watchdog", "FLEET_TIMEOUT", "SAFE_STOP", "SAFE_STOP", speed_mm_s=0)
        j = self.event("robot", "telemetry", speed_mm_s=0)
        self.scenario("E", i, j)
        self.marker("F")
        i = self.event("bridge", "decision", "RECOVERY_REQUIRED", "SAFE_STOP", "REJECT")
        j = self.event("bridge", "recovery", "RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED", "READY", "HOLD")
        k = self.event("bridge", "decision", "ORDER_ACCEPTED", "MOVING", "ACCEPT")
        l = self.event("robot", "telemetry", speed_mm_s=100, distance_m=1.5)
        self.scenario("F", i, j, k, l)
        self.marker("G")
        i = self.event("bridge", "process_failed", "ROBOT_PROCESS_EXIT", "SAFE_STOP", "SAFE_STOP", speed_mm_s=0, generation=1)
        j = self.event("supervisor", "restart", process="robot", generation=2)
        k = self.event("robot", "telemetry", speed_mm_s=0, generation=2)
        self.scenario("G", i, j, k)

    def freeze_fixture(self):
        self.marker("H")
        refs = [
            self.event("scenario", "process_freeze", "INJECTED_FREEZE", generation=2, pid=42, process_alive=True),
            self.event("bridge", "watchdog", "ROBOT_HEARTBEAT_TIMEOUT", "SAFE_STOP", "SAFE_STOP", speed_mm_s=0, generation=2),
            self.event("supervisor", "process_unresponsive", "HEARTBEAT_MISSED_OR_FROZEN", process="robot", generation=2, pid=42),
            self.event("supervisor", "restart", "HEARTBEAT_MISSED_OR_FROZEN", process="robot", generation=3, pid=43),
            self.event("robot", "telemetry", speed_mm_s=0, generation=3, pid=43),
            self.event("supervisor", "restart_verified", "RESTART_HEARTBEAT_VERIFIED", process="robot", generation=3, pid=43),
        ]
        self.results.append({"scenario": "H", "passed": True, "supplemental": True, "evidence_event_indices": refs})

    def write(self):
        self.root.joinpath("events.jsonl").write_text(
            "".join(json.dumps(e) + "\n" for e in self.events), encoding="utf-8")
        self.root.joinpath("scenario-results.json").write_text(json.dumps(self.results), encoding="utf-8")

    def test_full_report_generated_from_events_and_deterministic(self):
        self.all_scenarios()
        self.write()
        summary = generate_report(self.root)
        self.assertEqual(summary["scenario_pass_count"], 7)
        self.assertEqual(summary["counts"]["accepted"], 2)
        self.assertEqual(summary["counts"]["rejected"], 4)
        self.assertTrue(verify_manifest(self.root))
        parts = ("summary.json", "report.html", "events.csv", "manifest.sha256")
        before = {name: (self.root / name).read_bytes() for name in parts}
        self.assertEqual(summary, generate_report(self.root))
        self.assertEqual(before, {name: (self.root / name).read_bytes() for name in parts},
                         "same saved evidence must produce byte-identical reports")

    def test_short_subset_only_explicitly_allowed(self):
        self.a()
        self.write()
        with self.assertRaisesRegex(EvidenceError, "Required scenarios missing"):
            generate_report(self.root)
        self.assertEqual(generate_report(self.root, require_all=False)["scenario_pass_count"], 1)

    def test_missing_required_event_field(self):
        self.a()
        self.events[0].pop("build_identifier")
        self.write()
        with self.assertRaisesRegex(EvidenceError, "missing build_identifier"):
            read_events(self.root / "events.jsonl")

    def test_corrupt_json_and_torn_line_rejected(self):
        self.a()
        self.write()
        with (self.root / "events.jsonl").open("ab") as f:
            f.write(b'{"broken":}')
        with self.assertRaisesRegex(EvidenceError, "incomplete"):
            generate_report(self.root, require_all=False)
        with (self.root / "events.jsonl").open("ab") as f:
            f.write(b"\n")
        with self.assertRaisesRegex(EvidenceError, "invalid JSON"):
            generate_report(self.root, require_all=False)

    def test_nonmonotonic_sequence_and_duplicate_ids_rejected(self):
        self.a()
        self.events[1]["event_id"] = self.events[0]["event_id"]
        self.write()
        with self.assertRaisesRegex(EvidenceError, "duplicate or invalid event_id"):
            read_events(self.root / "events.jsonl")
        self.events[1]["event_id"] = "distinct"
        self.events[1]["monotonic_sequence"] = 3
        self.write()
        with self.assertRaisesRegex(EvidenceError, "noncontiguous monotonic_sequence"):
            read_events(self.root / "events.jsonl")

    def test_timestamp_must_be_utc(self):
        self.a()
        self.events[0]["timestamp"] = "2026-01-01T01:00:00+01:00"
        self.write()
        with self.assertRaisesRegex(EvidenceError, "timestamp must be UTC"):
            read_events(self.root / "events.jsonl")

    def test_false_success_cannot_be_claimed(self):
        self.a()
        self.events[-1]["speed_mm_s"] = 0
        self.write()
        with self.assertRaisesRegex(EvidenceError, "reported outcome inconsistent"):
            generate_report(self.root, require_all=False)

    def test_bad_reference_and_cross_scenario_claim(self):
        self.all_scenarios()
        self.results[1]["evidence_event_indices"] = [999]
        self.write()
        with self.assertRaisesRegex(EvidenceError, "invalid evidence reference"):
            generate_report(self.root)
        self.results[1]["evidence_event_indices"] = self.results[2]["evidence_event_indices"]
        self.write()
        with self.assertRaisesRegex(EvidenceError, "outside scenario window"):
            generate_report(self.root)

    def test_recovery_requires_actual_recovery_before_acceptance(self):
        self.all_scenarios()
        ir = self.results[5]["evidence_event_indices"]
        self.events[ir[1] - 1]["reason_code"] = "RECOVERY_REJECTED"
        self.write()
        with self.assertRaisesRegex(EvidenceError, "Scenario F: reported outcome inconsistent"):
            generate_report(self.root)

    def test_process_restart_requires_new_stopped_generation(self):
        self.all_scenarios()
        self.events[-1]["generation"] = 1
        self.write()
        with self.assertRaisesRegex(EvidenceError, "Scenario G: reported outcome inconsistent"):
            generate_report(self.root)

    def test_manifest_detects_tampering(self):
        self.a()
        self.write()
        generate_report(self.root, require_all=False)
        with (self.root / "report.html").open("a", encoding="utf-8") as f:
            f.write("<p>tampered</p>")
        with self.assertRaisesRegex(EvidenceError, "Integrity mismatch: report.html"):
            verify_manifest(self.root)

    def test_report_escapes_user_fields_and_csv_formula_guard(self):
        self.a()
        self.events[1]["order_id"] = "=HYPERLINK('https://invalid.example')"
        self.events[2]["order_id"] = "<script>alert(1)</script>"
        self.write()
        generate_report(self.root, require_all=False)
        rendered = (self.root / "report.html").read_text()
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)
        self.assertNotIn("<script>alert(1)</script>", rendered)
        rows = list(csv.DictReader(io.StringIO((self.root / "events.csv").read_text())))
        self.assertTrue(rows[1]["order_id"].startswith("'="))


    def test_freeze_supplemental_verified_but_not_eighth_required(self):
        self.all_scenarios()
        self.freeze_fixture()
        self.write()
        summary = generate_report(self.root)
        self.assertEqual(summary["scenario_pass_count"], 7)
        self.assertEqual(summary["scenario_count"], 7)
        self.assertEqual(summary["supplemental_count"], 1)
        self.assertEqual(summary["supplemental_pass_count"], 1)
        self.assertEqual(summary["supplemental_scenarios"][0]["scenario"], "H")
        self.assertIn("H (supplemental)", (self.root / "report.html").read_text())
        self.assertEqual(summary, verify_report_totals(self.root))

    def test_freeze_proof_rejects_missing_timeout_or_wrong_generation(self):
        self.all_scenarios()
        self.freeze_fixture()
        indices = self.results[-1]["evidence_event_indices"]
        self.events[indices[1] - 1]["reason_code"] = "FLEET_TIMEOUT"
        self.write()
        with self.assertRaisesRegex(EvidenceError, "Scenario H: reported outcome inconsistent"):
            generate_report(self.root)
        self.events[indices[1] - 1]["reason_code"] = "ROBOT_HEARTBEAT_TIMEOUT"
        self.events[indices[-1] - 1]["generation"] = 2
        self.write()
        with self.assertRaisesRegex(EvidenceError, "Scenario H: reported outcome inconsistent"):
            generate_report(self.root)

    def test_all_format_totals_and_hashes_cross_checked(self):
        self.all_scenarios()
        self.freeze_fixture()
        self.write()
        expected = generate_report(self.root)
        manifest_before = (self.root / "manifest.sha256").read_text()
        self.assertEqual(verify_report_totals(self.root), expected)
        self.assertEqual(len(list(csv.DictReader(io.StringIO((self.root/"events.csv").read_text())))), expected["total_events"])
        # Input change must invalidate old hashes and regenerate all-format totals.
        self.event("bridge", "decision", "MALFORMED_ORDER", "HOLD", "REJECT")
        self.write()
        with self.assertRaisesRegex(EvidenceError, "Integrity mismatch"):
            verify_manifest(self.root)
        after = generate_report(self.root)
        self.assertEqual(after["counts"]["rejected"], expected["counts"]["rejected"] + 1)
        self.assertEqual(after["total_events"], expected["total_events"] + 1)
        self.assertNotEqual(manifest_before, (self.root / "manifest.sha256").read_text())
        self.assertEqual(verify_report_totals(self.root), after)

    def test_rehashed_falsified_summary_detected_semantically(self):
        self.all_scenarios()
        self.write()
        summary = generate_report(self.root)
        summary["counts"]["accepted"] += 100
        (self.root / "summary.json").write_text(json.dumps(summary))
        # An unsigned manifest may be rewritten by someone with filesystem access.
        path = self.root / "manifest.sha256"
        lines = path.read_text().splitlines()
        digest = hashlib.sha256((self.root / "summary.json").read_bytes()).hexdigest()
        path.write_text("\n".join(digest + "  summary.json" if line.endswith("  summary.json") else line for line in lines) + "\n")
        self.assertTrue(verify_manifest(self.root))
        with self.assertRaisesRegex(EvidenceError, "Summary totals"):
            verify_report_totals(self.root)
