#!/bin/bash
# Compares tools/ref_decode (libwebp) and the port's webp_cli on one file, in the modes given.
# Prints one line per mode: "<result> <mode> <file> [detail]", where <result> is
#   SAME     both wrote the same bytes
#   DIFF     the bytes differ (detail: the first line of each output)
#   ABORT    webp_cli exited with a nonzero status or was killed (detail: the status; 132 is a
#            Rattle panic)
#   TIMEOUT  webp_cli ran for more than $WEBP_TEST_TIMEOUT seconds (default 120)
#   REFFAIL  ref_decode itself exited with a nonzero status or timed out
#   SKIP     ref_decode's `info` reports more than 2^24 pixels (still and anim are skipped for
#            both programs: one canvas would take over 64 MB)
# Both programs write to a pipe and only the SHA-256 is kept, so that an animation with many
# large frames needs no disk. The first lines are fetched by a second run, for a DIFF only.
#
# The extra mode `demux` compares `webp_cli demux` with runs_tmp/ref_demux (tools/ref_demux.c,
# built by tools/build_ref_extra.sh), which takes no mode.
#
#   test_one.sh CLI REF "MODES" FILE
cli=$1
ref=$2
modes=$3
f=$4
limit=${WEBP_TEST_TIMEOUT:-120}
ref_demux=${REF_DEMUX:-$(dirname "$ref")/../runs_tmp/ref_demux}

# The command line of the reference program, or of the port, for a mode.
ref_cmd() {
  if [[ $1 == demux ]]; then cmd=("$ref_demux" "$f" /dev/stdout); else cmd=("$ref" "$1" "$f" /dev/stdout); fi
}
cli_cmd() {
  cmd=("$cli" "$1" "$f" /dev/stdout)
}
# Runs `cmd`: sets `sum` (hash of the output) and `rc` (exit status).
run() {
  local out
  out=$(timeout "$limit" "${cmd[@]}" 2>/dev/null | sha256sum; echo "rc=${PIPESTATUS[0]}")
  sum=${out%% *}
  rc=${out##*rc=}
}
# Runs `cmd`: sets `head1` to the first line of the output.
first_line() {
  head1=$(timeout "$limit" "${cmd[@]}" 2>/dev/null | head -c 80 | head -n 1 | tr -c '[:print:]\n' '?')
}

big=0
ref_cmd info
first_line
if [[ $head1 == OK* ]]; then
  set -- $head1
  if (( $2 * $3 > 16777216 )); then big=1; fi
fi

for mode in $modes; do
  if [[ $big == 1 && $mode != info && $mode != demux ]]; then
    echo "SKIP $mode $f"
    continue
  fi
  ref_cmd "$mode"; run; rsum=$sum
  if [[ $rc != 0 ]]; then
    echo "REFFAIL $mode $f status=$rc"
    continue
  fi
  cli_cmd "$mode"; run
  if [[ $rc == 0 && $sum == "$rsum" ]]; then
    echo "SAME $mode $f"
    continue
  fi
  ref_cmd "$mode"; first_line; rhead=$head1
  if [[ $rc == 124 ]]; then
    echo "TIMEOUT $mode $f ref=[$rhead]"
  elif [[ $rc != 0 ]]; then
    echo "ABORT $mode $f status=$rc ref=[$rhead]"
  else
    cli_cmd "$mode"; first_line
    echo "DIFF $mode $f ref=[$rhead] port=[$head1]"
  fi
done
