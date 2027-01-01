#!/bin/sh
# Optional future adapter: use only the licensed QNX guest you control.
# Set QNX_GUEST to an SSH host alias configured by you (including forwarded port).
set -eu
: "${QNX_GUEST:?Set QNX_GUEST to your authorized QNX guest SSH host alias}"
case "$QNX_GUEST" in ''|-*|*[!a-zA-Z0-9_.@-]*) echo "Invalid SSH host alias" >&2; exit 2;; esac
# Only validated simulator policy argument strings, not arbitrary shell input.
for part in "$@"; do case "$part" in ''|*[!a-zA-Z0-9_,.-]*) echo "Invalid policy argument" >&2; exit 2;; esac; done
exec ssh -T -o BatchMode=yes "$QNX_GUEST" /tmp/bridge-qnx "$@"
