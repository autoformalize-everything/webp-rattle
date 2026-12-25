#!/bin/sh
# Builds runs_tmp/ref_yuv_crop (from tools/ref_yuv_crop.c) against the libwebp checkout's static
# libraries.
set -e
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
mkdir -p "$here/../runs_tmp"
cc -O2 -o "$here/../runs_tmp/ref_yuv_crop" "$here/ref_yuv_crop.c" -I"$root/libwebp/src" \
  "$root/build/libwebp-tools/libwebp.a" "$root/build/libwebp-tools/libsharpyuv.a" -lm -lpthread
