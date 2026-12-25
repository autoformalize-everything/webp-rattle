#!/bin/sh
# Builds the two extra reference programs of W's tests into runs_tmp/, against the libwebp
# checkout's static libraries: ref_demux (tools/ref_demux.c) and ref_nofancy
# (tools/ref_nofancy.c).
set -e
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
mkdir -p "$here/../runs_tmp"
for name in ref_demux ref_nofancy; do
  cc -O2 -o "$here/../runs_tmp/$name" "$here/$name.c" -I"$root/libwebp/src" \
    "$root/build/libwebp-tools/libwebpdemux.a" "$root/build/libwebp-tools/libwebp.a" \
    "$root/build/libwebp-tools/libsharpyuv.a" -lm -lpthread
done
