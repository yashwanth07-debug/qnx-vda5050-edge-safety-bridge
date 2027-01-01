# Safety state machine

The lifecycle describes the bridge/simulator's current safety condition. The decision describes how a particular command or safety event was handled. `state` retains the older compact PASS/REJECT/HOLD/SAFE_STOP compatibility representation; do not mistake this for the complete lifecycle stored as `safety_state`.

| Lifecycle | Intended interpretation | Motion permission |
|---|---|---|
| INIT | Engine and process prerequisites not established | None |
| READY | Healthy, stopped, can evaluate a fresh order | None until ACCEPT |
| MOVING | Simulated movement under a still-valid permission lease | Time-limited |
| HOLD | Command or recovery gate is waiting/stopped | None |
| SAFE_STOP | Safety condition failed; stop latched | None |
| FAULT | Process or other unrecovered fault | None |
| RECOVERING | Explicit recovery checks are underway | None |
| OFFLINE | Required process or connection is absent/unavailable | None |

## Native transition allowlist

The exact allowlist implemented in `qnx/state_machine.c` is below. Self-transitions are allowed; these edges are permitted by the state machine, not necessarily exercised by every scenario.

| From | Permitted other states |
|---|---|
| INIT | READY, OFFLINE, HOLD, FAULT, SAFE_STOP |
| READY | MOVING, HOLD, SAFE_STOP, OFFLINE, FAULT, RECOVERING |
| MOVING | HOLD, SAFE_STOP, FAULT |
| HOLD | RECOVERING, SAFE_STOP, FAULT, OFFLINE |
| SAFE_STOP | RECOVERING, FAULT |
| FAULT | RECOVERING, SAFE_STOP |
| RECOVERING | READY, HOLD, SAFE_STOP, FAULT |
| OFFLINE | READY, HOLD, SAFE_STOP, RECOVERING, FAULT |

An illegal native transition forces FAULT, clears the motion lease, and records INVALID_SAFETY_TRANSITION. Startup can reach READY after both healthy heartbeats; MOVING can only be entered by acceptance. The current scalar simulator may reach its target before the command lease expires; there is no automatic transition to READY just because it reaches the target. Permission expires or is revoked, then explicit stopped-state recovery is required. A failed recovery attempt records denial and retains its prior state. A successful request passes through RECOVERING to READY, still with zero permission.

A signal of connection restoration is not a movement authorization. Invalid direct transitions into MOVING must be rejected. ACTIVE/invalid orders cannot bypass the age, sequence, identity, zone, speed, action, battery, e-stop, robot-state or heartbeat checks. A rejection never clears an existing fault or grants a renewed movement lease. Conservative stop-on-reject while moving differs from a design that preserves earlier valid motion; the prototype favors fail-closed behavior. This is an intentional safety choice in the simulation.

## Decision vocabulary

- ACCEPT: a command passed its local checks at the recorded instant; legacy state PASS.
- REJECT: a command failed at least one required check; the event records why and denies unsafe permission.
- HOLD: waiting for valid readiness, explicit recovery, or a new command; no motion lease.
- SAFE_STOP: a safety health/fault condition caused permission to be revoked; the fault remains visible until explicitly cleared by verified recovery.

Reason-code events identify the policy that failed so an operator can investigate. Read the actual `previous_state`, `new_state`/lifecycle and decision in the JSONL when reviewing any specific run. Scenario G includes process identity/generation and restart evidence; a restart is not a recovery pass by itself.

## Safety boundaries

These transitions govern simulated software movement only. The current model provides no physical interlock, safety-rated actuator boundary, braking assurance, or independent safety certification. Operating system latency, scheduler, process isolation, clocks and IPC behavior must be measured and assessed on the actual licensed target before the design can be considered for a physical testbed.
