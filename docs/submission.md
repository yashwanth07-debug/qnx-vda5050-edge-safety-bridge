# QNX VDA5050 Edge Safety Bridge

**Tagline:** A deterministic local safety boundary for autonomous warehouse robots.

**Product description:** A local deterministic safety boundary for autonomous warehouse robots. It validates fleet commands, blocks unsafe or stale actions, detects process failure, and forces a controlled safe state during communication or robot faults.

## Short description (under 200 words)

Mixed fleets of warehouse robots need dependable local decisions even when upstream fleet commands are incorrect, stale, or interrupted. QNX VDA5050 Edge Safety Bridge is a Linux simulation prototype that places a native C policy engine between a VDA5050-style fleet manager and an isolated robot simulator. It validates orders, rejects excessive speed, forbidden routes and expired commands, and revokes simulated movement permission on heartbeat loss. It detects both process crashes and freezes, limits restarts, and requires validated recovery and fresh orders before movement. The local operations dashboard displays decisions, robot telemetry, recovery and event history. An evidence exporter produces structured logs, reports and checksum manifests. QNX is the intended target; source-only IPC and timer/pulse preparation are included. No QNX compilation or execution is claimed. No physical robot was used, and the prototype is not safety-certified. Full VDA5050 interoperability and MQTT integration remain future work.

## Full project description

Warehouse automation increasingly includes mixed AMRs and AGVs that receive orders from a fleet manager. Even a correctly operating fleet application may deliver stale commands after delays or reconnects; a malformed order may contain a prohibited route, excessive speed or invalid sequence. A remote connection cannot itself establish whether local motion is permitted. An independent local policy boundary is useful because the robot need not blindly carry out an upstream instruction.

The prototype separates protocol parsing from native C policy decisions. A fixed local map, speed and freshness limits, battery and emergency-stop inputs gate each order. The lifecycle distinguishes INIT, READY, MOVING, HOLD, SAFE_STOP, FAULT, RECOVERING and OFFLINE. A separate decision communicates acceptance or the precise reason for refusal. Validated orders grant only an expiring simulated motion permission. Loss of communication revokes that permission, and reconnection alone does not restart motion.

A supervisor observes the synthetic robot subprocess and its heartbeats. A crash is distinguishable from a freeze: a frozen process can still have a PID while no longer producing heartbeat messages. The bounded restart policy permits two attempts per isolated session with backoff, checks the new process generation and stopped heartbeat, and refuses automatic resumption of an old order. A fault or exhausted budget remains visible. An event journal records decisions, previous and new states, reasons, policy version and process evidence. Reports and recorded replay are generated from those events; SHA-256 checks detect changes to the packaged evidence, not authenticity against an adversary.

QNX is the intended target because native IPC, pulses, monotonic timers and priority-aware execution are appropriate foundations for a future isolated edge component. Target-side source and build instructions are included, but they are not compiled or run. Linux timing is not QNX latency evidence. Hardware braking, independently validated localization, trajectory planning, real emergency-stop circuits, certified safety functions and full VDA5050/MQTT interoperability are out of scope.

## Technical architecture

```text
VDA5050-style fleet simulator
          |
     JSON adapter
          |
  Native C parser + policy
          |
  Lifecycle / motion permission
          |
  Isolated robot simulator
          ^
  Heartbeat + bounded supervisor
          |
  Event journal -> local dashboard -> JSON/JSONL/CSV/HTML + SHA-256
```

- Local Python host supervises and transports messages; native C evaluates safety policies.
- Deterministic local rules use bounded inputs and a synthetic route; no real robot is attached.
- Same-origin, loopback-only dashboard controls operate the actual simulation processes.
- QNX source-only preparation is separate from the verified Linux target.

## Commercial opportunity

Potential customers: AMR/AGV manufacturers, warehouse integrators, operators of mixed fleets and fleet-management companies. A free developer edition could demonstrate interface behavior. Paid robot-vendor/fleet adapters, integration services, evidence tooling and support could follow; future per-robot or per-site licensing is a hypothesis to validate with customers. No current customers, revenue, certification or production deployment are claimed.

## Judge review

Start at README.md. Run the automated tests and demo; inspect evidence/report.html and evidence/Dashboard-Recorded-Test.html, the latter a recorded replay rather than live execution. The timed demo script is in docs/demo-script.md. Verified Linux results are summarised in the root [README](../README.md) and recorded in `evidence/summary.json`, `evidence/tests.txt` and `evidence/performance.json`. Verify hashes from the evidence directory.

**Linux simulation evidence · Not safety-certified · QNX target verification pending · No physical hardware used.**
