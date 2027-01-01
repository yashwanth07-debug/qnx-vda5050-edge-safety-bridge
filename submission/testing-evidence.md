# Verified Linux evidence — 2026-12-30

## Historical records retained

- Earlier packaged build (2026-12-26): 94/94 automated tests and an isolated release rerun of 33.504 s. Its recorded HTML/JSON/CSV/JSONL evidence files are retained in `../evidence/`.
- One earlier unchanged run reported 93/94 because a single unknown-action event check timed out; a focused rerun passed and the next full run returned 94/94 (50.613 test s). The cause was not reproduced. Current successful runs do not prove that the flake cannot recur.

## Fresh isolated verification

The released source was extracted into a separate directory, its paths and file types were checked, its recorded SHA-256 manifest was verified, and a disposable clone was rebuilt from scratch.

| Verification | Observed result |
|---|---|
| `./scripts/test.sh` | 94/94 PASS, 37.063 s unittest, 39.289 s observed wall; exit 0; completed 2026-12-30T01:24:35.871860Z (06:54:35.871860 IST) |
| `./scripts/demo.sh --once --port 0 --evidence-dir <fresh>` | 7/7 A–G PASS + H supplemental PASS; wall 4.187 s; exit 0 |
| A | Valid order ACCEPT, simulated telemetry |
| B | Unsafe speed REJECT, no unsafe speed telemetry |
| C | Restricted zone REJECT |
| D | Late command REJECT |
| E | Fleet timeout / SAFE_STOP, zero-speed telemetry |
| F | Explicit safe recovery, fresh-order requirement, ACCEPT on fresh order |
| G | Injected simulator process crash and process exit, restart/healthy new generation verified |
| H | Actual owned-process freeze, missed heartbeat timeout, bounded verified restart |
| Linux live dashboard | Real CLI + local HTTP PASS; HOLD/PASS/REJECT/SAFE_STOP observed; final SAFE_STOP, required A–G + H; wall 6.075 s |
| Controls | All ten simulated actions exercised through native HTTP integration in 94-test suite |
| Crash/freeze/restart | Two restart budget, 150/300 ms backoff; repeated crash and repeated freeze exhaustion; stopped newer heartbeat and fresh order required; explicit reset creates new isolated session budget |
| Lifecycle | All 64 native state pairs checked, fail-closed behavior test PASS |
| Node replay | Both bundled UI and full recorded-evidence checks PASS; fresh replay full check also PASS (A–G+H, native outcomes/reasons, crash/freeze distinction, timeline, 8 counters, restart proof, all 10 controls disabled offline) |
| JSON/JSONL/CSV/HTML exports | Bundled canonical & short and fresh manifests + content verified; exit 0 |
| Recorded canonical fresh demo | 8 orders, 4 accepted/4 rejected, 5 held, 5 recoveries, 2 restarts, 4 safe stops, 0 failed recoveries; final FAULT on fault/closure sequence; live dashboard's distinct run final SAFE_STOP |
| Repeated benchmark | 3 independent runs, 7 required + H each; matching decision signatures (not byte-identical logs), wall 4,017.907 / 4,023.207 / 4,108.183 ms |
| Memory | Sampled process-tree RSS peak 41,528 KiB (40.55 MiB); max individual child 25,472 KiB, 20 ms sample interval, 564 samples |
| Additional timing | median startup to first healthy heartbeat 55.136 ms; dashboard readiness 7.824 ms; valid order accept observed 21.361 ms; Linux host timings, not QNX real-time proof |

All raw command output and timestamps are under `../submission-evidence/`. Fresh recorded evidence includes `fresh-evidence/events.jsonl`, `events.csv`, `summary.json`, `scenario-results.json`, `report.html`, `manifest.sha256`, and `Dashboard-Recorded-Test.html`. The final submission ZIP has its own separate extraction-validation report provided alongside it; no self-referential hash claim is made.

Performance RSS is a sampled sum of resident memory of benchmark parent and descendants; shared pages may be double counted and short peaks missed. Individual-child peak is not aggregate. Node checks use a DOM double, not visual browser QA. The dashboard is local only; no public runtime or hardware connection. No QNX compilation, execution, hardware, MQTT or independent safety certification occurred.
