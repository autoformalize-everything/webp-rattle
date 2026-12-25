#!/bin/bash
# Compares the test program of the lossless decoder and the alpha-plane decoder, dec_vp8l_cli,
# with tools/ref_decode (libwebp on its plain C paths) over every file of the given directories
# or files, in parallel. Prints every file on which they differ or the port aborts, then
# totals. The full list is left in runs_tmp/test_lossless.results.
#
#   tools/test_lossless.sh [-c path/to/dec_vp8l_cli] [-j 32] [-e "0 2 8"] DIR_OR_FILE...
#
# Without arguments it runs the three corpora of PORTING.md. Build the program first:
#   bazel --output_base=/home/null/.cache/bazel/webp-L build --symlink_prefix=.out-L/ //dec_vp8l_cli
#
# Two tests per file, one line each, "<test> <result> <file> [detail]".
#
# Test `still`: `dec_vp8l_cli still` against `ref_decode still` (the whole output).
#   SAME     both wrote the same bytes (detail: the first line, "OK w h" or "ERR status")
#   DIFF     the bytes differ (detail: the first line of each output)
#   ABORT    dec_vp8l_cli exited with a nonzero status or was killed (detail: status, ref's line)
#   TIMEOUT  dec_vp8l_cli ran for more than $WEBP_TEST_TIMEOUT seconds (default 120)
#   REFFAIL  ref_decode itself exited with a nonzero status or timed out
#   SKIP     the file reaches libwebp's lossy decoder, which is another crate's
#
# Test `alpha`: `dec_vp8l_cli alpha FILE OUT EXTRA` for each EXTRA of -e (the rows that the
# lossy decoder's loop filter holds back, which shifts the bands in which the alpha rows are
# asked for) against the A plane at the end of `ref_decode yuv`, if ref_decode says OK. If it
# says ERR, ref_decode is run again on the file without its ALPH chunk (`dec_vp8l_cli
# noalpha`): if that succeeds, it is the alpha plane that fails, and the port has to fail with
# the same status; if not, the lossy part fails and the port is only run to see that it does
# not abort.
#   SAME     ref_decode said OK and the alpha planes are the same, for every EXTRA (detail
#            "OK w h"); or the alpha plane fails in both with the same status ("ERR status")
#   DIFF     the port wrote something else (detail: EXTRA, first lines)
#   ABORT / TIMEOUT / REFFAIL   as above
#   REFERR   ref_decode said ERR with and without the ALPH chunk; the port did not abort
#            (detail: ref's line and the port's)
#   SKIP     no ALPH chunk before a lossy bitstream
# The programs write to a pipe and only the first line and the SHA-256 of the rest are kept;
# but `ref_decode yuv` writes to a temporary file (in $TMPDIR), which is removed at once.
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/.." && pwd)
ref=$here/ref_decode
limit=${WEBP_TEST_TIMEOUT:-120}

if [[ $1 == --one ]]; then
  cli=$2
  extras=$3
  f=$4
  # run PROGRAM ARGS...: sets `head1` (the first line of the output), `sum` (hash of the
  # rest), `rc` (exit status). (bash's `read` takes no more than the line from the pipe.)
  run() {
    local out
    out=$(timeout "$limit" "$@" 2>/dev/null |
          { IFS= read -r l; printf '%s\n' "$l" | tr -c '[:print:]\n' '?'; sha256sum; }; echo "rc=${PIPESTATUS[0]}")
    head1=${out%%$'\n'*}
    rc=${out##*rc=}
    sum=${out#*$'\n'}
    sum=${sum%% *}
  }

  # still
  run "$cli" still "$f" /dev/stdout; psum=$sum; prc=$rc; phead=$head1
  if [[ $prc == 0 && $phead == SKIP ]]; then
    echo "still SKIP $f"
  else
    run "$ref" still "$f" /dev/stdout
    if [[ $rc != 0 ]]; then
      echo "still REFFAIL $f status=$rc"
    elif [[ $prc == 124 ]]; then
      echo "still TIMEOUT $f ref=[$head1]"
    elif [[ $prc != 0 ]]; then
      echo "still ABORT $f status=$prc ref=[$head1]"
    elif [[ $psum == "$sum" && $phead == "$head1" ]]; then
      echo "still SAME $f [$head1]"
    else
      echo "still DIFF $f ref=[$head1] port=[$phead]"
    fi
  fi

  # alpha
  result=
  rhead=
  alpha_fails=
  for e in $extras; do
    run "$cli" alpha "$f" /dev/stdout "$e"; psum=$sum; prc=$rc; phead=$head1
    if [[ $prc == 0 && $phead == SKIP ]]; then
      result="alpha SKIP $f"
      break
    fi
    if [[ -z $rhead ]]; then
      # ref_decode writes to a file here, since the A plane is cut from its end. (`tail -c` on a
      # pipe is not used: that of uutils coreutils 0.10 gives wrong bytes now and then.)
      tmp=$(mktemp)
      trap 'rm -f "$tmp"' EXIT
      timeout "$limit" "$ref" yuv "$f" "$tmp" 2>/dev/null
      rc=$?
      if [[ $rc != 0 ]]; then
        result="alpha REFFAIL $f status=$rc"
        break
      fi
      rhead=$(head -n 1 "$tmp" | tr -c '[:print:]\n' '?')
      if [[ $rhead == OK* ]]; then
        # the A plane: the last width*height bytes
        set -- $rhead
        rsum=$(tail -c $(($2 * $3)) "$tmp" | sha256sum)
        rsum=${rsum%% *}
      fi
      rm -f "$tmp"
    fi
    if [[ $prc == 124 ]]; then
      result="alpha TIMEOUT $f extra=$e ref=[$rhead]"
      break
    elif [[ $prc != 0 ]]; then
      result="alpha ABORT $f extra=$e status=$prc ref=[$rhead]"
      break
    elif [[ $rhead != OK* ]]; then
      if [[ -z $alpha_fails ]]; then
        # Does ref_decode fail without the ALPH chunk too?
        tmp=$(mktemp)
        "$cli" noalpha "$f" "$tmp" 2>/dev/null
        run "$ref" yuv "$tmp" /dev/stdout
        rm -f "$tmp"
        if [[ $rc == 0 && $head1 == OK* ]]; then alpha_fails=yes; else alpha_fails=no; fi
      fi
      if [[ $alpha_fails == no ]]; then
        result="alpha REFERR $f ref=[$rhead] port=[$phead]"
      elif [[ $phead == "$rhead" ]]; then
        result="alpha SAME $f [$rhead]"
      else
        result="alpha DIFF $f extra=$e ref=[$rhead] port=[$phead]"
        break
      fi
    elif [[ $psum == "$rsum" && $phead == "$rhead" ]]; then
      result="alpha SAME $f [$rhead]"
    else
      result="alpha DIFF $f extra=$e ref=[$rhead] port=[$phead] refsum=${rsum:0:12} portsum=${psum:0:12}"
      break
    fi
  done
  echo "$result"
  exit 0
fi

jobs=32
extras="0 2 8"
cli=$root/.out-L/bin/dec_vp8l_cli/dec_vp8l_cli
while getopts "c:j:e:" opt; do
  case $opt in
    c) cli=$OPTARG ;;
    j) jobs=$OPTARG ;;
    e) extras=$OPTARG ;;
    *) exit 2 ;;
  esac
done
shift $((OPTIND - 1))
if [[ ! -x $cli ]]; then echo "no $cli: build //dec_vp8l_cli or pass -c" >&2; exit 2; fi
if [[ ! -x $ref ]]; then echo "no $ref: run tools/build_ref.sh" >&2; exit 2; fi
if [[ $# == 0 ]]; then
  set -- "$root/../corpus-src/libwebp-test-data" "$root/../fuzz/corpus/diff" "$root/../fuzz/repro"
fi

mkdir -p "$root/runs_tmp"
results=$root/runs_tmp/test_lossless.results
# (libwebp-test-data also holds reference images and scripts, which are left out)
find "$@" -type f ! -name '*.md' ! -name '*.txt' ! -name '*.json' ! -name '*.bmp' ! -name '*.md5' \
  ! -name '*.pam' ! -name '*.pgm' ! -name '*.png' ! -name '*.ppm' ! -name '*.sh' ! -name '*.tiff' -print0 | sort -z |
  xargs -0 -P "$jobs" -n 1 "$0" --one "$cli" "$extras" > "$results"

grep -vE '^(still|alpha) (SAME|SKIP|REFERR) ' "$results" | sort
echo "--- totals (program: $cli, alpha bands: $extras)"
for t in still alpha; do
  awk -v t=$t '$1 == t { n[$2]++; total++; if ($2 == "SAME") { if ($4 ~ /^\[OK/) ok++; else err++ } }
    END { printf "%-5s files %d  skipped %d  compared %d  identical %d (decoded %d, same error %d)  different %d  aborted %d  timeout %d  ref-failed %d  ref-error(not compared, no abort) %d\n",
          t, total, n["SKIP"], n["SAME"] + n["DIFF"] + n["ABORT"] + n["TIMEOUT"], n["SAME"], ok, err, n["DIFF"], n["ABORT"], n["TIMEOUT"], n["REFFAIL"], n["REFERR"] }' "$results"
done
