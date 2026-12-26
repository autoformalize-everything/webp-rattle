// What libwebp's incremental decoder says after every piece of a still image: the reference for `webp_cli inc`.
//
//   inc_log LIST OUT [MAX_PIXELS [MAX_BYTES]]
//
// Built by tools/build_ref_chosen.sh. For every file of the list, in five ways of cutting it (WebPIAppend for 0, 2, 4, WebPIUpdate for 1, 3),
// one line: "FILE way N:", then "BYTES:STATUS/ROWS" for every call where one of the two is not what it was, then the size of the picture
// and a hash of the rows that are done. A file of at most MAX_BYTES is also cut in two at every place: way 4 + K has a first piece of K bytes.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "src/webp/decode.h"

typedef int (*VP8CPUInfo)(int feature);
extern VP8CPUInfo VP8GetCPUInfo;

static uint32_t rnd;
static uint32_t Next(void) { rnd ^= rnd << 13; rnd ^= rnd >> 17; rnd ^= rnd << 5; return rnd; }
static size_t Piece(int way, size_t n) {
  switch (way) {
    case 0: case 1: return n > 20000 ? 1 + n / 2000 : 1;
    case 2: return 1 + Next() % 7;
    case 3: return 1 + Next() % (n / 4 + 2);
    default: return 4096;
  }
}

int main(int argc, char** argv) {
  if (argc < 3) return 2;
  VP8GetCPUInfo = NULL;
  const int64_t max_pixels = argc > 3 ? atoll(argv[3]) : 1 << 20;
  const size_t max_bytes = argc > 4 ? strtoull(argv[4], NULL, 10) : 0;
  FILE* list = fopen(argv[1], "rb"); FILE* out = fopen(argv[2], "wb");
  if (!list || !out) return 2;
  static char name[4096];
  while (fgets(name, sizeof(name), list)) {
    name[strcspn(name, "\n")] = 0;
    FILE* f = fopen(name, "rb");
    if (!f) continue;
    fseek(f, 0, SEEK_END); const size_t n = ftell(f); rewind(f);
    uint8_t* data = malloc(n + 1);
    if (fread(data, 1, n, f) != n) return 2;
    fclose(f);
    WebPBitstreamFeatures ft;
    if (WebPGetFeatures(data, n, &ft) == VP8_STATUS_OK && (ft.has_animation || (int64_t)ft.width * ft.height > max_pixels)) { free(data); continue; }
    const int ways = n > 1 && n <= max_bytes ? (int)n + 4 : 5;
    for (int way = 0; way < ways; ++way) {
      fprintf(out, "%s way %d:", name, way);
      WebPIDecoder* d = WebPINewRGB(MODE_RGBA, NULL, 0, 0);
      VP8StatusCode s = VP8_STATUS_SUSPENDED;
      int last_s = 5, last_y = -1, y = -1, w = 0, h = 0, stride = 0;
      rnd = 12345 + way;
      const uint8_t* p = NULL;
      for (size_t at = 0; at < n && s == VP8_STATUS_SUSPENDED;) {
        size_t k = way < 5 ? Piece(way, n) : at == 0 ? (size_t)(way - 4) : n;
        if (k > n - at) k = n - at;
        at += k;
        s = (way & 1) ? WebPIUpdate(d, data, at) : WebPIAppend(d, data + at - k, k);
        p = WebPIDecGetRGB(d, &y, &w, &h, &stride);
        if (p == NULL) y = -1;
        if ((int)s != last_s || y != last_y) {
          if (y < 0) fprintf(out, " %zu:%d/-", at, s); else fprintf(out, " %zu:%d/%d", at, s, y);
          last_s = s; last_y = y;
        }
      }
      if (p != NULL) {
        uint64_t hash = 0xcbf29ce484222325u;
        for (int i = 0; i < y; ++i) for (int j = 0; j < w * 4; ++j) hash = (hash ^ p[(size_t)i * stride + j]) * 0x100000001b3u;
        fprintf(out, " = %dx%d %016llx", w, h, (unsigned long long)hash);
      }
      fprintf(out, "\n");
      WebPIDelete(d);
    }
    free(data);
  }
  return fclose(out) != 0;
}
