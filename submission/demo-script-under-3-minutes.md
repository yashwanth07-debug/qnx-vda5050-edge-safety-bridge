# 2:57 demonstration recording plan — QNX VDA5050 Edge Safety Bridge

**A local deterministic safety boundary for autonomous warehouse robots. It validates fleet commands, blocks unsafe or stale actions, detects process failure, and forces a controlled safe state during communication or robot faults.**

## Setup before recording

Run `./scripts/test.sh`, then `./scripts/demo.sh --serve --interactive --start-delay 2 --pause .25 --evidence-dir /tmp/edge-demo-recording` to preserve bundled historical evidence. Open http://127.0.0.1:8080 on the same Linux host. After the automatic scenarios finish, click **Reset Session** and wait for healthy status before starting. Use the generated evidence report and recorded replay for the original automated run. For live manual actions, export a new snapshot from the dashboard; do not label the recorded run as the manual session. The default simulator times out rapidly; wait for observed state rather than narrating a result in advance, and use **Recover Robot** or **Reset Session** where needed before injecting a fresh order. Do not expose the local port externally. For an offline presentation, use the saved HTML replay and clearly label it recorded Linux evidence.

Keep on screen throughout: **Linux simulation evidence · QNX target verification pending · Not safety-certified · No physical hardware used.**

| Time | Actual action / screen | Narration |
|---|---|---|
| 0:00–0:15 | Dashboard title, status disclaimer | “Warehouse robots need local checks when fleet orders are late, unsafe or disconnected. This prototype puts a deterministic boundary between command and simulated motion.” |
| 0:15–0:35 | Reset Session; wait for healthy READY; show robot mode, heartbeat, watchdog | “The fleet sends VDA5050-style commands. A native C engine checks local policy. Separate simulator processes provide telemetry.” |
| 0:35–0:50 | Valid Order; highlight acceptance and motion telemetry | “A fresh allowed order receives time-limited movement permission. The simulator moves; permission can expire.” |
| 0:50–1:05 | Unsafe Speed; wait for stop, Recover Robot to READY, Restricted Zone; show separate rejection codes | “Excessive speed and a forbidden route are rejected. Each refusal records the reason.” |
| 1:05–1:20 | Recover Robot to READY; Late Command; show expired-order reason | “A stale order is rejected; network delay cannot grant new movement permission.” |
| 1:20–1:40 | Recover Robot to READY; Valid Order, then Disconnect Fleet; wait for SAFE_STOP | “When the fleet heartbeat expires, the local engine revokes permission and enters safe stop.” |
| 1:40–2:00 | Reconnect Fleet; Recover Robot; wait for READY; then optional Valid Order | “Reconnection alone cannot restart movement. Recovery verifies health and the stopped state. Motion requires a fresh validated command.” |
| 2:00–2:20 | If needed recover to READY and send Valid Order; Crash Robot; show process exit, restart and new heartbeat | “A process crash is recorded. The supervisor restarts only inside the bounded policy, and verifies a stopped heartbeat.” |
| 2:20–2:40 | Recover Robot after verified replacement; send Valid Order, Freeze Robot; show missed heartbeat, SAFE_STOP, restart count | “A freeze leaves a process alive but silent. The heartbeat timeout triggers safe stop. Two restarts per session, with backoff, prevent endless recovery attempts. Old motion is not resumed.” |
| 2:40–2:57 | Generated report, recorded replay, test terminal and manifest | “These logs document actual Linux simulation runs. The checksum detects evidence changes. QNX is the intended target, but compilation and execution remain pending. This is not safety-certified.” |

Stop by 2:57. Show current evidence rather than scripted values. If an action fails or cannot be verified, show it as such. No fabricated screenshots or claims of QNX runtime, physical safety or certification.

**Public demo video: not yet available.** This is a recording plan, not a published video. Record the real running Linux simulation and actual terminal/evidence, use original narration, and stop at 2:57. Any recording is Linux evidence footage, not QNX footage. Do not create synthetic QNX runtime output.
