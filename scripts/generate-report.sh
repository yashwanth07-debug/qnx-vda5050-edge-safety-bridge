#!/bin/sh
# Generate locally from persisted Linux simulation evidence.
set -eu
cd "$(dirname "$0")/.."
exec python3 -m simulator.evidence "$@"
