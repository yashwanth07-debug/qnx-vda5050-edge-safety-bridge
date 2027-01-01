# Architecture and design boundaries

The product is an original **simulation-only Linux prototype**. The native engine runs in a separate C process; it is not a certified controller. QNX target source is prepared but uncompiled and unexecuted.

```text
Fleet simulator (VDA5050-style JSON and heartbeat)
   │ local message transport / process pipes
   ▼
Host transport and protocol adapter ────► raw/normalized input event
   │ normalized bounded messages
   ▼
Native C parser → policy validation → safety lifecycle / decision
   ▲                    ▲                    │
   │                    └─ local map/policy   ├─ ACCEPT (time-bounded lease)
   │                                         ├─ REJECT (no unsafe lease)
   │ heartbeat/health/process generation     ├─ HOLD
   │                                         └─ SAFE_STOP
Watchdog supervisor ◄──── robot telemetry ────┤
   │ bounded process restart                  ▼
   └────────────────────────────────────► dummy robot process
                                  (simulated position/speed/action)
All components → structured JSONL event journal → summary / CSV / HTML / hashes
                                                   │
                                              localhost UI/API
```

## Layers

| Layer | Current responsibilities | Main files |
|---|---|---|
| Transport/input | Local bounded JSON and stdin/stdout simulation; no compulsory MQTT broker | `simulator/transport.py`, `simulator/protocol.py`, fleet simulator, local supervisor |
| Parse | Strict types/identifiers, bounded native command layout, order and route structure | `qnx/command_validator.c` |
| Policy | Speed, age, zones, topology, action subset, state and health prerequisites | `qnx/safety_policy.c`, `configs/safety-policy.json` |
| State machine | Decision, lifecycle, motion permission, latch and recovery | `qnx/safety_bridge.c`, `qnx/state_machine.c`, `qnx/event_codes.c`, `qnx/bridge.h` |
| Watchdog | Heartbeat freshness, process generation, failure detection and native deadline checks; host restart orchestration | `qnx/heartbeat.c`, `qnx/watchdog.c`, `simulator/supervisor.py`, `simulator/supervision.py` |
| Robot adapter | Finite permission lease, simulator telemetry, numeric movement; optional fault injection | `simulator/robot_adapter.py`, `simulator/robot_simulator/robot.py` |
| Evidence | Structured events and offline report validation/exports | `simulator/event_record.py`, `simulator/evidence.py`, `scripts/generate-report.sh`, `evidence/` |
| Dashboard/API | Loopback-only state display, fixed demo actions and downloads | `dashboard/` |
| Tests | Repeatable JSON fixtures, native integration, watchdog, API and evidence checks | `tests/` |

The input adapter validates the supported VDA5050-style subset before native translation. The C core separately checks normalized input against local policy. Incoming transport metadata is not authority to override speed, zones or health policy. Native decisions and simulator measurements are emitted as distinct sources: receiving a command, accepting it and observing simulated movement are not interchangeable evidence.

## Timing and motion model

The default simulated fleet and robot heartbeat intervals are 150 ms; fleet deadline 900 ms, robot deadline 650 ms, maximum order age 2,200 ms, future timestamp tolerance 100 ms, maximum speed 800 mm/s and minimum battery 25%. A native order lease is bounded by remaining command age, and the host grants the dummy robot no more than 220 ms of permission at a time. These are development simulation settings, not measured QNX deadlines. A monotonic clock tracks live deadline/heartbeat intervals, while the order's UTC timestamp provides initial age. A clock correction or version ambiguity is not a proof of trusted time. The Linux polling loop and finite movement lease provide conservative behavior for simulation, but they are **not** bounded real-time execution guarantees. A separate binary/IPC design for a licensed QNX system must be verified there later.

The warehouse map is a small, fixed demonstration graph (dock, aisle, pack and restricted node). The current simulator changes a single scalar position toward the last trusted node (0/1/2/3 m for dock/aisle/pack/restricted), using the first edge speed as the bounded permission. It does not traverse physically modeled edge trajectories or apply different speed profiles along a route. Normal/slow/stuck modes change numeric speed; heartbeat pause, obstacle flag, battery, emergency stop, invalid mode, owned-process crash and freeze inject faults. A numerical position along the simulation is not measured physical position. Action/route fields are bounded and cover only the allowed subset; unsupported behavior is rejected, not silently executed. Per-edge geometry, safe stopping distances and inter-robot collision prevention are not modeled at industrial fidelity.

## Failure and recovery behavior

No motion permission is granted at startup or while health is uncertain. A valid fresh order may grant a lease; policy rejection cannot authorize unsafe movement. A fault or stale heartbeat stops permission and latches a hold/stop condition. The host supervises only its own dummy child, matching the PID and generation of reported telemetry. Missing telemetry for 650 ms plus 100 ms grace triggers process termination. The restart budget is two attempts per isolated simulation, with exponential backoff of 150 then 300 ms; explicit reset starts a new isolated budget. Restart verification requires a new process heartbeat, zero speed, READY/IDLE, acceptable battery and no e-stop. The native latch remains set until explicit recovery. Restart and connection restoration alone do not resume a previously accepted order. Recovery must establish current healthy conditions and then accept a new valid order. The previous and resulting lifecycle states, decision and reason are included in the evidence model.

## Operational limits

Use it without Internet access or real hardware. The HTTP server binds to loopback, and the input paths remain simulation-only. Native input lines are bounded to 4 KiB, host JSON to 16,384 characters, input queue to 64, native order history to 256 IDs (no eviction), and native order attempts to 20 per fixed one-second window. The 10,000-event journal cap triggers a recorded stop and shuts down the owned simulation; the live dashboard displays only the latest 1,000 events. These limits do not establish a formal bound on overall memory, thread count, or latency. The current prototype does not include an actual MQTT connection, safety-certified hardware, persistent fleet state, cryptographic message authentication, a production QNX execution path, or production fault isolation. The [state machine](safety-state-machine.md), [VDA5050 scope](vda5050-support.md), [evidence format](evidence-format.md) and [QNX integration](qnx-integration.md) document these boundaries explicitly.
