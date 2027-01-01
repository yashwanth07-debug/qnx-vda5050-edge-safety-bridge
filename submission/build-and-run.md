# Build and reproduce

## Linux (verified target)

Prerequisites: compatible C11 compiler (e.g. GCC), GNU Make, Python 3 and Node.js for optional JavaScript tests. Use a writable directory. No Internet, SDK, broker, database or credentials needed.

```sh
# From the project root:
make -C qnx bridge-linux
./scripts/test.sh
# Keep existing archived evidence unchanged:
work=$(mktemp -d)
./scripts/demo.sh --once --port 0 --evidence-dir "$work/evidence"
./scripts/generate-report.sh "$work/evidence" --verify
python3 tests/check_live_demo.py
node tests/dashboard-ui-test.cjs
node tests/dashboard-full-replay-test.cjs
python3 scripts/performance.py --runs 3 --skip-tests --output "$work/performance.json"
```

For manual controls:
```sh
./scripts/demo.sh --serve --interactive --start-delay 2 --pause .25 --evidence-dir "$work/interactive"
# On the SAME host only, open http://127.0.0.1:8080 ; Ctrl+C exits.
```
Use a spare port via `--port 0` if 8080 is occupied. Never use public tunnels or attach physical actuators. For offline recorded playback open `evidence/Dashboard-Recorded-Test.html`. Verify bundled evidence with `./scripts/generate-report.sh evidence --verify` and `./scripts/generate-report.sh evidence-short --short --verify`.

Tests use synthetic inputs, loopback HTTP and owned subprocesses. Node replay harness uses a DOM test double, not graphical browser validation. Read [README](../README.md), [test plan](../docs/test-plan.md) and [testing evidence](testing-evidence.md) for details. `FILE_MANIFEST.txt` at the repository root lists SHA-256 hashes for every committed file; regenerate it with `python3 scripts/update-manifest.py` if you change files.

## QNX 8.0 (BLOCKED; future authorized workflow, not executed)

Obtain official licensed SDP/target image using the appropriate QNX entitlement and supported host. Follow [QNX integration](../docs/qnx-integration.md); example, only after actual installation:
```sh
. "$HOME/qnx800/qnxsdp-env.sh"
qcc -V
make -C qnx bridge-qnx QCC=qcc QNX_VARIANT=gcc_ntox86_64
file qnx/bridge-qnx
```
Record exact installed variant/version, output, hash and actual target console/runtime logs. Use an authorized QNX 8.0 image or device and its documented boot and network parameters; no guessed QEMU invocation. Linux success must never be relabelled QNX success. See [QNX evidence](qnx-evidence.md).
