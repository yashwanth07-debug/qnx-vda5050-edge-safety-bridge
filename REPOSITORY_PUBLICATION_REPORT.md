# Repository publication report

**Project:** QNX VDA5050 Edge Safety Bridge
**Report date:** 2027-01-01 (UTC)
**Prepared by:** automated preparation run for the repository owner

---

## 1. Publication summary

| Item | Value |
|---|---|
| GitHub URL | https://github.com/yashwanth07-debug/qnx-vda5050-edge-safety-bridge |
| Visibility | **Public** |
| Default branch | `main` |
| Project content commit | `e57c28a9cfa66a89cfe6b0192dd45bca70d91ddf` — `Add professional documentation and project visuals` |
| Repository tip | `main` at the commit that added this report, `scripts/check-links.py`, `scripts/secret-scan.py` and the regenerated `FILE_MANIFEST.txt`. A commit cannot contain its own SHA: run `git log -1 --format=%H` on `main` to read the exact tip hash |
| Commits on `main` | 7 (GitHub's initial licence commit, four project commits, the publication-report commit, and the demonstration-video commit) |
| Files tracked | **149** (see the live file count with `git ls-files | wc -l`) |
| Repository size | ≈ 24 MiB working tree, ≈ 30 MiB `.git` after the demonstration video was added |
| License | **MIT** (`LICENSE` at root; detected by GitHub as "MIT license") |
| Description | `A Linux-verified, QNX-targeted safety bridge for VDA5050-style robot commands, fault detection, controlled recovery, and reproducible evidence.` |
| Topics | `qnx`, `qnx-8`, `vda5050`, `robotics`, `amr`, `agv`, `warehouse-robots`, `robot-safety`, `fault-tolerance`, `safety-engineering`, `real-time-systems`, `c`, `python`, `simulation` |
| Issues | Enabled |
| Wiki / Projects | Disabled |
| Homepage | Not set |
| GitHub Pages (demo video) | <https://yashwanth07-debug.github.io/qnx-vda5050-edge-safety-bridge/> — workflow build, `video/mp4` streaming |
| Releases | None published |

Commit series on `main`:

| SHA | Subject |
|---|---|
| `be7e81a` | `Initial commit` (LICENSE created by GitHub at repository creation) |
| `9f0f2bb` | `Initial QNX VDA5050 Edge Safety Bridge source` |
| `3b7998a` | `Add reproducible Linux verification and evidence` |
| `5919755` | `Add QNX target integration preparation` |
| `e57c28a` | `Add professional documentation and project visuals` |
| `93458c2` | `Add repository publication report and verification helpers` |
| `0e07737` | `Add demonstration video with a browser player page` |

No historical dates were fabricated: all commits carry the real creation time,
and the original generated-evidence timestamps inside `evidence/` are kept as
recorded.

---

## 2. Clean-clone verification (logged out)

The repository was cloned anonymously from the public URL (no credentials) into
a fresh directory and the exact commands required by the task were run there.

### 2.1 Build

```console
$ make -C qnx bridge-linux
make: Entering directory '<clone>/qnx'
cc -std=c11 -O2 -Wall -Wextra -Werror -o bridge-linux linux_main.c safety_bridge.c command_validator.c safety_policy.c heartbeat.c watchdog.c state_machine.c event_codes.c
make: Leaving directory '<clone>/qnx'
```

Result: **pass** (clean compile, `-Wall -Wextra -Werror`).

### 2.2 Automated tests

```console
$ ./scripts/test.sh
...
----------------------------------------------------------------------
Ran 94 tests in 33.691s

OK
```

Result: **94/94 passed**, exit code 0.

### 2.3 One-shot demo

```console
$ ./scripts/demo.sh --once --port 0 --evidence-dir /tmp/edge-review-evidence
Dashboard: http://127.0.0.1:37611
PASS A: ORDER_ACCEPTED, telemetry
PASS B: UNSAFE_SPEED, telemetry
PASS C: RESTRICTED_ZONE
PASS D: LATE_COMMAND
PASS E: FLEET_TIMEOUT, telemetry
PASS F: RECOVERY_REQUIRED, RECOVERY_CHECKING, RECOVERY_VALIDATED_FRESH_ORDER_REQUIRED, ORDER_ACCEPTED, telemetry
PASS G: ROBOT_PROCESS_EXIT, INJECTED_PROCESS_CRASH, telemetry, RESTART_HEARTBEAT_VERIFIED
PASS H (supplemental): actual process freeze, heartbeat timeout, bounded verified restart
SCENARIOS 7/7 PASSED
Evidence and SHA-256 manifest: edge-review-evidence/report.html
```

Result: **7/7 required scenarios passed + supplemental H passed**, exit code 0.
Generated evidence in `/tmp/edge-review-evidence`: `events.jsonl`, `events.csv`,
`summary.json`, `scenario-results.json`, `report.html`,
`Dashboard-Recorded-Test.html`, `manifest.sha256`. Verified with
`./scripts/generate-report.sh /tmp/edge-review-evidence --verify` →
"Evidence manifest and JSON/CSV/HTML content verified."

### 2.4 Dashboard command

```console
$ ./scripts/demo.sh --serve --interactive --start-delay 2 --pause .25 --evidence-dir /tmp/dash-evidence
...
SCENARIOS 7/7 PASSED
Dashboard remains available on localhost; Ctrl+C stops it.

$ curl -o /dev/null -w "%{http_code}" http://127.0.0.1:8080/
200
```

`GET /api/state` returned a live snapshot with `"accept_controls": true`
(interactive mode) at `http://127.0.0.1:8080`. The dashboard is loopback-only
and is not a public hosted demo. The server was stopped after the check.

### 2.5 Additional checks from the clean clone

| Check | Result |
|---|---|
| `node tests/dashboard-ui-test.cjs` | `PASS recorded dashboard: final SAFE_STOP; all 7 scenario badges; replay PASS and REJECT.` |
| `node tests/dashboard-full-replay-test.cjs` | `PASS actual recorded evidence: A–G + supplemental H replay, native lifecycle/outcomes/reasons, distinct crash/freeze, timeline, 8 counters, restart verification, all 10 controls disabled offline.` |
| `python3 tests/check_live_demo.py` | `PASS real CLI + local HTTP dashboard: observed ['HOLD', 'PASS', 'REJECT', 'SAFE_STOP']; final SAFE_STOP; 7 required scenario results + H freeze` |
| `./scripts/generate-report.sh evidence --verify` | `Evidence manifest and JSON/CSV/HTML content verified.` |
| `./scripts/generate-report.sh evidence-short --short --verify` | `Evidence manifest and JSON/CSV/HTML content verified.` |
| `(cd evidence && sha256sum -c manifest.sha256)` | `events.csv: OK`, `events.jsonl: OK`, `report.html: OK`, `scenario-results.json: OK`, `summary.json: OK` |
| `FILE_MANIFEST.txt` self-check | 137 entries, 0 mismatches |
| `git ls-files` | 138 files |

### 2.6 Logged-out / rendered view

The public repository page was fetched anonymously (HTTP 200) and rendered in a
headless browser while signed out. The description, topics, MIT licence badge,
Security policy link and the README status warning all rendered; all five README
images loaded (`complete: true`, natural size 1400×890 and 1600×1000). Raw image
URLs returned HTTP 200.

### 2.7 Environment used for this verification

```text
Linux 6.1.190+ x86_64 (Debian-based container)
gcc (Debian 14.2.0-19) 14.2.0
GNU Make 4.4.1
Python 3.13.18
Node.js v20.20.2
```

The repository's recorded evidence files were produced on a different Linux host
(see `submission-evidence/environment.txt`); both are Linux. No QNX toolchain
existed in either environment.

---

## 2.8 Demonstration video

| Item | Value |
|---|---|
| Source upload | 1920×1080, H.264 High + AAC stereo 48 kHz, 158.11 s (2:38), 15.5 MB |
| Committed copies | `docs/media/edge-safety-bridge-demo-1080p.mp4` (original) and `docs/media/edge-safety-bridge-demo-720p.mp4` (web-optimised: 1280×720, CRF 30, 96 kb/s AAC, `faststart`, 7.2 MB) |
| Player page | `docs/media/demo.html`, self-contained HTML5 `<video>` with poster and scope warning |
| Poster | `docs/media/poster.jpg` (frame at 1.5 s; also the README preview image) |
| README | New "Demonstration video" section plus a top-of-page link |
| Hosted copy | <https://yashwanth07-debug.github.io/qnx-vda5050-edge-safety-bridge/> via `.github/workflows/pages.yml` (Pages API `build_type: workflow`) |

Playback verified in a headless browser:

| Test | Result |
|---|---|
| Local player page (`file://…/docs/media/demo.html`) | `duration 158.11`, 1280×720, `readyState 4`; playback advanced to 3.9 s |
| Flat GitHub Pages layout (`/tmp/pages-sim/`) | 1280×720, `readyState 4`; seek to 60 s and playback advanced to 63.0 s |
| Hosted Pages URL, signed out | HTTP 200, `content-type: video/mp4`, `accept-ranges: bytes`; playback advanced to 5.9 s, no console errors |
| Workflow run | `Publish demonstration video page to GitHub Pages` — completed successfully |

GitHub rendering constraints confirmed empirically while choosing the approach:

- GitHub strips `<video>` tags from Markdown (the rendered README contains no `<video>` element).
- Repository `.mp4` files are served as `application/octet-stream` and the blob
  page shows "we can't show files that are this big right now" for 15.5 MB,
  7.2 MB, 4.0 MB and 3.9 MB files, and no inline player even for a 290 KB clip.
- Therefore the playable path is the HTML player page (local clone) and the
  GitHub Pages copy (hosted, correct `video/mp4` MIME type). The README poster
  image links to the player page.

Content check: the video is a narrated walkthrough of the recorded Linux
simulator evidence (94/94 tests, 7/7 scenarios, 145 events, peak sampled RSS
58.1 MiB as stored in `evidence/performance.json`) and states explicitly that
QNX 8.0 compilation and runtime execution were not completed. It is Linux
evidence footage, not QNX footage; no QNX result is implied.

---

## 3. Secret-scan output

Scan run over the public clone with the repository helper:

```console
$ python3 scripts/secret-scan.py
{
 "files_scanned": 138,
 "matches": []
}
```

Pattern classes checked: GitHub tokens (`ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`,
`github_pat_`), AWS access key id and secret, OpenAI-style `sk-` keys, Google
API keys, Slack tokens, private-key blocks, `password = "..."` assignments,
literal bearer tokens, JWTs, `.env` files, personal email addresses, and
Devpost account/management URLs. Also verified: no `.env*`, `*.pem`, `*.key` or
`id_rsa*` files; no absolute personal paths outside the generic `$HOME/qnx*`
search-location labels in `submission-evidence/qnx-preflight.json`; no e-mail
addresses anywhere.

The repository's own recorded heuristic scan
(`submission-evidence/secret-scan.json`) also reports `"matches": []`.

---

## 4. Link-check output

```console
$ python3 scripts/check-links.py .
markdown files: 24, local links checked: 57, external links: 11
all local links and images resolve
```

External links were checked by HTTP request: VDA5050 specification pages,
QNX developer pages and the QNX Everywhere/evaluation pages returned HTTP 200.
The three `qnx.devpost.com` pages returned HTTP 403 to an automated client
(bot protection) but were successfully retrieved through the browser-tier fetch
during this task; they are included only in `submission/` as event reference
links and are not needed to build, run or test the project. No absolute paths
are required; the build and demo need no Internet connection.

---

## 5. Image list

All images live in `docs/images/`:

| File | Type | Notes |
|---|---|---|
| `architecture-overview.png` | Illustrative concept visual | Labelled in-image and in the README as illustrative, not runtime evidence |
| `command-validation-flow.png` | Illustrative concept visual | Labelled as illustrative, not runtime evidence |
| `fault-recovery-flow.png` | Illustrative concept visual | Labelled as illustrative; notes that 94/94 tests and 7/7 scenarios are Linux results, not QNX results |
| `dashboard-concept.png` | Illustrative concept visual | Labelled as illustrative; points to the real screenshots |
| `dashboard-live-accept.png` | **Real screenshot** | Local dashboard, `ACCEPT` / `MOVING`, interactive mode |
| `dashboard-live-reject.png` | **Real screenshot** | Local dashboard, `REJECT` / `UNSAFE_SPEED` |
| `dashboard-live-fault.png` | **Real screenshot** | Local dashboard, `SAFE_STOP` after `ROBOT_PROCESS_EXIT` |
| `dashboard-recorded-replay.png` | **Real screenshot** | `evidence/Dashboard-Recorded-Test.html` recorded replay view |

The four generated visuals were renamed to the required names and each carries a
permanent banner: "ILLUSTRATIVE CONCEPT VISUAL — NOT RUNTIME EVIDENCE", plus a
specific sentence correcting any unsupported implication (no QNX runtime, no
physical robot, no MQTT transport, and the 94/94 + 7/7 figures are Linux
simulator results). The four screenshots were captured from the actual running
dashboard in a headless Chromium session during this task.

---

## 6. Excluded files and content

Removed from the publishable tree (kept outside the repository for reference):

| Item | Reason |
|---|---|
| `FINAL_REPORT.md` | Internal release note written for the earlier packaging run; superseded by the root README and `evidence/` |
| `docs/changes.txt` | Internal file-by-file diff against a private earlier archive |
| `docs/finalization-changes.md` | Internal change log for an earlier presentation pass |
| `SUBMISSION_FILE_MANIFEST.sha256` | Manifest of an internal submission bundle |
| `submission-evidence/prior-audit-verification.json` | Referenced private forensic audit inputs and an internal archive hash |

Sanitised rather than removed:

- Private workspace paths (`/workspace/scratch/...`, `/opt/codex/...`) in eight
  `submission-evidence/` files were replaced with `<project>`,
  `<fresh-evidence>` or the plain tool name.
- Internal-audit wording in `submission/` (`NOT FOUND`, "forensic audit",
  "owner approval", "connector whoami", management URLs, personal-account
  details) was rewritten into neutral status statements.
- `submission/project-links.md` and `submission/requirements-checklist.md` were
  rewritten; they no longer reference private audit records.
- `evidence/host-audit.txt` is retained: it is generic host tool availability
  output (compiler, make, python, node, qemu, qcc absence) with no personal
  path, host name or credential.
- `scripts/package-release.py` was updated (it previously expected the removed
  `FINAL_REPORT.md`) and `scripts/update-manifest.py` was added.

Not published at all: API keys, passwords, tokens, cookies, private keys, `.env`
files, browser sessions, Devpost account details, personal credentials,
temporary caches, build outputs and private workspace paths. No forensic audit
file is included.

---

## 7. QNX verification status

**QNX 8.0 compilation and runtime execution were not verified.**

- What exists: a separate QNX-oriented C adapter `qnx/qnx_main.c`
  (`ChannelCreate`, `ConnectAttach`, `MsgSend`/`MsgReceive`/`MsgReply`, a
  `CLOCK_MONOTONIC` 25 ms `timer_create`/`SIGEV_PULSE` pulse), a conditional
  `qcc` target in `qnx/Makefile`, an optional guest smoke-check script, and
  QNX target design/integration documentation.
- What is absent: QNX SDP, `qcc`, an authorised target image, QEMU, `/dev/kvm`,
  any QNX binary, boot log, runtime log, native timing or QNX performance
  measurement. See `submission-evidence/qnx-preflight.json`
  (`qnx_compilation_executed: false`, `qnx_runtime_executed: false`).
- Consequence: all verified numbers in this repository are Linux/simulator
  results. Linux timing and process behaviour are never described as QNX
  results, and no QNX real-time guarantee is implied.

---

## 8. Exact limitations

- Simulation only: the project controls a numeric robot simulator. No physical
  robot, actuator, brake interface, real collision avoidance or hardware
  emergency-stop circuit exists.
- Not safety-certified. No SIL/PL, ISO 26262 or IEC 61508 assessment; no
  certified emergency stopping; no real-time guarantee.
- Not full VDA5050 compliance. Only a documented subset of order fields is
  parsed; there is no schema conformance claim and no independent
  interoperability validation. No MQTT transport or broker integration.
- QNX relationship is source-level preparation only. No QNX runtime,
  compilation, boot or performance result is claimed, and QNX eligibility for
  any event is unproven.
- No production readiness, field readiness, customers, revenue or deployment.
- Order history caps at 256 identifiers with no eviction; order updates are
  unsupported; only a fixed map and a limited action subset are handled.
- Replay/order tracking is in-memory, not durable cryptographic anti-replay
  protection.
- Evidence SHA-256 manifests detect accidental change; they are not signatures
  and cannot prove authorship against an attacker with write access.
- The dashboard is loopback-only (`http://127.0.0.1:8080`) with a fixed action
  allowlist, a same-origin CSRF token, a 512-byte POST limit and a five-actions
  per-second cap. It is not production authentication and must not be exposed.
- One earlier verification run reported 93/94 because a single unknown-action
  event check timed out; the cause was not reproduced and later runs returned
  94/94. Current successful runs do not prove the flake cannot recur
  (recorded in `submission/testing-evidence.md`).
- Measured memory is a sampled sum of resident pages across the benchmark
  process tree (shared pages may be double-counted, brief peaks may be missed).
  The observed ≈ 40.55 MiB peak is a Linux measurement, not a QNX figure.

---

## 9. Devpost status

**No Devpost submission was made.** Nothing was submitted, drafted, updated or
re-uploaded on Devpost from this work, no submission receipt or identifier
exists, no category was selected and no team member was recorded. The QNX Global
Hackathon submission period closed on 2026-12-15 14:00 ET; the official rules
state late submissions are not accepted, and no organiser exception has been
granted. Publishing this GitHub repository is not a Devpost submission and is
not claimed as one. No public video exists; the recording plan in
`submission/demo-script-under-3-minutes.md` describes Linux evidence footage,
not QNX footage.

---

## 10. Files added or changed for publication

| Path | Change |
|---|---|
| `README.md` | Rewritten in the required section order with the exact status warning |
| `LICENSE` | Kept MIT; copyright line normalised to "QNX VDA5050 Edge Safety Bridge contributors" |
| `SECURITY.md` | Retained |
| `.gitignore` | Expanded for caches, build outputs and local environments |
| `docs/images/*` | Four generated visuals labelled illustrative; four real screenshots added |
| `docs/qnx-design.md`, `docs/submission.md` | Removed references to the internal report; neutralised internal wording |
| `submission/*` | Rewritten or neutralised internal-audit wording; description draft updated |
| `submission-evidence/*` | Private workspace paths sanitised; preflight status wording neutralised |
| `scripts/package-release.py` | Updated to package the current tree; no longer expects the internal report |
| `scripts/update-manifest.py` | New helper to rebuild `FILE_MANIFEST.txt` |
| `FILE_MANIFEST.txt` | Regenerated: 137 entries, all verified |
| `scripts/check-links.py` | New helper: verifies local Markdown links, images and anchors |
| `scripts/secret-scan.py` | New helper: heuristic credential and private-path scan |
| `REPOSITORY_PUBLICATION_REPORT.md` | This report |

No source file, test, configuration, native C file or recorded evidence artefact
was modified.
