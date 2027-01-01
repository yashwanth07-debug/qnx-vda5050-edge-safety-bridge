#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
make -C qnx
python3 -m unittest discover -s tests -v
