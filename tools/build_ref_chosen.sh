#!/bin/sh
# Builds libwebp with the five choices of the port and nothing else changed (tools/chosen.patch;
# PROOFS-STATUS.md, "Where the port follows the specification and not libwebp"), in plain C:
#   runs_tmp/chosen/ref_decode, runs_tmp/chosen/ref_demux, runs_tmp/chosen/inc_log
# The port has to agree with these on every file, valid or not. The checkout is not touched.
set -e
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
out=$here/../runs_tmp/chosen
mkdir -p "$out"
rm -rf "$out/src"
git -C "$root/libwebp" archive HEAD src | tar -x -C "$out"
patch -s -p1 -d "$out" < "$here/chosen.patch"
objs=$out/obj
mkdir -p "$objs"
(cd "$out" && ls src/dec/*.c src/dsp/*.c src/utils/*.c src/demux/*.c) | xargs -P 16 -I{} sh -c \
  'clang -O2 -march=x86-64-v3 -I"$1" -c "$1/{}" -o "$2/$(echo {} | tr / _).o"' _ "$out" "$objs"
for name in ref_decode ref_demux inc_log; do
  clang -O2 -o "$out/$name" "$here/$name.c" -I"$out/src" -I"$out" "$objs"/*.o -lm
done
