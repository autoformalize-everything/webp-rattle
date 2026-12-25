#!/bin/bash
# Compares the lossy decoder's test program dec_vp8_cli with tools/ref_decode (libwebp on its
# plain C paths), mode `yuv` (the Y, U, V, A planes before color conversion), over every file
# of the given directories or files, in parallel. Prints every file on which they differ or the
# port aborts, then totals. The full list is left in runs_tmp/test_lossy.results.
#
#   tools/test_lossy.sh [-c path/to/dec_vp8_cli] [-j 32] DIR_OR_FILE...
#
# Without arguments it runs the three corpora of PORTING.md. Build the program first:
#   bazel --output_base=/home/null/.cache/bazel/webp-V build --symlink_prefix=.out-V/ //dec_vp8_cli
#
# One line per file, "<result> <file> [detail]":
#   SAME     both wrote the same bytes (detail: the first line, "OK w h" or "ERR status")
#   DIFF     the bytes differ (detail: the first line of each output)
#   ABORT    dec_vp8_cli exited with a nonzero status or was killed (detail: status, ref's line)
#   TIMEOUT  dec_vp8_cli ran for more than $WEBP_TEST_TIMEOUT seconds (default 120)
#   REFFAIL  ref_decode itself exited with a nonzero status or timed out
#   SKIP     not a lossy still: dec_vp8_cli wrote "SKIP" (the file reaches libwebp's lossless
#            decoder, which is another crate's)
# Both programs write to a pipe and only the first line and the SHA-256 of the rest are kept.
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/.." && pwd)
ref=$here/ref_decode
limit=${WEBP_TEST_TIMEOUT:-120}

if [[ $1 == --one ]]; then
  cli=$2
  f=$3
  # run PROGRAM: sets `head1` (the first line of the output), `sum` (hash of the rest), `rc`
  # (exit status). (bash's `read` takes no more than the line from the pipe.)
  run() {
    local out
    out=$(timeout "$limit" "$1" yuv "$f" /dev/stdout 2>/dev/null |
          { IFS= read -r l; printf '%s\n' "$l" | tr -c '[:print:]\n' '?'; sha256sum; }; echo "rc=${PIPESTATUS[0]}")
    head1=${out%%$'\n'*}
    rc=${out##*rc=}
    sum=${out#*$'\n'}
    sum=${sum%% *}
  }
  run "$cli"; psum=$sum; prc=$rc; phead=$head1
  if [[ $prc == 0 && $phead == SKIP ]]; then
    echo "SKIP $f"
    exit 0
  fi
  run "$ref"
  if [[ $rc != 0 ]]; then
    echo "REFFAIL $f status=$rc"
  elif [[ $prc == 124 ]]; then
    echo "TIMEOUT $f ref=[$head1]"
  elif [[ $prc != 0 ]]; then
    echo "ABORT $f status=$prc ref=[$head1]"
  elif [[ $psum == "$sum" && $phead == "$head1" ]]; then
    echo "SAME $f [$head1]"
  else
    echo "DIFF $f ref=[$head1] port=[$phead]"
  fi
  exit 0
fi

jobs=32
cli=$root/.out-V/bin/dec_vp8_cli/dec_vp8_cli
while getopts "c:j:" opt; do
  case $opt in
    c) cli=$OPTARG ;;
    j) jobs=$OPTARG ;;
    *) exit 2 ;;
  esac
done
shift $((OPTIND - 1))
if [[ ! -x $cli ]]; then echo "no $cli: build //dec_vp8_cli or pass -c" >&2; exit 2; fi
if [[ ! -x $ref ]]; then echo "no $ref: run tools/build_ref.sh" >&2; exit 2; fi
if [[ $# == 0 ]]; then
  set -- "$root/../corpus-src/libwebp-test-data" "$root/../fuzz/corpus/diff" "$root/../fuzz/repro"
fi

mkdir -p "$root/runs_tmp"
results=$root/runs_tmp/test_lossy.results
# (libwebp-test-data also holds reference images and scripts, which are left out)
find "$@" -type f ! -name '*.md' ! -name '*.txt' ! -name '*.json' ! -name '*.bmp' ! -name '*.md5' \
  ! -name '*.pam' ! -name '*.pgm' ! -name '*.png' ! -name '*.ppm' ! -name '*.sh' ! -name '*.tiff' -print0 | sort -z |
  xargs -0 -P "$jobs" -n 1 "$0" --one "$cli" > "$results"

grep -vE '^(SAME|SKIP) ' "$results" | sort
echo "--- totals (program: $cli)"
awk '{ n[$1]++; total++ }
  $1 == "SAME" { if ($3 ~ /^\[OK/) ok++; else err++ }
  END { printf "files %d  skipped(not lossy still) %d  compared %d  identical %d (decoded %d, same error %d)  different %d  aborted %d  timeout %d  ref-failed %d\n",
        total, n["SKIP"], total - n["SKIP"], n["SAME"], ok, err, n["DIFF"], n["ABORT"], n["TIMEOUT"], n["REFFAIL"] }' "$results"
