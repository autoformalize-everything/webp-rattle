#!/bin/sh
# Builds tools/ref_decode against the libwebp checkout's static libraries.
set -e
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
cc -O2 -o "$here/ref_decode" "$here/ref_decode.c" -I"$root/libwebp/src" \
  "$root/build/libwebp-tools/libwebpdemux.a" "$root/build/libwebp-tools/libwebp.a" \
  "$root/build/libwebp-tools/libsharpyuv.a" -lm -lpthread
