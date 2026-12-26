// Shows that libwebp's incremental decoder, when it scales to YUV, reports rows in `last_y` whose U and V it has not written yet.
//
//   uv_rows FILE.webp WIDTH HEIGHT [STEP]
//
// Build: cc -O1 -I../libwebp tools/uv_rows.c ../libwebp/src/{dec,dsp,utils}/*.c -lm -lpthread -o runs_tmp/uv_rows
//
// The file is decoded twice, STEP bytes at a time (default 64), into buffers of the caller filled with 0x00 and with 0xff. A row that
// differs between the two was not written. Only the chroma rows whose luma rows are all below `last_y` are looked at (last_y / 2 of
// them), so rounding does not matter. Exit status: 0 no such row, 1 some, 2 the file cannot be decoded.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "src/webp/decode.h"

typedef struct { WebPDecoderConfig c; WebPIDecoder* d; uint8_t *y, *u, *v; } Run;

static int Open(Run* r, int w, int h, int fill) {
  const int cw = (w + 1) / 2, ch = (h + 1) / 2;
  if (!WebPInitDecoderConfig(&r->c)) return 0;
  r->y = malloc((size_t)w * h); r->u = malloc((size_t)cw * ch); r->v = malloc((size_t)cw * ch);
  if (!r->y || !r->u || !r->v) return 0;
  memset(r->y, fill, (size_t)w * h); memset(r->u, fill, (size_t)cw * ch); memset(r->v, fill, (size_t)cw * ch);
  r->c.options.use_scaling = 1; r->c.options.scaled_width = w; r->c.options.scaled_height = h;
  r->c.output.colorspace = MODE_YUV; r->c.output.is_external_memory = 1;
  WebPYUVABuffer* b = &r->c.output.u.YUVA;
  b->y = r->y; b->y_stride = w; b->y_size = (size_t)w * h;
  b->u = r->u; b->u_stride = cw; b->u_size = (size_t)cw * ch;
  b->v = r->v; b->v_stride = cw; b->v_size = (size_t)cw * ch;
  r->d = WebPIDecode(NULL, 0, &r->c);
  return r->d != NULL;
}

static int Unwritten(const uint8_t* a, const uint8_t* b, int stride, int rows) {
  int n = 0;
  for (int i = 0; i < rows; ++i) n += memcmp(a + (size_t)i * stride, b + (size_t)i * stride, stride) != 0;
  return n;
}

int main(int argc, char** argv) {
  if (argc < 4) return 2;
  const int w = atoi(argv[2]), h = atoi(argv[3]), step = argc > 4 ? atoi(argv[4]) : 64;
  FILE* f = fopen(argv[1], "rb");
  if (!f || w <= 0 || h <= 0 || step <= 0) return 2;
  fseek(f, 0, SEEK_END); const size_t n = ftell(f); rewind(f);
  uint8_t* data = malloc(n + 1);
  if (!data || fread(data, 1, n, f) != n) return 2;
  Run a, b;
  if (!Open(&a, w, h, 0x00) || !Open(&b, w, h, 0xff)) return 2;
  int calls = 0, bad_calls = 0, max_uv = 0, bad_y = 0, first = -1, first_y = 0;
  VP8StatusCode s = VP8_STATUS_SUSPENDED;
  for (size_t at = 0; at < n && s == VP8_STATUS_SUSPENDED; at += step) {
    const size_t k = n - at < (size_t)step ? n - at : (size_t)step;
    int last_y = 0;
    s = WebPIAppend(a.d, data + at, k);
    if (WebPIAppend(b.d, data + at, k) != s) return 2;
    if (!WebPIDecGetYUVA(a.d, &last_y, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL)) continue;
    ++calls;
    const int u = Unwritten(a.u, b.u, (w + 1) / 2, last_y / 2), v = Unwritten(a.v, b.v, (w + 1) / 2, last_y / 2);
    bad_y += Unwritten(a.y, b.y, w, last_y);
    if (u > max_uv) max_uv = u;
    if (v > max_uv) max_uv = v;
    if (u || v) { ++bad_calls; if (first < 0) { first = (int)(at + k); first_y = last_y; } }
  }
  const int end = Unwritten(a.u, b.u, (w + 1) / 2, (h + 1) / 2) + Unwritten(a.v, b.v, (w + 1) / 2, (h + 1) / 2);
  printf("status %d, %d calls with a picture, %d with unwritten U/V rows (at most %d), unwritten Y rows %d, unwritten when done %d", s, calls,
         bad_calls, max_uv, bad_y, end);
  if (first >= 0) printf("; first after %d bytes, last_y %d", first, first_y);
  printf("\n");
  if (s != VP8_STATUS_OK) return 2;
  return bad_calls != 0;
}
