# QNX VDA5050 Edge Safety Bridge

**A deterministic local safety boundary for simulated warehouse robots: it validates VDA5050-style fleet commands, blocks stale or unsafe actions, detects process failure, and forces a controlled safe state during communication or robot faults.**

> **Status: Linux simulation prototype. The included QNX adapter is source-level integration preparation. QNX 8.0 compilation and runtime execution were not verified in this environment. This project is not safety-certified and does not control physical robots.**

**▶ [Watch the 2:38 demonstration](docs/media/demo.html)** — narrated walkthrough of the recorded Linux evidence. Hosted copy: <https://yashwanth07-debug.github.io/qnx-vda5050-edge-safety-bridge/>. Linux evidence footage, not QNX footage.

![Architecture overview — illustrative concept visual, not runtime evidence](docs/images/architecture-overview.png)

*Illustrative concept visual. It is gallery artwork, not runtime evidence and not a QNX execution record. Real screenshots of the running local dashboard are further down in this README.*

---

## What the project does

The bridge sits between a fleet-control system and a simulated AMR/AGV. A native
C safety-policy engine validates bounded VDA5050-style JSON commands against a
local policy, grants only a short-lived simulated motion permission, and revokes
that permission when health or communication is lost. A supervisor watches the
simulated robot process for crashes and freezes, restarts it within a bounded
budget, and refuses to resume old motion automatically. Everything that happens
is written to an event journal, exported as JSON / JSONL / CSV / HTML with
SHA-256 manifests, and can be watched live in a loopback-only dashboard.

## Problem

Warehouse fleets increasingly mix robots from different vendors. The fleet
manager can send invalid, stale, replayed or unsafe commands, and connectivity
or process failures can leave a robot without a trustworthy local decision. A
remote application cannot by itself establish whether motion is permitted *right
now*.

## Solution

Put an independent, deterministic, local policy boundary in the path. The
prototype:

- parses a documented **subset** of VDA5050-style order JSON in a strict
  validator and rejects malformed, duplicated, expired or replayed orders;
- enforces **speed limits, approved routes, restricted zones and command
  freshness**;
- tracks **fleet and robot heartbeats** with a watchdog and turns lost
  connectivity into `SAFE_STOP`;
- runs an explicit **eight-state lifecycle** with a separate decision outcome;
- detects **process crash and process freeze** differently, restarts within a
  **bounded** budget, and requires **verified recovery plus a fresh order**
  before any motion resumes;
- records **reproducible evidence**: journals, reports, exports and manifests.

## Key features

| Capability | Detail |
|---|---|
| Native C safety-policy engine | `qnx/` — strict parser, policy checks, lifecycle, watchdog, reason codes; compiled and exercised on Linux |
| Eight-state lifecycle machine | INIT, READY, MOVING, HOLD, SAFE_STOP, FAULT, RECOVERING, OFFLINE; all 64 transition pairs tested |
| Python fleet and robot simulator | `simulator/` — synthetic fleet manager, protocol adapter, isolated robot process |
| Watchdog and supervision | fleet/robot heartbeat deadlines, crash vs. freeze detection, bounded restart with backoff |
| Loopback dashboard | `dashboard/` — live state, telemetry, scenario controls, replay of recorded evidence |
| Evidence pipeline | JSONL journal → `summary.json`, `events.csv`, `report.html`, `manifest.sha256` |
| Reproducible scripts | build, test, demo, report, performance measurement |

## Architecture

```text
        VDA5050-style fleet simulator (synthetic orders + heartbeats)
                                │  bounded local messages / pipes
                                ▼
   protocol adapter ──► native C parser ──► policy validation
                                │
                       lifecycle + motion permission
                                │
                    robot adapter ──► isolated dummy robot process
                                ▲                 │
                 watchdog / supervisor ◄──────────┘  (heartbeats, telemetry)
                                │
             structured JSONL event journal
                                │
      loopback dashboard (127.0.0.1) ──► JSON / JSONL / CSV / HTML + SHA-256
```

The C engine, the fleet simulator and the robot simulator are separate
processes coordinated by a host supervisor. The Python layer is orchestration
and simulation, **not** the native safety engine. All motion is a simulated
numeric quantity. See [docs/architecture.md](docs/architecture.md) and
[submission/technical-architecture.md](submission/technical-architecture.md).

## Safety states

The lifecycle distinguishes **INIT, READY, MOVING, HOLD, SAFE_STOP, FAULT,
RECOVERING and OFFLINE**. A decision is reported separately as **ACCEPT, REJECT,
HOLD or SAFE_STOP** (the legacy `state` field carries PASS / REJECT / HOLD /
SAFE_STOP for compatibility). A rejected command never grants motion and may
conservatively stop previously simulated motion; no prior command is silently
resumed. See [docs/safety-state-machine.md](docs/safety-state-machine.md).

![Command validation flow — illustrative concept visual](docs/images/command-validation-flow.png)

*Illustrative concept visual, not runtime evidence.*

## Tested scenarios

| Scenario | Stimulus | Verified behaviour |
|---|---|---|
| A — Valid order | Fresh, allowed route, healthy telemetry | `ACCEPT`, simulated motion under a bounded lease |
| B — Excess speed | Speed above the configured limit | `REJECT` with speed policy reason; no unsafe motion |
| C — Restricted zone | Route through a restricted node | `REJECT`, restricted zone identified |
| D — Late command | Stale order timestamp | `REJECT`, expired command identified |
| E — Disconnect | Fleet heartbeat stops | Watchdog timeout → `SAFE_STOP`, zero speed |
| F — Recovery | Reconnect and request recovery | Explicit checks; fresh validated order required before motion |
| G — Process failure | Owned robot process killed | Fault recorded, bounded restart, verified new heartbeat, no automatic motion |
| H — Freeze (supplemental) | Real `SIGSTOP` of the robot process | Heartbeat timeout, safe stop, supervised termination, bounded restart |

Scenarios A–G are the seven required scenarios; **H is supplemental** and is
counted separately. Expectations above are the acceptance criteria — the actual
recorded results are in `evidence/scenario-results.json`, `evidence/events.jsonl`
and `evidence/report.html`.

![Fault recovery flow — illustrative concept visual](docs/images/fault-recovery-flow.png)

*Illustrative concept visual, not runtime evidence.*

## Linux verification results

All results below were produced on **Linux with the simulator only**.

| Check | Result |
|---|---|
| Automated test suite (`./scripts/test.sh`) | **94/94 passed** |
| Required scenarios | **7/7 passed** |
| Supplemental freeze scenario (H) | **passed** |
| Lifecycle transition matrix | **all 64 transition pairs passed** |
| Crash recovery | **passed** |
| Bounded restart-limit verification | **passed** |
| Dashboard / API checks | **passed** |
| Recorded-evidence replay checks | **passed** |
| JSON / JSONL / CSV / HTML exports | **passed** |
| Independent replay runs | **3 runs**, matching decision signatures |
| Observed Linux process-tree RSS | **≈ 40.55 MiB** peak sampled |

These are Linux/simulator verification results. They are **not** QNX results,
not real-time guarantees and not safety certification. Raw output is in
`evidence/` (`tests.txt`, `scenario-results.json`, `summary.json`,
`performance.json`, `report.html`, `manifest.sha256`) and
`submission-evidence/`.

## Demonstration video

[![Watch the demonstration — 2:38 narrated walkthrough of the recorded Linux evidence](docs/media/poster.jpg)](docs/media/demo.html)

**▶ [Open the player page](docs/media/demo.html)** — 2:38, 1280×720, H.264/AAC,
7.2 MB, plays in the browser with sound.

The video is a narrated walkthrough of the **recorded Linux simulator evidence**
in `evidence/` and `submission-evidence/`: the problem, the local validation
flow, scenarios A–G plus the supplemental freeze scenario, and the honest scope
(Linux verified, QNX still pending). It is Linux evidence footage, **not** QNX
footage, and it is not a live QNX run.

> GitHub strips raw `<video>` tags from Markdown and serves repository `.mp4`
> files as downloads rather than inline playback, so the player is a small
> self-contained HTML page. A hosted copy is published by
> `.github/workflows/pages.yml` on GitHub Pages at
> <https://yashwanth07-debug.github.io/qnx-vda5050-edge-safety-bridge/>.
> The original 1080p upload is also kept at
> [`docs/media/edge-safety-bridge-demo-1080p.mp4`](docs/media/edge-safety-bridge-demo-1080p.mp4).

The recording plan that the video follows is
[submission/demo-script-under-3-minutes.md](submission/demo-script-under-3-minutes.md).
The underlying evidence can be re-verified with `./scripts/test.sh`,
`./scripts/demo.sh --once --port 0 --evidence-dir /tmp/edge-review-evidence` and
`./scripts/generate-report.sh evidence --verify`.

## QNX relationship

The project is **QNX-targeted**, and this is stated precisely:

- **What exists.** `qnx/qnx_main.c` is a separate QNX-oriented adapter that
  implements a proposed fixed-priority local message channel
  (`ChannelCreate`, `ConnectAttach`, `MsgSend` / `MsgReceive` / `MsgReply`) and a
  `CLOCK_MONOTONIC` 25 ms timer pulse via `timer_create` / `SIGEV_PULSE`. The
  `qnx/Makefile` has a conditional `qcc` target (`gcc_ntox86_64`). The portable C
  core is shared between the Linux and QNX entry points. Design notes and the
  target workflow are in [docs/qnx-design.md](docs/qnx-design.md) and
  [docs/qnx-integration.md](docs/qnx-integration.md).
- **What was not done.** The QNX compiler, QNX SDP 8.0 installation, target
  image, native binary, boot logs, runtime logs and QNX performance measurements
  were **not available and not verified**. No QNX compilation or execution
  happened, and no QNX runtime is claimed.
- **Rule applied throughout.** Linux results are never described as QNX results.
  QNX host timing, process behaviour and latency do not follow from the Linux
  runs.

## Limitations

- Simulation only: no physical robot, no actuator or brake interface, no
  real-world collision avoidance and no hardware emergency-stop circuit.
- Not safety-certified; no SIL/PL, ISO 26262 or IEC 61508 assessment.
- The map, motion model and localization are simplified numeric models.
- The protocol is a **documented subset** of VDA5050-style JSON, not full
  VDA5050 compliance and not independently validated interoperability.
- No MQTT transport and no broker integration are implemented.
- Order history is capped at 256 identifiers with no eviction; order updates are
  deliberately unsupported; only a fixed graph and a limited action subset are
  handled.
- In-memory replay tracking is not durable cryptographic anti-replay protection.
- Linux process execution does not prove bounded latency, real-time behaviour or
  QNX execution.
- No production readiness, field readiness or commercial deployment is claimed.

## Installation

Requirements for the Linux demo: a C11 compiler (GCC or compatible), GNU Make,
and Python 3.12 with its standard library. Node.js is optional for the two
JavaScript replay tests. No database, broker, GPU, API key, license or Internet
connection is needed.

```sh
git clone https://github.com/yashwanth07-debug/qnx-vda5050-edge-safety-bridge.git
cd qnx-vda5050-edge-safety-bridge
make -C qnx bridge-linux
```

All paths inside the project are relative, so the build works from any clone
location. No credentials, no network access and no QNX SDK are needed for the
Linux demo.

## Demo commands

```sh
# One-shot demo: runs all seven required scenarios plus supplemental H,
# writes evidence and a report, then exits.
./scripts/demo.sh --once --port 0 --evidence-dir /tmp/edge-review-evidence
```

The full interactive demo (dashboard plus manual controls) is
`./scripts/demo.sh`; the shorter subset is `./scripts/demo-short.sh`. A failed
required scenario makes the demo exit non-zero.

## Dashboard commands

```sh
./scripts/demo.sh --serve --interactive --start-delay 2 --pause .25
# then open http://127.0.0.1:8080 on the machine running the demo
```

The dashboard is **loopback-only** (`127.0.0.1`). It is **not a public hosted
demo**, it does not accept remote connections by design, and it needs no login.
Do not forward the port, put it behind a proxy or expose it through a tunnel.
The API is `GET /api/state` plus a same-origin `POST /api/action` with a fixed
action allowlist; exports are `/exports/snapshot.json`, `/exports/events.csv`,
`/exports/report.html` and `/exports/evidence.zip`. The state snapshot keeps the
most recent 1,000 events; export endpoints capture the full bounded journal (up
to 10,000 entries).

For an offline look without running anything, open the self-contained recorded
replay: [`evidence/Dashboard-Recorded-Test.html`](evidence/Dashboard-Recorded-Test.html).

| Live dashboard (real screenshot) | Recorded replay (real screenshot) |
|---|---|
| ![Live dashboard showing an accepted order](docs/images/dashboard-live-accept.png) | ![Recorded replay view](docs/images/dashboard-recorded-replay.png) |

*Screenshots taken from the actual local dashboard in a headless browser:
`dashboard-live-accept.png` shows `ACCEPT` / `MOVING`,
`dashboard-live-reject.png` shows `REJECT` / `UNSAFE_SPEED`, and
`dashboard-live-fault.png` shows `SAFE_STOP` after a process failure.
`docs/images/dashboard-concept.png` is illustrative concept artwork, not a
screenshot.*

## Test commands

```sh
./scripts/test.sh                            # 94 automated tests
python3 tests/check_live_demo.py             # real CLI + loopback HTTP dashboard
node tests/dashboard-ui-test.cjs             # recorded dashboard JavaScript
node tests/dashboard-full-replay-test.cjs    # full recorded-evidence replay
```

Tests use simulated orders, owned child processes, JSON evidence and loopback
HTTP only. See [docs/test-plan.md](docs/test-plan.md).

## Evidence guide

```sh
./scripts/generate-report.sh evidence --verify   # verify manifest and recompute reports
(cd evidence && sha256sum -c manifest.sha256)    # verify canonical evidence hashes
./scripts/generate-report.sh evidence-short --short --verify
```

| Path | Contents |
|---|---|
| `evidence/` | Canonical recorded run: `events.jsonl`, `events.csv`, `summary.json`, `scenario-results.json`, `report.html`, `Dashboard-Recorded-Test.html`, `manifest.sha256`, test/demo output, `performance.json` |
| `evidence-short/` | Smaller short-run recording of the same formats |
| `submission-evidence/` | Dated verification output: tests, demo, replay, evidence verification, QNX preflight, secret scan, environment |
| `docs/evidence-format.md` | Event schema, export rules, verification semantics |

Checksums detect accidental changes; they are not signatures and do not prove
authorship against someone with write access.

## Repository tree

```text
qnx/                  native C safety engine, Linux and QNX entry points, Makefile
simulator/            protocol adapter, fleet and robot simulators, supervisor, scenario runner
configs/              simulation-only policy, robot/map and demo definitions
dashboard/            loopback HTTP API and front-end
docs/                 architecture, state machine, VDA5050 scope, QNX design, test plan, images
evidence/             recorded canonical run and generated reports
evidence-short/       shorter recorded run
submission/           project description draft, recording plan, requirement mapping
submission-evidence/  dated verification output for tests, demo, replay and preflight
tests/                automated protocol, engine, process, API and evidence checks
scripts/              build, demo, test, report, performance and packaging helpers
SECURITY.md           trust boundaries, limitations and hardening plan
LICENSE               MIT
FILE_MANIFEST.txt     SHA-256 of every committed file
```

## Security

The dashboard binds to loopback and applies a same-origin CSRF token, a fixed
action allowlist, a 512-byte POST limit and at most five actions per second.
The restart policy allows two attempts (150/300 ms backoff) per isolated
simulation session. No production authentication or authorization exists — do
not expose it publicly, forward its port or attach real actuators. See
[SECURITY.md](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE). QNX SDKs, target images, third-party software and
the VDA5050 specification keep their own terms and are not redistributed here.

## AI / tool-use disclosure

OpenAI assistant / Codex tooling assisted development support, test harnesses,
documentation, evidence review and preparation. The runtime decision engine is
native C and contains no language model. The repository owner remains
responsible for the design, the source and any use of this material.

## Future work

1. Obtain a licensed QNX SDP 8.0 entitlement and target image, then compile and
   run `qnx/qnx_main.c` on a genuine QNX target and record the results separately
   from Linux.
2. Validate real VDA5050 version and schema interoperability, then add an
   authenticated MQTT transport.
3. Durable anti-replay state, process identity and clock-health checks, signed
   evidence and fuzzing of the input surface.
4. Independent industrial safety review, hazard analysis and hardware safety
   architecture before any real-world evaluation.
