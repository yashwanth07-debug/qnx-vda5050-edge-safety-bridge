#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
make -C qnx
# Default: live local dashboard + manual controls after all seven scenarios.
# --once validates local HTTP and exits, suitable for CI and extraction tests.
if [ "$#" -eq 0 ]; then
  exec python3 -m simulator.scenario_runner.run --serve --interactive --start-delay 2 --pause .25
fi
exec python3 -m simulator.scenario_runner.run "$@"
