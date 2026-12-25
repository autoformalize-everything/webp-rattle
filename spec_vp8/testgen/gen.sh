#!/bin/sh
# gen.sh NAME..: regenerate proofs/NAME.antt, the `refl` tests of specs/NAME.antt.
# Each test's expected value is computed by the Lean specification (../../../webp-lean, which
# must be built: `lake build`): gen_NAME.lean, after Common.lean (the printers of Lean values as
# AnTT terms), prints the tests; head_NAME.antt is the file's comment and imports.
# With no argument, all the files. The frames of the end-to-end tests are in img/ (made by
# `cwebp` from the .ppm files there, see img/README) and in ../../../corpus-src.
set -e
here=$(cd "$(dirname "$0")" && pwd)
lean=$here/../../../webp-lean
tmp=${TMPDIR:-/tmp}/webp_spec_vp8_testgen
mkdir -p "$tmp"
[ $# -gt 0 ] || set -- Basics Frame Tables BoolDecoder Header ModeMV Tokens IdctAdd Predict LoopFilter Dixie ToRGBA VP8
for name in "$@"; do
  cat "$here/Common.lean" "$here/gen_$name.lean" > "$tmp/gen_$name.lean"
  (cd "$lean" && lake env lean --run "$tmp/gen_$name.lean") > "$tmp/out_$name.antt"
  cat "$here/head_$name.antt" "$tmp/out_$name.antt" > "$here/../proofs/$name.antt"
  echo "$name: $(grep -c '= refl' "$here/../proofs/$name.antt") tests"
done
