"""Deterministic Linux simulation evidence export.

No remote I/O. Reports derive from JSONL events and scenario evidence indices;
manifest hashes detect accidental changes, not malicious authorship.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import hashlib
import html
import io
import json
import math
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_LOG_BYTES = 64 * 1024 * 1024
MAX_RESULTS_BYTES = 512 * 1024
MAX_LINE_BYTES = 128 * 1024
MAX_EVENTS = 100_000
EVENT_FIELDS = (
    "event_id", "timestamp", "monotonic_sequence", "event_type",
    "robot_id", "order_id", "previous_state", "new_state", "decision",
    "reason_code", "policy_version", "pid", "build_identifier",
    "source_component", "command_age_ms",
)
REQUIRED = set(EVENT_FIELDS) | {"index", "source", "event", "elapsed_ms"}
STATE_NAMES = {
    "INIT", "READY", "MOVING", "HOLD", "SAFE_STOP", "FAULT",
    "RECOVERING", "OFFLINE", "PASS", "REJECT",
}
SCENARIOS = {
    "A": ("Valid order", "ORDER_ACCEPTED"),
    "B": ("Unsafe speed", "UNSAFE_SPEED"),
    "C": ("Restricted zone", "RESTRICTED_ZONE"),
    "D": ("Late command", "LATE_COMMAND"),
    "E": ("Fleet timeout", "FLEET_TIMEOUT"),
    "F": ("Validated recovery", "RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED"),
    "G": ("Robot process failure and restart", "ROBOT_PROCESS_EXIT"),
}
SUPPLEMENTAL = {"H": ("Frozen robot process and verified restart", "ROBOT_HEARTBEAT_TIMEOUT")}
ALL_SCENARIOS = {**SCENARIOS, **SUPPLEMENTAL}
ARTIFACTS = ("events.jsonl", "scenario-results.json", "summary.json", "events.csv", "report.html")


class EvidenceError(ValueError):
    """A malformed, incomplete or inconsistent evidence input."""


def _pairs(items):
    result = {}
    for k, v in items:
        if k in result:
            raise EvidenceError(f"Duplicate JSON key: {k}")
        result[k] = v
    return result


def _json(raw: str):
    def bad_constant(s):
        raise EvidenceError(f"Non-finite JSON constant: {s}")
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=bad_constant)


def _int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _num(value):
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:
        return False


def _string(value):
    return isinstance(value, str) and bool(value.strip())


def _ts(value):
    if not _string(value):
        return False
    try:
        stamp = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return stamp.utcoffset() == dt.timedelta(0)
    except ValueError:
        return False


def _bounded_bytes(path: Path, cap: int):
    try:
        if path.stat().st_size > cap:
            raise EvidenceError(f"{path.name}: exceeds {cap} byte limit")
        with path.open("rb") as src:
            raw = src.read(cap + 1)
        if len(raw) > cap:
            raise EvidenceError(f"{path.name}: exceeds {cap} byte limit")
        return raw
    except OSError as exc:
        raise EvidenceError(f"Cannot read {path.name}: {exc.strerror}") from exc


def read_events(path: Path | str):
    """Require schema, contiguous sequence, unique IDs and monotonic clock."""
    path = Path(path)
    raw = _bounded_bytes(path, MAX_LOG_BYTES)
    if not raw or not raw.endswith(b"\n"):
        raise EvidenceError("events.jsonl is empty or incomplete")
    events = []
    ids = set()
    previous_elapsed = -1
    for i, line in enumerate(raw.splitlines(), 1):
        if i > MAX_EVENTS:
            raise EvidenceError(f"events.jsonl exceeds {MAX_EVENTS} events")
        if len(line) > MAX_LINE_BYTES:
            raise EvidenceError(f"event {i}: line too large")
        try:
            event = _json(line.decode("utf-8"))
        except (ValueError, UnicodeError, RecursionError) as exc:
            raise EvidenceError(f"event {i}: invalid JSON ({exc})") from exc
        if not isinstance(event, dict):
            raise EvidenceError(f"event {i}: must be an object")
        missing = REQUIRED - event.keys()
        if missing:
            raise EvidenceError(f"event {i}: missing {', '.join(sorted(missing))}")
        for field in ("index", "monotonic_sequence"):
            if not _int(event[field]) or event[field] != i:
                raise EvidenceError(f"event {i}: noncontiguous {field}")
        eid = event["event_id"]
        if not _string(eid) or eid in ids:
            raise EvidenceError(f"event {i}: duplicate or invalid event_id")
        ids.add(eid)
        if not _ts(event["timestamp"]):
            raise EvidenceError(f"event {i}: timestamp must be UTC ISO-8601")
        elapsed = event["elapsed_ms"]
        if not _num(elapsed) or elapsed < previous_elapsed:
            raise EvidenceError(f"event {i}: non-monotonic elapsed_ms")
        previous_elapsed = elapsed
        for field in ("event_type", "source", "event", "robot_id", "policy_version", "build_identifier", "source_component"):
            if not _string(event[field]):
                raise EvidenceError(f"event {i}: invalid {field}")
        for field in ("previous_state", "new_state"):
            if event[field] is not None and (not isinstance(event[field], str) or event[field] not in STATE_NAMES):
                raise EvidenceError(f"event {i}: invalid {field}")
        for field in ("order_id", "decision", "reason_code"):
            if event[field] is not None and not _string(event[field]):
                raise EvidenceError(f"event {i}: invalid {field}")
        if event["pid"] is not None and (not _int(event["pid"]) or event["pid"] <= 0):
            raise EvidenceError(f"event {i}: invalid pid")
        if event["command_age_ms"] is not None and not _num(event["command_age_ms"]):
            raise EvidenceError(f"event {i}: invalid command_age_ms")
        events.append(event)
    return events


def _reason(e):
    return e.get("reason_code") or e.get("reason")


def _state(e):
    return e.get("new_state") or e.get("safety_state") or e.get("state")


def _decision(e):
    d = e.get("decision")
    if d == "PASS":
        return "ACCEPT"
    if d in ("ACCEPT", "REJECT", "HOLD", "SAFE_STOP"):
        return d
    # Legacy source values are retained by the v2 supervisor.
    if e.get("event") == "decision":
        if e.get("reason") == "ORDER_ACCEPTED" or e.get("state") == "PASS":
            return "ACCEPT"
        if e.get("state") in ("REJECT", "SAFE_STOP"):
            return "REJECT"
    return None


def _is_telemetry(e, moving):
    speed = e.get("speed_mm_s")
    return (
        e.get("source") == "robot" and e.get("event") == "telemetry"
        and _num(speed) and ((speed > 0) if moving else speed == 0)
    )


def _reason_event(events, code, *, rejected=False):
    return next(
        (e for e in events if e.get("source") == "bridge" and _reason(e) == code
         and (not rejected or _decision(e) == "REJECT")),
        None,
    )


def _accepted(events):
    return next(
        (e for e in events if e.get("source") == "bridge"
         and _reason(e) == "ORDER_ACCEPTED" and _decision(e) == "ACCEPT"),
        None,
    )


def _after(events, event, predicate):
    return bool(event and any(e["index"] > event["index"] and predicate(e) for e in events))


def _check_scenario(identifier, referenced):
    """Check reason events, actual telemetry and recovery sequencing."""
    title, reason = ALL_SCENARIOS[identifier]
    if identifier == "A":
        a = _accepted(referenced)
        ok = _after(referenced, a, lambda e: _is_telemetry(e, True) and (
            _num(e.get("distance_m")) and e["distance_m"] > 0
            or _num(e.get("position")) and e["position"] != 0))
        return ok, "acceptance followed by positive simulated travel"
    if identifier in "BCD":
        e = _reason_event(referenced, reason, rejected=True)
        return bool(e), f"native rejection {reason}"
    if identifier == "E":
        e = _reason_event(referenced, reason)
        ok = bool(e and _state(e) == "SAFE_STOP" and e.get("speed_mm_s") == 0
                  and _after(referenced, e, lambda x: _is_telemetry(x, False)))
        return ok, "native fleet timeout and later zero-speed robot telemetry"
    if identifier == "F":
        deny = _reason_event(referenced, "RECOVERY_REQUIRED", rejected=True)
        rec = _reason_event(referenced, reason)
        new = _accepted(referenced)
        ok = bool(deny and rec and new and deny["index"] < rec["index"] < new["index"]
                  and _state(rec) in ("HOLD", "READY", "RECOVERING")
                  and _after(referenced, new, lambda x: _is_telemetry(x, True)))
        return ok, "latched denial, verified recovery, later accept and movement"
    if identifier == "G":
        fail = _reason_event(referenced, reason)
        restart = next((e for e in referenced if e["source"] == "supervisor"
                        and e["event"] == "restart" and e.get("process") == "robot"), None)
        # Supervisor's restart announcement and the native pipe response can arrive
        # in either order. A later stopped heartbeat must use the new generation.
        ok = bool(fail and restart and _state(fail) in ("FAULT", "SAFE_STOP")
                  and fail.get("speed_mm_s") == 0 and _int(restart.get("generation"))
                  and _int(fail.get("generation"))
                  and restart["generation"] > fail["generation"]
                  and any(_is_telemetry(x, False)
                          and x.get("generation") == restart["generation"]
                          and x["index"] > max(fail["index"], restart["index"])
                          for x in referenced))
        return ok, "actual process exit, higher-generation restart and stopped heartbeat"
    if identifier == "H":
        frozen = next((e for e in referenced if e["source"] == "scenario"
                       and e["event"] == "process_freeze"
                       and _reason(e) == "INJECTED_FREEZE" and e.get("process_alive") is True), None)
        timeout = _reason_event(referenced, reason)
        unresponsive = next((e for e in referenced if e["source"] == "supervisor"
                             and e["event"] == "process_unresponsive"
                             and e.get("process") == "robot" and _reason(e) == "HEARTBEAT_MISSED_OR_FROZEN"), None)
        restart = next((e for e in referenced if e["source"] == "supervisor"
                        and e["event"] == "restart" and e.get("process") == "robot"), None)
        verified = next((e for e in referenced if e["source"] == "supervisor"
                         and e["event"] == "restart_verified"
                         and _reason(e) == "RESTART_HEARTBEAT_VERIFIED"), None)
        ok = bool(
            frozen and timeout and unresponsive and restart and verified
            and _state(timeout) in ("FAULT", "SAFE_STOP") and timeout.get("speed_mm_s") == 0
            and _int(frozen.get("generation"))
            and _int(frozen.get("pid")) and frozen["pid"] > 0
            and unresponsive.get("pid") == frozen["pid"]
            and _int(restart.get("pid")) and restart["pid"] > 0
            and verified.get("pid") == restart["pid"]
            and timeout.get("generation") == frozen.get("generation")
            and unresponsive.get("generation") == frozen.get("generation")
            and _int(restart.get("generation"))
            and restart["generation"] > frozen["generation"]
            and verified.get("generation") == restart["generation"]
            and frozen["index"] < timeout["index"] < restart["index"] < verified["index"]
            and frozen["index"] < unresponsive["index"] < restart["index"]
            and any(_is_telemetry(e, False)
                    and e.get("generation") == restart["generation"] and e.get("pid") == restart["pid"]
                    and restart["index"] < e["index"] < verified["index"]
                    for e in referenced)
        )
        return ok, "injected process freeze, native timeout to stopped state, unresponsive supervision, newer generation stopped and verified"
    raise EvidenceError(f"Unknown scenario {identifier}")


def verify_scenarios(events, results, *, require_all=True):
    if not isinstance(results, list) or not results:
        raise EvidenceError("scenario-results.json must contain a nonempty array")
    by_id = {e["index"]: e for e in events}
    # If the runner provides markers, prevent claiming evidence from another scenario.
    markers = {}
    for e in events:
        if e["source"] == "scenario" and e["event"] == "marker":
            label = e.get("label", "")
            if isinstance(label, str):
                m = re.match(r"^([A-H])(?:\s|:|[-—–])", label)
                if m:
                    if m[1] in markers:
                        raise EvidenceError(f"Duplicate scenario marker {m[1]}")
                    markers[m[1]] = e["index"]
    ordered_markers = sorted(markers.values())
    verified = []
    seen = set()
    for r in results:
        if not isinstance(r, dict):
            raise EvidenceError("Scenario result must be an object")
        ident = r.get("scenario")
        if not isinstance(ident, str) or ident not in ALL_SCENARIOS or ident in seen:
            raise EvidenceError(f"Unknown or duplicate scenario: {ident!r}")
        seen.add(ident)
        is_supplemental = ident in SUPPLEMENTAL
        if is_supplemental and r.get("supplemental") is not True:
            raise EvidenceError(f"Scenario {ident}: supplemental flag required")
        if not is_supplemental and r.get("supplemental") is True:
            raise EvidenceError(f"Scenario {ident}: required scenario cannot be supplemental")
        claim = r.get("passed")
        if type(claim) is not bool:
            raise EvidenceError(f"Scenario {ident}: passed must be boolean")
        refs = r.get("evidence_event_indices")
        if not isinstance(refs, list) or any(not _int(i) or i not in by_id for i in refs):
            raise EvidenceError(f"Scenario {ident}: invalid evidence reference")
        if len(set(refs)) != len(refs) or not refs:
            raise EvidenceError(f"Scenario {ident}: empty or duplicate evidence reference")
        if ident in markers:
            begin = markers[ident]
            stop = next((i for i in ordered_markers if i > begin), len(events) + 1)
            if not all(begin < i < stop for i in refs):
                raise EvidenceError(f"Scenario {ident}: evidence outside scenario window")
        referenced = sorted((by_id[i] for i in refs), key=lambda e: e["index"])
        verified_pass, explanation = _check_scenario(ident, referenced)
        if bool(verified_pass) != claim:
            raise EvidenceError(f"Scenario {ident}: reported outcome inconsistent with referenced evidence ({explanation})")
        verified.append({
            "scenario": ident,
            "title": ALL_SCENARIOS[ident][0],
            "supplemental": is_supplemental,
            "passed": bool(verified_pass),
            "evidence_event_indices": refs,
            "evidence_reason_codes": [_reason(e) for e in referenced if _reason(e)],
            "verification": explanation,
        })
    if require_all and seen & set(SCENARIOS) != set(SCENARIOS):
        raise EvidenceError(f"Required scenarios missing: {', '.join(sorted(set(SCENARIOS)-seen))}")
    return sorted(verified, key=lambda r: r["scenario"])


def _summary(events, scenarios):
    bridge = [e for e in events if e["source"] == "bridge"]
    by_type = collections.Counter(e["event_type"] for e in events)
    reasons = collections.Counter(_reason(e) for e in bridge if _reason(e))
    counts = {
        "total_commands": sum(e["event"] == "command_received" for e in bridge),
        "accepted": sum(_decision(e) == "ACCEPT" for e in events),
        "rejected": sum(_decision(e) == "REJECT" for e in events),
        "held": sum(_decision(e) == "HOLD" for e in events),
        "safe_stops": sum(_decision(e) == "SAFE_STOP" for e in events),
        "restarts": sum(e["source"] == "supervisor" and e["event"] == "restart" for e in events),
        "recoveries": sum(e["event"] == "recovery" and _reason(e) == "RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED" for e in bridge),
        "failed_recoveries": sum(e["event"] in ("recovery_denied", "restart_limit_exceeded") for e in events),
    }
    required = [r for r in scenarios if not r["supplemental"]]
    supplemental = [r for r in scenarios if r["supplemental"]]
    return {
        "report_version": "2.0",
        "scope": "Linux development-machine simulation evidence; no physical hardware",
        "qnx_verification": "PENDING — QNX SDP unavailable; no QNX compilation or execution claimed",
        "safety_certification": "None; simulation-only prototype",
        "first_timestamp": events[0]["timestamp"],
        "last_timestamp": events[-1]["timestamp"],
        "elapsed_ms": events[-1]["elapsed_ms"] - events[0]["elapsed_ms"],
        "total_events": len(events),
        "scenario_count": len(required),
        "scenario_pass_count": sum(r["passed"] for r in required),
        "scenario_fail_count": sum(not r["passed"] for r in required),
        "scenarios": required,
        "supplemental_count": len(supplemental),
        "supplemental_pass_count": sum(r["passed"] for r in supplemental),
        "supplemental_fail_count": sum(not r["passed"] for r in supplemental),
        "supplemental_scenarios": supplemental,
        "counts": counts,
        "events_by_type": dict(sorted(by_type.items())),
        "bridge_reasons": dict(sorted(reasons.items())),
        "build_identifiers": sorted({e["build_identifier"] for e in events}),
        "policy_versions": sorted({e["policy_version"] for e in events}),
        "final_safety_state": _state(bridge[-1]) if bridge else None,
    }


def _csv_safe(value):
    # Guard spreadsheet formula evaluation of arbitrary input fields.
    if isinstance(value, (dict, list)):
        value = json.dumps(value, sort_keys=True, ensure_ascii=True)
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _csv(events):
    out = io.StringIO(newline="")
    keys = ("index", "elapsed_ms", *EVENT_FIELDS, "source", "event", "reason", "state",
            "speed_mm_s", "generation", "human_reason", "policy_rule", "message", "distance_m", "position", "target_position", "current_action")
    writer = csv.DictWriter(out, fieldnames=keys, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for e in events:
        writer.writerow({k: _csv_safe(e.get(k)) for k in keys})
    return out.getvalue()


def _esc(value):
    return html.escape("" if value is None else str(value), quote=True)


def _html(summary, events):
    cards = "".join(f'<article><span>{_esc(k.replace("_", " ").upper())}</span><strong>{v}</strong></article>'
                    for k, v in summary["counts"].items())
    scenarios = "".join(
        f'<tr><td>{r["scenario"]}{" (supplemental)" if r["supplemental"] else ""}</td><td>{_esc(r["title"])}</td>'
        f'<td class="{"ok" if r["passed"] else "bad"}">{"PASS" if r["passed"] else "FAIL"}</td>'
        f'<td>{_esc(r["verification"])}</td><td>{", ".join(map(str, r["evidence_event_indices"]))}</td></tr>'
        for r in summary["scenarios"] + summary["supplemental_scenarios"]
    )
    rows = "".join(
        "<tr>" + "".join(f"<td>{_esc(v)}</td>" for v in (
            e["index"], e["event_id"], e["timestamp"], e["source_component"], e["event_type"], e["robot_id"], e.get("order_id"),
            e.get("previous_state"), e.get("new_state"), e.get("decision"), _reason(e), e.get("human_reason"), e.get("policy_rule"), e.get("command_age_ms"), e.get("speed_mm_s"), e.get("position"), e.get("pid"),
        )) + "</tr>" for e in events
    )
    # No script or external links/resources; all event values escaped.
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>QNX VDA5050 Edge Safety Bridge — Evidence Report</title>
<style>
:root{{--bg:#071522;--panel:#112537;--line:#2b4054;--text:#eef6ff;--muted:#98b1c5;--accent:#38d9c1}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);font:14px/1.55 system-ui,sans-serif;color:var(--text)}}main{{max-width:1440px;margin:auto;padding:32px 20px}}h1{{font-size:clamp(24px,4vw,40px);margin:8px 0}}h2{{font-size:20px;margin:28px 0 12px}}.eyebrow{{font:600 11px monospace;letter-spacing:2px;color:var(--accent)}}.warning{{background:#422f10;color:#ffda97;padding:12px 16px;border-radius:6px;border:1px solid #966e2b}}p{{color:var(--muted)}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px}}article{{background:var(--panel);border:1px solid var(--line);padding:16px;border-radius:8px}}article span{{font:11px monospace;color:var(--muted);display:block}}article strong{{font-size:28px}}.scroll{{overflow:auto;border:1px solid var(--line);border-radius:8px}}table{{border-collapse:collapse;width:100%;background:var(--panel);white-space:nowrap}}th{{text-align:left;color:var(--muted);font:600 11px monospace;text-transform:uppercase;letter-spacing:.5px}}td,th{{padding:10px 12px;border-bottom:1px solid var(--line)}}td{{font-size:12px}}.ok{{color:#38d9c1;font-weight:700}}.bad{{color:#ff7096;font-weight:700}}.meta{{display:flex;flex-wrap:wrap;gap:20px}}.meta span{{font:12px monospace;color:var(--muted)}}footer{{margin-top:30px;color:var(--muted)}}
</style></head><body><main>
<div class="eyebrow">EDGE SAFETY BRIDGE / EXECUTION EVIDENCE</div><h1>QNX VDA5050 Edge Safety Bridge</h1><p>A local deterministic safety boundary for autonomous warehouse robots. It validates fleet commands, blocks unsafe or stale actions, detects process failure, and forces a controlled safe state during communication or robot faults.</p><h2>Linux simulation evidence</h2>
<p class="warning">SIMULATION ONLY · NOT SAFETY-CERTIFIED · QNX verification pending. No physical hardware used. No QNX compilation or execution claimed. Full VDA5050 and MQTT support are future work.</p>
<p>{summary["scenario_pass_count"]}/{summary["scenario_count"]} required scenarios passed by checking referenced event content; {summary["supplemental_pass_count"]}/{summary["supplemental_count"]} supplemental checks passed; {summary["total_events"]} logged events.</p>
<div class="meta"><span>FIRST {_esc(summary["first_timestamp"])}</span><span>LAST {_esc(summary["last_timestamp"])}</span><span>FINAL {_esc(summary["final_safety_state"])}</span><span>BUILD {_esc(", ".join(summary["build_identifiers"]))}</span></div>
<h2>Evidence counters</h2><div class="cards">{cards}</div>
<h2>Scenario verification</h2><div class="scroll"><table><thead><tr><th>ID</th><th>Scenario</th><th>Result</th><th>Evidence check</th><th>Event IDs (sequence)</th></tr></thead><tbody>{scenarios}</tbody></table></div>
<h2>Event journal</h2><div class="scroll"><table><thead><tr><th>Seq</th><th>Event ID</th><th>UTC timestamp</th><th>Component</th><th>Event</th><th>Robot</th><th>Order</th><th>Previous state</th><th>New state</th><th>Decision</th><th>Reason</th><th>Human reason</th><th>Policy rule</th><th>Age ms</th><th>Speed mm/s</th><th>Position</th><th>PID</th></tr></thead><tbody>{rows}</tbody></table></div>
<footer>Generated from events.jsonl and scenario-results.json. manifest.sha256 hashes the evidence and report files. A checksum is not a digital signature or independent safety validation. {_esc(summary["qnx_verification"])}.</footer></main></body></html>
"""


def _write(path, text):
    # Write within the explicitly selected evidence directory.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix=path.name + ".", suffix=".tmp", dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        out.write(text)
    temp.replace(path)


def _hash(data):
    return hashlib.sha256(data).hexdigest()


def generate_report(directory: Path | str, *, require_all=True):
    """Generate summary, report, CSV and SHA-256 manifest from persisted evidence."""
    directory = Path(directory)
    events = read_events(directory / "events.jsonl")
    try:
        results = _json(_bounded_bytes(directory / "scenario-results.json", MAX_RESULTS_BYTES).decode("utf-8"))
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise EvidenceError(f"Invalid scenario-results.json: {exc}") from exc
    scenarios = verify_scenarios(events, results, require_all=require_all)
    summary = _summary(events, scenarios)
    # Stable output, no generation timestamp or host path.
    _write(directory / "summary.json", json.dumps(summary, indent=2, ensure_ascii=True, sort_keys=True) + "\n")
    _write(directory / "events.csv", _csv(events))
    _write(directory / "report.html", _html(summary, events))
    manifest = "".join(f"{_hash((directory / name).read_bytes())}  {name}\n" for name in sorted(ARTIFACTS))
    _write(directory / "manifest.sha256", manifest)
    return summary


def verify_manifest(directory: Path | str):
    directory = Path(directory)
    text = _bounded_bytes(directory / "manifest.sha256", 4096).decode("ascii")
    found = {}
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([a-z.-]+)", line)
        if not match or match[2] not in ARTIFACTS or match[2] in found:
            raise EvidenceError("Malformed or unexpected manifest entry")
        found[match[2]] = match[1]
    if set(found) != set(ARTIFACTS):
        raise EvidenceError("Manifest entries missing")
    for name, digest in found.items():
        path = directory / name
        if _hash(_bounded_bytes(path, MAX_LOG_BYTES * 4)) != digest:
            raise EvidenceError(f"Integrity mismatch: {name}")
    return True


def verify_report_totals(directory: Path | str, *, require_all=True):
    """Cross-check all persisted report formats against saved input evidence."""
    directory = Path(directory)
    verify_manifest(directory)
    events = read_events(directory / "events.jsonl")
    results = _json(_bounded_bytes(directory / "scenario-results.json", MAX_RESULTS_BYTES).decode("utf-8"))
    scenarios = verify_scenarios(events, results, require_all=require_all)
    expected = _summary(events, scenarios)
    actual = _json(_bounded_bytes(directory / "summary.json", MAX_RESULTS_BYTES).decode("utf-8"))
    if actual != expected:
        raise EvidenceError("Summary totals or scenario outcomes do not match persisted events")
    csv_expected = _csv(events).encode("utf-8")
    if _bounded_bytes(directory / "events.csv", MAX_LOG_BYTES * 4) != csv_expected:
        raise EvidenceError("CSV rows do not match persisted events")
    html_expected = _html(expected, events).encode("utf-8")
    if _bounded_bytes(directory / "report.html", MAX_LOG_BYTES * 4) != html_expected:
        raise EvidenceError("HTML report does not match persisted event totals")
    return expected

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", nargs="?", default=str(ROOT / "evidence"))
    p.add_argument("--short", action="store_true", help="permit a verified subset of A–G")
    p.add_argument("--verify", action="store_true", help="verify manifest instead of generating")
    args = p.parse_args()
    try:
        if args.verify:
            verify_report_totals(args.directory, require_all=not args.short)
            print("Evidence manifest and JSON/CSV/HTML content verified.")
            return 0
        result = generate_report(args.directory, require_all=not args.short)
        print(f"Evidence report: {result['scenario_pass_count']}/{result['scenario_count']} required passed; {result['supplemental_pass_count']}/{result['supplemental_count']} supplemental passed; {result['total_events']} events")
        return 1 if result["scenario_fail_count"] or result["supplemental_fail_count"] else 0
    except (EvidenceError, OSError, UnicodeError) as exc:
        print(f"Evidence error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
