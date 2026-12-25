#!/bin/sh
# tools/b.sh [bazel verb and targets...]: runs Bazel, logs to runs_tmp/, prints only what matters.
# With WHO set, uses that person's own output base (see PORTING.md).
cd "$(dirname "$0")/.." || exit 2
mkdir -p runs_tmp
log=runs_tmp/b.${WHO:-main}.log
if [ -n "$WHO" ]; then
  verb=$1; shift
  bazel --output_base=/home/null/.cache/bazel/webp-$WHO "$verb" --symlink_prefix=.out-$WHO/ "$@" > "$log" 2>&1
else
  bazel "$@" > "$log" 2>&1
fi
status=$?
tr '\r' '\n' < "$log" | grep -vE '^\[|^$|^(INFO|Loading|Analyzing|Computing|Target|Use --)|^  bazel-bin|^  \.out-' | cut -c1-${COLS:-1500}
echo "exit $status"
