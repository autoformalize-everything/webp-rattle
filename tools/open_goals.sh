#!/bin/sh
# tools/open_goals.sh LOG TARGETS..: builds the targets with -k and prints one line for each error and open goal.
# The whole output, with what is known at each goal, is in LOG.
log=$1; shift
COLS=100000 "$(dirname "$0")/b.sh" build -k "$@" > "$log" 2>&1
grep -E -A1 '^error|^    goal|^ERROR|^exit|^found' "$log" | grep -vE '^--|^ERROR: Build|^      ' | cut -c1-"${W:-260}"
