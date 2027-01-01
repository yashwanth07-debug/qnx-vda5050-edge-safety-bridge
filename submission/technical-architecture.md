# Technical architecture

```text
                VDA5050-style fleet process
                            |
                 simulator/protocol.py
                            |
                    normalized lines
                            v
        native C parser / validation / policy
                            |
            lifecycle + motion authorization
                            v
                     robot adapter ---> isolated dummy robot
                            ^                     |
                            |      heartbeat      |
                  supervisor / watchdog <--------+
                            |
          event journal + scenario assertions
                            |
     loopback HTTP dashboard ---> JSON/JSONL/CSV/HTML + SHA-256
```

- `simulator/fleet_manager_simulator/fleet.py`: synthetic upstream fleet inputs; no external MQTT.
- `simulator/protocol.py`, `transport.py`, `robot_adapter.py`: bounded adapter/transport, translating a documented VDA5050 subset.
- `qnx/command_validator.c`, `safety_policy.c`, `safety_bridge.c`, `heartbeat.c`, `watchdog.c`, `state_machine.c`, `event_codes.c`: native parser, policies, transitions and reasons. `linux_main.c` is the verified Linux adapter.
- `simulator/supervisor.py`, `supervision.py`: host-side Python orchestration and owned process generation monitoring. Crash and freeze are observed differently. Timeout revokes permission; replacements verify stopped heartbeat; two restarts per session with 150/300 ms backoff. Old commands are not silently resumed.
- `qnx/qnx_main.c`: source-only future adapter with a local fixed-priority channel and 25 ms monotonic pulse; not compiled or run.
- `simulator/scenario_runner/run.py`: required A–G and supplemental H scenarios; observed event assertions determine success.
- `dashboard/server.py`, `index.html`: loopback-only fixed allowlist API and interactive UI; recorded replay is separate/read-only.
- `simulator/evidence.py`: evidence snapshot, summary, CSV, JSONL, HTML, verification.

The eight lifecycle states are INIT, READY, MOVING, HOLD, SAFE_STOP, FAULT, RECOVERING and OFFLINE. ACCEPT, REJECT, HOLD and SAFE_STOP are decision labels, distinct from lifecycle state. Local bounded order history, speed, freshness, health and permitted route constraints gate movement. Recovery must check the new stopped heartbeat/health before issuing a fresh order.

Related primary design material: [architecture](../docs/architecture.md), [state machine](../docs/safety-state-machine.md), [VDA5050 support](../docs/vda5050-support.md), [QNX target design](../docs/qnx-design.md), [security](../SECURITY.md). This documentation is not proof of QNX runtime or field safety.
