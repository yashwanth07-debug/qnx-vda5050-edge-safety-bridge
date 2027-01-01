# Test plan and acceptance evidence

Run the original baseline tests before modifications; preserve their output. The earlier prototype result of 31 passing tests is historical, not evidence for this release. The expanded test report records the actual total, runtime, failures and environment after productization; do not infer success from a planned test count.

## Reproducible entry points

```sh
./scripts/test.sh
python3 tests/check_live_demo.py
node tests/dashboard-ui-test.cjs
./scripts/demo.sh --once
./scripts/generate-report.sh evidence
```

The demo should return nonzero on required scenario failure. The browser replay test is a frontend logic check; it is not a screenshot or proof that a browser is installed. The HTTP integration checks actual local HTTP if the environment permits loopback. If graphical browser rendering was unavailable, record the precise limitation rather than fabricating a screenshot.

## Functional scenario checks

| Case | Stimulus | Acceptance evidence |
|---|---|---|
| A | Fresh valid route and healthy initial telemetry | ACCEPT, simulated movement/speed/position changes under lease |
| B | Speed above configured maximum | REJECT, reason identifies speed policy, unsafe speed not observed |
| C | Route traverses restricted location | REJECT and restricted-zone reason |
| D | Stale timestamp | REJECT with command age and expiry reason |
| E | Fleet simulator disconnects | Heartbeat timeout and SAFE_STOP, zero simulated speed |
| F | Restore connection and explicitly request recovery | Current health checked; fresh command required before accepting motion |
| G | Kill only the owned robot simulator process | Actual process death/identity event, bounded restart, new heartbeat/generation, no silent resumption |

## Detailed coverage matrix

- Input validation: missing fields, wrong type (including boolean/integer ambiguity), bad timestamp, duplicate JSON keys, non-finite numbers, too-large messages, unsupported fields/actions, bad IDs and malformed native lines.
- Sequencing and routing: repeated order IDs, out-of-order header/update identity, invalid node/edge reference and sequence, unsupported route topology, restricted zone, speed limit.
- Health policy: low battery, e-stop, obstacle, invalid state, fleet timeout, robot heartbeat timeout, stale command and lease expiry.
- Lifecycle: startup defaults, valid authorization, invalid transition denial, safe hold/rejection, blocked recovery, explicit recovery and fresh-order requirement.
- Watchdog: healthy child, crash, freeze or lost heartbeat, stale-generation messages, restart/backoff budget, escalation when policy exhausted, recovered child without resuming prior motion.
- Evidence: contiguous event identity/sequence, reason-code and state transitions, event-based scenario result validation, JSONL/CSV/HTML export, report generation and integrity/hash checks.
- Local API: expected system/status routes, loopback binding, action allowlist, invalid inputs, bounded requests and offline replay behavior. Production access control is not established by this suite.
- Deterministic comparison: compare decision codes, scenario outcomes and state transitions for equivalent synthetic inputs. Timestamps, PIDs, latency and scheduling are expected to differ across runs; do not compare byte-identical log files as determinism proof.
- Performance: measure actual Linux startup/run/test duration, command decision observation latency, RSS as available, event-log growth and project size. Distinguish process CPU from wall time and non-aggregate RSS from total memory.

## Release checks

Extract the release into a fresh directory, rebuild and run the full demo/test suite there without absolute workspace paths, inspect generated evidence and check license, manifests, and archive contents for secrets and redundant artifacts. Validate report claims against the recorded scenario event IDs. Preserve the original backup and separate baseline logs. Report remaining limitations and blockers explicitly.

## Not tested by this suite

Licensed QNX build/runtime and QEMU guest, production MQTT/version interoperability, field safety, physical hardware, hardware-in-loop, real-time deadlines, cryptographic audit authenticity, external Internet exposure or independently assessed certification. These require separate authorization and actual target evidence.

## Final measured verification

- Original v1 baseline re-run: 31/31.
- Final v2 suite: 94/94, 33.796 seconds; 31 retained plus 63 added.
- Native transition harness asserts all 64 source/destination pairs in one test, including fail-closed invalid transitions. Actual run observes all eight lifecycle states.
- Supplemental H proves injected SIGSTOP of a still-existing robot process, heartbeat timeout, safe stop, bounded restart, and fresh stopped-generation verification. Repeated freezes and crashes hit the same two-restart budget; explicit operator reset starts a new isolated session budget.
- Dashboard: all ten controls exercised through actual loopback HTTP against real simulator processes; 16 dashboard HTTP boundary tests + one full live-control integration (plus the baseline dashboard HTTP test). The 1,201-event export regression confirms full journal, not merely UI tail.
- Both Node replay tests used saved evidence, including H; no graphical browser screenshot claimed.
- Evidence: 16 unit tests, separately actual canonical manifest and semantic JSON/CSV/HTML verification.
