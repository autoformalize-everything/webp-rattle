#!/bin/bash
# Tests the output stage of the lossy decoder (dec_webp's io_dec, dsp_yuv) without the lossy
# decoder: for every lossy file that libwebp decodes, the planes that `ref_decode yuv` writes go
# through `webp_cli yuv2rgba` with each filter delay (0, 2, 8 rows), with the fancy upsampler
# (compared with `ref_decode still`) and with point sampling (compared with runs_tmp/ref_nofancy,
# which tools/build_ref_extra.sh builds). Prints totals, and every case that differs or aborts.
#
#   tools/test_output_stage.sh [-c path/to/webp_cli] [-j 32] DIR_OR_FILE...
#   tools/test_output_stage.sh -1 CLI FILE      (one file; what the parallel run calls)
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/.." && pwd)
if [[ $1 == -1 ]]; then
  cli=$2
  f=$3
  d=$(mktemp -d)
  trap 'rm -rf "$d"' EXIT
  set -- $("$here/ref_decode" info "$f" /dev/stdout)
  if [[ $1 != OK || $6 != 1 ]]; then echo "NOTLOSSY"; exit; fi
  if (( $2 * $3 > 16777216 )); then echo "SKIP"; exit; fi
  "$here/ref_decode" still "$f" "$d/s.bin"
  "$root/runs_tmp/ref_nofancy" "$f" "$d/n.bin"
  "$here/ref_decode" yuv "$f" "$d/y.bin"
  if [[ $(head -c 2 "$d/s.bin") != OK || $(head -c 2 "$d/y.bin") != OK || $(head -c 2 "$d/n.bin") != OK ]]; then
    echo "REFERR"; exit
  fi
  for extra in 0 2 8; do
    for kind in fancy nofancy; do
      if [[ $kind == fancy ]]; then want=$d/s.bin; else want=$d/n.bin; fi
      "$cli" yuv2rgba "$d/y.bin" "$d/o.bin" $extra $kind 2>/dev/null
      rc=$?
      if [[ $rc != 0 ]]; then echo "ABORT $kind extra=$extra $f status=$rc"
      elif cmp -s "$want" "$d/o.bin"; then echo "SAME $kind extra=$extra"
      else echo "DIFF $kind extra=$extra $f"; fi
    done
  done
  exit
fi
jobs=32
cli=
while getopts "c:j:" opt; do
  case $opt in
    c) cli=$OPTARG ;;
    j) jobs=$OPTARG ;;
    *) exit 2 ;;
  esac
done
shift $((OPTIND - 1))
if [[ -z $cli ]]; then cli=$(ls -t "$root"/.out-*/bin/cli/webp_cli 2>/dev/null | head -1); fi
if [[ ! -x $cli ]]; then echo "no webp_cli: build //cli:webp_cli or pass -c" >&2; exit 2; fi
if [[ ! -x $root/runs_tmp/ref_nofancy ]]; then echo "run tools/build_ref_extra.sh" >&2; exit 2; fi
if [[ $# == 0 ]]; then
  set -- "$root/../corpus-src/libwebp-test-data" "$root/../fuzz/corpus/diff" "$root/../fuzz/repro"
fi
mkdir -p "$root/runs_tmp"
results=$root/runs_tmp/test_output_stage.results
find "$@" -type f ! -path '*/.git/*' -print0 | sort -z |
  xargs -0 -P "$jobs" -n 1 "$0" -1 "$(realpath "$cli")" > "$results"
grep -E '^(DIFF|ABORT) ' "$results" | sort
echo "--- totals (NOTLOSSY, REFERR and SKIP count files; the rest count cases, six per file)"
sed 's/ \/.*//' "$results" | sort | uniq -c
