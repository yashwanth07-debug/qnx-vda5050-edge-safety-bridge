# Evidence format and export

**Linux development simulation only. No physical hardware and no functional-safety certification.
QNX verification is pending; QNX SDP was not available in this environment.**

The host writes one UTF-8 JSON object per newline to the event journal. Every event has the following required metadata; keys that do not apply are present with a JSON null value.

| Field | Meaning |
|---|---|
| event_id | Unique identifier within this run |
| timestamp | UTC ISO-8601 wall-clock timestamp |
| monotonic_sequence | Contiguous one-based journal sequence; authoritative event ordering |
| event_type | Event category |
| robot_id | Simulator robot identity |
| order_id | Related order identity, or null |
| previous_state | Previous safety state, or null |
| new_state | Resulting safety state, or null |
| decision | ACCEPT, REJECT, HOLD, SAFE_STOP, or null when not applicable |
| reason_code | Stable observed reason code, or null |
| policy_version | Local policy identifier |
| pid | Applicable process ID, or null |
| build_identifier | Identifier of the bridge build |
| source_component | Producer of the event |
| command_age_ms | Observed command age in ms, or null |
| index, source, event, elapsed_ms | Compatibility aliases and monotonic supervisor observation time |
| Additional fields | Native bridge event data, telemetry, process generation, scenario labels, message details |

The scenario runner writes `scenario-results.json` with required scenario letters A–G, a claimed boolean pass/fail, and the event sequence numbers supporting the result. Supplemental H (when requested) is flagged `supplemental:true`; it verifies a real injected freeze, native heartbeat timeout and stopped state, supervisor unresponsiveness detection, a higher-generation restart, stopped telemetry and a verified restart. H is counted separately, never as an eighth required scenario. The exporter independently reads those actual events and checks required native reasons and telemetry. Examples: a valid order requires native acceptance followed by moving telemetry, fleet disconnect requires native SAFE_STOP plus later zero-speed telemetry, and robot restart requires a higher generation plus its stopped telemetry. Recovery requires denial while latched, verified recovery and only then a new accepted order with moving telemetry. Scenario markers bound event references when present. Invalid JSON, incomplete logs, missing schema fields, non-contiguous IDs, duplicate scenario IDs, mismatched claimed outcomes, and invalid references are errors. Unreferenced events are still visible in the journal.

## Export and verify

From the project root:

```sh
./scripts/generate-report.sh                         # evidence/; require all A–G
./scripts/generate-report.sh ./evidence --short      # explicitly permitted subset
./scripts/generate-report.sh ./evidence --verify     # check manifest and recompute all report formats
./scripts/generate-report.sh ./short-evidence --short --verify # verify a short subset
```

The generated files are:

- `summary.json`: counts derived from stored events and scenario checks.
- `events.csv`: flattened event metadata for spreadsheet review; dangerous formula-leading strings prefixed with an apostrophe.
- `report.html`: standalone responsive evidence report, escaped event text, no external content or scripts.
- `manifest.sha256`: SHA-256 hashes of events.jsonl, scenario-results.json, summary.json, events.csv and report.html.

The outputs are deterministic for identical input bytes; no generation timestamp or absolute machine path is added. Run-specific timestamps, PIDs and IDs differ for separate actual executions. Checksums detect accidental modifications; they are neither signatures nor proof of authenticity against an attacker with write access. The --verify option also independently reconstructs and cross-checks JSON counts, CSV rows and HTML content from the persisted input evidence; it detects inconsistent reports even when an unsigned manifest was rewritten. A live interactive session may continue changing its journal; finish the demo/snapshot before generating a persistent integrity manifest.

The report's held, safe-stop, accepted and rejected counts are explicit decision events, not repeated heartbeats; failed recovery includes exhausted restart policy events. Human reason and policy rule are retained alongside reason codes in the CSV and report. A report with a failed verified required or supplemental scenario exits non-zero; inconsistent or missing evidence exits with code 2. The exporter is intentionally offline. It caps input size and validates types before rendering.

## Performance

```sh
python3 scripts/performance.py --runs 3
```

This uses separate temporary logs and real subprocesses, times startup through healthy heartbeats, dashboard bind through HTTP response, order request through observed decision, and command receipt-to-decision logs. It also measures independent run duration/log size, repeats each scenario and checks result signatures, times the automated suite, samples summed process-tree RSS at 20 ms, and reports project apparent/allocated bytes. Results go to `evidence/performance.json`. RSS samples double-count shared pages and can miss transient peaks; all timing is Linux development-machine timing, not a QNX real-time guarantee.
