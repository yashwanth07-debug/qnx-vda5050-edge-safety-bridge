# QNX VDA5050 Edge Safety Bridge — local command validation and fault recovery for simulated mixed fleets

**One-line summary:** A deterministic native C safety-policy gate between
VDA5050-style fleet orders and a simulated warehouse robot, with bounded
recovery and traceable evidence.

**Inspiration.** Mixed AMR/AGV fleets receive orders from a fleet manager that
can be delayed, stale, malformed or simply wrong for the current situation. A
disconnect or a frozen process makes blind continuation of an old order
dangerous. The question behind this project was: where can a local boundary sit
that independently decides whether motion is still permitted?

**Problem.** A remote controller cannot by itself establish whether local motion
is safe right now. Robots need a local check of command freshness, sequence and
duplicate history, speed limits, approved routes, restricted zones, fleet and
robot heartbeats, lifecycle state and crash or freeze conditions — and a defined
recovery path that never silently resumes old motion.

**Solution.** Orders in a documented subset of VDA5050-style JSON are translated
into bounded native C input. A native policy engine validates them and issues
only a time-limited motion permission, which is revoked on loss of health or
communication. A host supervisor watches the simulated robot subprocess,
distinguishes a crash from a freeze, verifies replacement heartbeats and
enforces a bounded restart budget. Recovery requires explicit checks and a fresh
validated order.

**Why VDA5050 matters.** VDA5050 defines a common interface between mobile
robots and fleet control across vendors. This prototype explores where a local
policy boundary can sit relative to that interface, and follows a documented
subset rather than claiming compliance with the whole specification.

**Features.**
- Order parsing plus sequence and duplicate-history checks; approved route,
  speed and expiry policy.
- Eight explicit lifecycle states with separate reason-coded decisions.
- Fleet and robot heartbeat watchdog with an expiring simulated permission.
- Crash and freeze detection, two restart attempts per isolated session, backoff
  and verification of a stopped heartbeat from a newer process generation.
- Explicit recovery and a fresh validated order before motion resumes.
- Loopback dashboard, live scenario controls, saved-trace replay, and
  JSON/JSONL/CSV/HTML evidence exports with SHA-256 manifests.

**Architecture.** Python fleet simulator → JSON adapter → native C parser and
policy engine → lifecycle and motion permission → isolated simulated robot.
Host supervision, heartbeat telemetry and a structured event journal connect to
a local dashboard and report exporter. The Linux and QNX entry points are
separate and share the portable decision core. See
[technical architecture](technical-architecture.md).

**Tested behaviour.** A rejected order cannot grant motion. The simulator enters
HOLD or SAFE_STOP according to cause; recovery checks current health, stopped
state and a fresh command. Recorded Linux simulator results: **94/94 automated
tests passed**, **7/7 required scenarios passed** (A–G) plus a supplemental
freeze scenario H, all **64 lifecycle transition pairs** passed, crash recovery
and a bounded restart-limit verification passed, dashboard/API and recorded
replay checks passed, JSON/JSONL/CSV/HTML exports passed, three independent
replay runs produced matching decision signatures, and observed Linux
process-tree RSS peaked at approximately **40.55 MiB**. Details and timings are in
[testing evidence](testing-evidence.md). All of this is Linux simulator
verification; no latency, real-time or QNX claim follows from it.

**QNX relationship.** The intended target is QNX SDP 8.0. The repository contains
a separate QNX-oriented C adapter (`qnx/qnx_main.c`), a target Makefile with a
conditional `qcc` target, and a local message-channel design using
`ChannelCreate`, `ConnectAttach`, `MsgSend`/`MsgReceive`/`MsgReply` plus a
monotonic timer pulse — all intended for QNX SDP 8.0 and **source-level
preparation only**. The QNX compiler, target image, native binary, boot logs and
runtime measurements were not available and have not been verified. Linux
results are never presented as QNX results. See
[QNX relationship](qnx-evidence.md).

**Limitations and future work.** This is a numeric simulator, not a robot
controller. The map and motion model are simplified. There is no certified
braking, collision avoidance or field safety assessment, no full VDA5050
interoperability and no MQTT broker integration. Next steps: transport
authentication, QNX-native supervision and timing verification on a licensed
target, standards interoperability testing and independent industrial safety
review before any real-world evaluation.

**Reproduce.** From the project root:

```sh
make -C qnx bridge-linux
./scripts/test.sh
./scripts/demo.sh --once --port 0 --evidence-dir /tmp/edge-review-evidence
```

See [build and run](build-and-run.md). The recorded replay opens locally. No
credentials or network connection are required.

**AI/tool use.** OpenAI assistant/Codex tooling assisted development support,
test harnesses, documentation, evidence review and preparation. The runtime
decision engine is native C and contains no language model. The repository owner
remains responsible for the design and the source.

**Submission stage.** This repository is a public, MIT-licensed technical
release. No Devpost submission was created from it, no video was published, and
no QNX runtime verification is claimed.
