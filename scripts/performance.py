#!/usr/bin/env python3
"""Measure actual Linux development runs; no claims about QNX real-time timing."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from simulator.supervisor import Lab
from simulator.scenario_runner.run import run_demo
from simulator.evidence import generate_report, verify_manifest
from dashboard.server import start

NOW = time.perf_counter_ns
PAGE = os.sysconf("SC_PAGE_SIZE") // 1024


def ms(started):
    return round((NOW() - started) / 1_000_000, 3)


def descendants(pid):
    """Read Linux process metadata to identify only this process tree."""
    children = {}
    # This sandbox lacks /proc/pid/task/tid/children; PPID from stat is the
    # portable Linux fallback. Do not inspect command lines or environments.
    try:
        entries = Path("/proc").iterdir()
        for entry in entries:
            if not entry.name.isdecimal():
                continue
            try:
                raw = (entry / "stat").read_text()
                tail = raw.rsplit(")", 1)[1].split()
                parent = int(tail[1])
                children.setdefault(parent, []).append(int(entry.name))
            except (OSError, IndexError, ValueError):
                continue
    except OSError:
        pass
    seen = set()
    pending = [pid]
    while pending:
        p = pending.pop()
        if p in seen:
            continue
        seen.add(p)
        pending.extend(children.get(p, ()))
    return seen


class MemorySampler:
    """Sample summed RSS for the Python runner and its subprocess tree."""
    def __init__(self):
        self.peak_rss_kib = 0
        self.peak_process_count = 0
        self.sample_count = 0
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, daemon=True)
    def sample(self):
        total = 0
        count = 0
        for pid in descendants(os.getpid()):
            try:
                total += int(Path(f"/proc/{pid}/statm").read_text().split()[1]) * PAGE
                count += 1
            except (OSError, ValueError, IndexError):
                pass
        if count:
            self.sample_count += 1
            self.peak_rss_kib = max(self.peak_rss_kib, total)
            self.peak_process_count = max(self.peak_process_count, count)
    def run(self):
        while not self.stop.is_set():
            self.sample()
            self.stop.wait(.02)
    def __enter__(self):
        self.sample()
        self.thread.start()
        return self
    def __exit__(self, *args):
        self.stop.set()
        self.thread.join()
        self.sample()


def ready(lab):
    lab.wait(lambda e: e.get("source") == "bridge" and e.get("fleet_ok")
             and e.get("robot_ok"), timeout=6)


def metrics(values):
    values = list(values)
    return {
        "samples": len(values),
        "min": round(min(values), 3) if values else None,
        "median": round(statistics.median(values), 3) if values else None,
        "max": round(max(values), 3) if values else None,
    }


def measure_interactive(root, run_count):
    startup = []
    dashboards = []
    latency = []
    http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for i in range(run_count):
        begin = NOW()
        with Lab(root / f"interactive-{i}.jsonl") as lab:
            ready(lab)
            startup.append(ms(begin))
            begin = NOW()
            server = start(lab, 0)
            try:
                url = f"http://127.0.0.1:{server.server_address[1]}/api/state"
                with http.open(url, timeout=3) as response:
                    if response.status != 200:
                        raise RuntimeError(f"unexpected dashboard status {response.status}")
                    data = json.load(response)
                if not data.get("simulation_only"):
                    raise RuntimeError("dashboard reports non-simulation state")
                dashboards.append(ms(begin))
                # One fresh order per new Lab so active-order policy doesn't skew results.
                n = lab.count()
                begin = NOW()
                header = lab.call("order", "valid")
                result = lab.wait(lambda e: e.get("source") == "bridge"
                                  and e.get("reason") == "ORDER_ACCEPTED"
                                  and e.get("header") == header, n, timeout=4)
                if not result:
                    raise RuntimeError("valid order result missing")
                latency.append(ms(begin))
            finally:
                server.shutdown()
                server.server_close()
    return {
        "lab_start_to_first_healthy_heartbeat_ms": metrics(startup),
        "dashboard_bind_to_http_200_state_ms": metrics(dashboards),
        "valid_order_request_to_observed_accept_ms": metrics(latency),
    }


def measure_repeated(root, run_count):
    sample = []
    native_ms = []
    signatures = []
    for i in range(run_count):
        run = root / f"run-{i}"
        run.mkdir()
        log = run / "events.jsonl"
        begin = NOW()
        with Lab(log) as lab:
            scenario_results = run_demo(lab,supplemental_freeze=True)
            # Read after Lab.close() flushes and logs the final supervised exits.
        duration = ms(begin)
        (run / "scenario-results.json").write_text(json.dumps(scenario_results, indent=2) + "\n")
        report = generate_report(run)
        verify_manifest(run)
        if report["scenario_pass_count"] != 7 or report.get("supplemental_pass_count") != 1:
            raise RuntimeError(f"run {i+1}: fewer than seven verified scenarios")
        signature = [(r["scenario"], r["passed"], r["evidence_reason_codes"])
                     for r in report["scenarios"]+report.get("supplemental_scenarios",[])]
        signatures.append(signature)
        pending = None
        for e in (json.loads(x) for x in log.read_text().splitlines()):
            if e.get("source") != "bridge":
                continue
            if e.get("event") == "command_received":
                pending = e["elapsed_ms"]
            elif e.get("event") == "decision" and pending is not None:
                native_ms.append(e["elapsed_ms"] - pending)
                pending = None
        sample.append({
            "run": i + 1,
            "wall_ms": duration,
            "events": report["total_events"],
            "event_log_bytes": log.stat().st_size,
            "scenario_pass_count": report["scenario_pass_count"],
            "supplemental_pass_count":report.get("supplemental_pass_count"),
            "build_identifiers": report["build_identifiers"],
        })
    return {
        "runs": sample,
        "scenario_result_signatures_match": all(s == signatures[0] for s in signatures),
        "command_received_to_decision_log_ms": metrics(native_ms),
        "event_log_growth_bytes_total": sum(r["event_log_bytes"] for r in sample),
        "event_log_bytes_per_independent_run": metrics(r["event_log_bytes"] for r in sample),
    }


def project_disk():
    """Actual project files; don't account for caches, backups, release or .git."""
    excluded = {"__pycache__", ".git", "backups", "baseline", "release"}
    apparent = 0
    allocated = 0
    count = 0
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in excluded]
        for name in files:
            path = Path(folder) / name
            if path.is_symlink():
                continue
            try:
                info = path.stat()
                apparent += info.st_size
                allocated += info.st_blocks * 512
                count += 1
            except OSError:
                continue
    return {"files": count, "apparent_bytes": apparent, "allocated_bytes": allocated,
            "excluded_directories": sorted(excluded)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runs", type=int, choices=range(1, 11), default=3)
    p.add_argument("--output", type=Path, default=ROOT / "evidence/performance.json")
    p.add_argument("--skip-tests", action="store_true", help="explicitly skip suite timing (labelled unmeasured)")
    args = p.parse_args()
    # Build before measuring startup. Compilation is not part of runtime.
    subprocess.run(["make", "-C", "qnx"], cwd=ROOT, check=True)
    begin = NOW()
    usage_start_self = resource.getrusage(resource.RUSAGE_SELF)
    usage_start_children = resource.getrusage(resource.RUSAGE_CHILDREN)
    with MemorySampler() as mem, tempfile.TemporaryDirectory(prefix="edge-perf-") as temp:
        tmp = Path(temp)
        interact = measure_interactive(tmp, args.runs)
        repeated = measure_repeated(tmp, args.runs)
        test = {"measured": False}
        if not args.skip_tests:
            started = NOW()
            result = subprocess.run(["sh", "scripts/test.sh"], cwd=ROOT, capture_output=True, text=True)
            test = {"measured": True, "wall_ms": ms(started), "exit_code": result.returncode}
            # Keep report concise and avoid arbitrary host paths; retain concise summary lines.
            combined = result.stdout + result.stderr
            test["summary_lines"] = [s for s in combined.splitlines()
                                     if s.startswith(("Ran ", "OK", "FAILED", "PASS "))][-20:]
            if result.returncode:
                print(combined[-8000:], file=sys.stderr)
        aggregate_wall = ms(begin)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    usage_self = resource.getrusage(resource.RUSAGE_SELF)
    user_cpu = usage.ru_utime - usage_start_children.ru_utime + usage_self.ru_utime - usage_start_self.ru_utime
    sys_cpu = usage.ru_stime - usage_start_children.ru_stime + usage_self.ru_stime - usage_start_self.ru_stime
    result = {
        "scope": "Linux development machine only; not QNX real-time timing",
        "repeated_runs": args.runs,
        "interactive": interact,
        "repeated_demo": repeated,
        "test_suite": test,
        "performance_run_total_wall_ms": aggregate_wall,
        "resource_cpu_user_seconds": round(user_cpu, 3),
        "resource_cpu_system_seconds": round(sys_cpu, 3),
        "memory": {
            "sample_interval_ms": 20,
            "samples": mem.sample_count,
            "peak_tree_rss_kib": mem.peak_rss_kib or None,
            "peak_observed_process_count": mem.peak_process_count,
            "rusage_max_individual_child_rss_kib": usage.ru_maxrss,
            "note": "Sampled sum of resident pages across benchmark parent and descendants; shared pages may be counted more than once and transient peaks may be missed. Linux ru_maxrss is a maximum individual child value, not an aggregate."
        },
        "disk": project_disk(),
        "notes": [
            "Wall timing includes host scheduling, process pipes and local Python orchestration.",
            "Command log delta uses millisecond supervisor receipt timestamps (quantized, zero is possible).",
            "Repeated demos use separate temporary logs, never append indefinitely to the default evidence log.",
            "No QNX SDK, hardware, MQTT broker, external network, or benchmark dependency installed.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2))
    return int(bool(test.get("exit_code")) or not repeated["scenario_result_signatures_match"])


if __name__ == "__main__":
    raise SystemExit(main())
