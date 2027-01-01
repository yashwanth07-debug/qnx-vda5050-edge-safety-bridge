#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
make -C qnx
if [ "$#" -eq 0 ]; then
  exec python3 -m simulator.scenario_runner.run --short --serve --interactive --start-delay 2 --pause .25 --evidence-dir evidence-short
fi
exec python3 -m simulator.scenario_runner.run --short --evidence-dir evidence-short "$@"
