#!/bin/bash
# Runs tools/ref_decode (libwebp, plain C paths) and the port's webp_cli over every file of the
# given directories (or files), in parallel, in the modes still, anim and info, and prints every
# file on which they differ or the port aborts, with totals per mode.
#
#   tools/test_all.sh [-m "still anim info"] [-c path/to/webp_cli] [-j 32] DIR_OR_FILE...
#
# A fourth mode, `demux`, is not in the default: it compares what the demuxer finds, without
# decoding, with tools/ref_demux.c (build it with tools/build_ref_extra.sh).
#
# Without arguments it runs the three corpora of PORTING.md. Build the program first:
#   bazel --output_base=/home/null/.cache/bazel/webp-WHO build --symlink_prefix=.out-WHO/ //cli:webp_cli
# and pass it with -c (default: the newest .out-*/bin/cli/webp_cli).
# The full list of results is left in runs_tmp/test_all.results.
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/.." && pwd)
modes="still anim info"
jobs=32
cli=
while getopts "m:c:j:" opt; do
  case $opt in
    m) modes=$OPTARG ;;
    c) cli=$OPTARG ;;
    j) jobs=$OPTARG ;;
    *) exit 2 ;;
  esac
done
shift $((OPTIND - 1))
if [[ -z $cli ]]; then
  cli=$(ls -t "$root"/.out-*/bin/cli/webp_cli 2>/dev/null | head -1)
fi
if [[ ! -x $cli ]]; then echo "no webp_cli: build //cli:webp_cli or pass -c" >&2; exit 2; fi
ref=$here/ref_decode
if [[ ! -x $ref ]]; then echo "no $ref: run tools/build_ref.sh" >&2; exit 2; fi
if [[ $# == 0 ]]; then
  set -- "$root/../corpus-src/libwebp-test-data" "$root/../fuzz/corpus/diff" "$root/../fuzz/repro"
fi

mkdir -p "$root/runs_tmp"
results=$root/runs_tmp/test_all.results
# (libwebp-test-data also holds reference images, scripts and its .git, which are left out)
find "$@" -type f ! -path '*/.git/*' ! -name '.git*' ! -name '.mailmap' ! -name '*.md' ! -name '*.txt' ! -name '*.json' ! -name '*.bmp' ! -name '*.md5' \
  ! -name '*.pam' ! -name '*.pgm' ! -name '*.png' ! -name '*.ppm' ! -name '*.sh' ! -name '*.tiff' -print0 | sort -z |
  xargs -0 -P "$jobs" -n 1 "$here/test_one.sh" "$cli" "$ref" "$modes" > "$results"

grep -vE '^(SAME|SKIP) ' "$results" | sort
echo "--- totals (program: $cli)"
for mode in $modes; do
  awk -v mode="$mode" '$2 == mode { n[$1]++; total++ }
    END { printf "%-5s files %d  identical %d  different %d  aborted %d  timeout %d  ref-failed %d  skipped(>2^24 px) %d\n",
          mode, total, n["SAME"], n["DIFF"], n["ABORT"], n["TIMEOUT"], n["REFFAIL"], n["SKIP"] }' "$results"
done
