#!/bin/sh
# Builds tools/api_fuzz.c with the unchanged libwebp of ../libwebp (its committed files), threads and all x86 code:
#   runs_tmp/api_fuzz/{asan,msan,cov}/api_fuzz   (asan: with UBSan, which reports and goes on; cov: replays files, for llvm-cov)
set -e
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../.." && pwd); out=${OUT:-$here/../runs_tmp/api_fuzz}
rm -rf "$out"; mkdir -p "$out"; git -C "$root/libwebp" archive HEAD src | tar -x -C "$out"
build() {
  name=$1; lib=$2; link=$3; mkdir -p "$out/$name"
  (cd "$out" && ls src/dec/*.c src/dsp/*.c src/utils/*.c src/demux/*.c) | xargs -P 20 -I{} sh -c '
    case {} in *_sse41.c) x=-msse4.1;; *_avx2.c) x=-mavx2;; *) x=;; esac
    clang -g -O1 -fno-omit-frame-pointer '"$lib"' -DWEBP_USE_THREAD -DWEBP_HAVE_SSE2 -DWEBP_HAVE_SSE41 -DWEBP_HAVE_AVX2 $x -I"$1" -c "$1/{}" -o "$2/$(echo {} | tr / _).o"' _ "$out" "$out/$name"
  clang -g -O1 $link -I"$out" -I"$out/src" -DWEBP_USE_THREAD "$here/api_fuzz.c" $4 "$out/$name"/*.o -Wl,--wrap=malloc,--wrap=calloc -lm -lpthread -o "$out/$name/api_fuzz"
}
A="address,undefined -fsanitize-recover=undefined"
build asan "-fsanitize=fuzzer-no-link,$A" "-fsanitize=fuzzer,$A" &
build msan "-fsanitize=fuzzer-no-link,memory -fsanitize-memory-track-origins" "-fsanitize=fuzzer,memory -fsanitize-memory-track-origins" &
build cov "-fprofile-instr-generate -fcoverage-mapping" "-fsanitize=fuzzer -fprofile-instr-generate -fcoverage-mapping" &
wait
ls "$out"/*/api_fuzz
