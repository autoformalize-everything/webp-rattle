// Does libwebp give the same result for a still image in pieces (WebPIAppend, WebPIUpdate) as at once (WebPDecode)? RGBA, no options.
//
// Build: cc -O1 -I../libwebp tools/inc_same.c ../libwebp/src/{dec,dsp,utils}/*.c -lm -lpthread -o runs_tmp/inc_same
//   inc_same [MAX_PIXELS] < LIST_OF_FILES
//
// Prints a line for each file and way of cutting that differs: "PIXELS" (both OK, other picture), "STATUS once pieces" (5 is SUSPENDED: the
// decoder waits for more), or "ROWS" (a row reported in last_y changed afterwards).
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "src/webp/decode.h"

static uint32_t rnd = 1;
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
  const int64_t max_pixels = argc > 1 ? atoll(argv[1]) : 1 << 20;
  static char name[4096];
  long files = 0, runs = 0, bad = 0;
  while (fgets(name, sizeof(name), stdin)) {
    name[strcspn(name, "\n")] = 0;
    FILE* f = fopen(name, "rb");
    if (!f) continue;
    fseek(f, 0, SEEK_END); const size_t n = ftell(f); rewind(f);
    uint8_t* data = malloc(n + 1);
    if (fread(data, 1, n, f) != n) return 2;
    fclose(f);
    WebPBitstreamFeatures ft;
    if (n && WebPGetFeatures(data, n, &ft) == VP8_STATUS_OK && !ft.has_animation && (int64_t)ft.width * ft.height <= max_pixels) {
      ++files;
      WebPDecoderConfig c;
      if (!WebPInitDecoderConfig(&c)) return 2;
      c.output.colorspace = MODE_RGBA;
      const VP8StatusCode once = WebPDecode(data, n, &c);
      for (int way = 0; way < 5; ++way) {
        const int map = way & 1;
        WebPIDecoder* d = WebPINewRGB(MODE_RGBA, NULL, 0, 0);
        VP8StatusCode s = VP8_STATUS_SUSPENDED;
        uint8_t* early = calloc((size_t)ft.width * 4 + 1, ft.height);
        int seen = 0, w = 0, h = 0, stride = 0, y = 0;
        rnd = 12345 + way;
        for (size_t at = 0; at < n && s == VP8_STATUS_SUSPENDED;) {
          size_t k = Piece(way, n);
          if (k > n - at) k = n - at;
          at += k;
          s = map ? WebPIUpdate(d, data, at) : WebPIAppend(d, data + at - k, k);
          const uint8_t* p = WebPIDecGetRGB(d, &y, &w, &h, &stride);
          if (p != NULL && w == ft.width && y <= ft.height) for (; seen < y; ++seen) memcpy(early + (size_t)seen * w * 4, p + (size_t)seen * stride, (size_t)w * 4);
        }
        ++runs;
        const uint8_t* p = WebPIDecGetRGB(d, &y, &w, &h, &stride);
        if (s != once) { ++bad; printf("STATUS %d %d way %d %s\n", once, s, way, name); }
        else if (s == VP8_STATUS_OK) {
          int diff = p == NULL || w != c.output.width || h != c.output.height || y != h, rows = 0;
          for (int i = 0; !diff && i < h; ++i) {
            diff = memcmp(p + (size_t)i * stride, c.output.u.RGBA.rgba + (size_t)i * c.output.u.RGBA.stride, (size_t)w * 4) != 0;
            rows += memcmp(early + (size_t)i * w * 4, p + (size_t)i * stride, (size_t)w * 4) != 0;
          }
          if (diff) { ++bad; printf("PIXELS way %d %s\n", way, name); }
          else if (rows) { ++bad; printf("ROWS %d way %d %s\n", rows, way, name); }
        }
        free(early);
        WebPIDelete(d);
      }
      WebPFreeDecBuffer(&c.output);
    }
    free(data);
  }
  fprintf(stderr, "files %ld runs %ld different %ld\n", files, runs, bad);
  return bad != 0;
}
