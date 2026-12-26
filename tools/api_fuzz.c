// Fuzzes libwebp's whole public decoding API (src/webp/decode.h, demux.h) under sanitizers. Built by tools/build_api_fuzz.sh.
// The last TAIL bytes of an input say what to call and with which options; the rest is the file. Every buffer has its exact size,
// so an access outside is seen. Only calls that the headers allow are made. API_FUZZ_C=1: plain C in place of SSE2/SSE4.1/AVX2.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "src/dsp/cpu.h"
#include "src/webp/decode.h"
#include "src/webp/demux.h"
#if defined(__has_feature)
#if __has_feature(memory_sanitizer)
#include <sanitizer/msan_interface.h>
#define DEFINED(p, n) __msan_check_mem_is_initialized(p, n)
#endif
#endif
#ifndef DEFINED
#define DEFINED(p, n) touch(p, n)
#endif
extern VP8CPUInfo VP8GetCPUInfo;
#define TAIL 40
static volatile unsigned sink;
static void touch(const uint8_t* p, size_t n) { unsigned s = 0; for (size_t i = 0; i < n; ++i) s += p[i]; sink = s; }

// Allocations of the library: over 64 MB fail, and so does the one that `fail_at` counts down to.
static long fail_at = -1;
static int max_pixels = 1 << 20;    // API_FUZZ_BIG=1: 2^24
void* __real_malloc(size_t n); void* __real_calloc(size_t a, size_t b);
static int refuse(size_t n) { return n > (max_pixels > 1 << 20 ? 1u << 30 : 64u << 20) || (fail_at > 0 && --fail_at == 0); }
void* __wrap_malloc(size_t n) { return refuse(n) ? NULL : __real_malloc(n); }
void* __wrap_calloc(size_t a, size_t b) { return (b && a > (1u << 30) / b) || refuse(a * b) ? NULL : __real_calloc(a, b); }

typedef struct { const uint8_t* p; int i; } Tail;
static unsigned b8(Tail* t) { return t->i < TAIL ? t->p[t->i++] : 0; }
static unsigned b16(Tail* t) { unsigned a = b8(t); return a | b8(t) << 8; }
static uint8_t* copy(const uint8_t* d, size_t n) { uint8_t* c = __real_malloc(n ? n : 1); memcpy(c, d, n); return c; }
static const int kBpp[MODE_LAST] = {3, 4, 3, 4, 4, 2, 2, 4, 4, 4, 2, 1, 1};

static void read_plane(const uint8_t* p, int w, int h, int stride) { for (int y = 0; y < h; ++y) DEFINED(p + (ptrdiff_t)y * stride, w); }
// Known: when an incremental decoder scales to YUV, U and V are up to a few rows behind `last_y` until the picture is done. API_FUZZ_UV=1
// reads them anyway (MSan then reports it).
static int scaling, read_uv;
static void read_buffer(const WebPDecBuffer* b, int rows) {
  if (rows > b->height) rows = b->height;
  if (b->colorspace < MODE_YUV) {
    if (b->u.RGBA.rgba) read_plane(b->u.RGBA.rgba, b->width * kBpp[b->colorspace], rows, b->u.RGBA.stride);
  } else if (b->u.YUVA.y) {
    const WebPYUVABuffer* q = &b->u.YUVA;
    read_plane(q->y, b->width, rows, q->y_stride);
    const int half = rows == b->height ? (rows + 1) / 2 : rows / 2;
    if (rows == b->height || !scaling || read_uv) {
      read_plane(q->u, (b->width + 1) / 2, half, q->u_stride); read_plane(q->v, (b->width + 1) / 2, half, q->v_stride);
    }
    if (b->colorspace == MODE_YUVA && q->a) read_plane(q->a, b->width, rows, q->a_stride);
  }
}

// A plane in the caller's memory. `neg`: a negative stride, the pointer is at the last row.
typedef struct { uint8_t *mem, *at; size_t size; int stride; } Plane;
static Plane plane(int w, int h, unsigned extra, int neg, int cut) {
  Plane p; p.stride = w + (int)(extra & 31);
  p.size = (size_t)p.stride * h; if (extra & 32) p.size -= p.stride - w;    // a short last row
  if (cut && p.size > 0) p.size -= 1 + extra % (p.size < 64 ? p.size : 64);
  p.mem = __real_malloc(p.size ? p.size : 1); p.at = p.mem;
  if (neg) { p.size = (size_t)p.stride * h; free(p.mem); p.mem = __real_malloc(p.size); p.at = p.mem + (size_t)p.stride * (h - 1); p.stride = -p.stride; }
  return p;
}

static int options(WebPDecoderConfig* c, Tail* t, int w, int h) {
  if (!WebPInitDecoderConfig(c)) return 0;
  WebPDecoderOptions* o = &c->options;
  const unsigned f = b8(t), g = b8(t), wild = b8(t);
  o->bypass_filtering = f & 1; o->no_fancy_upsampling = f >> 1 & 1; o->use_cropping = f >> 2 & 1; o->use_scaling = f >> 3 & 1;
  o->use_threads = (f >> 4 & 3) == 3; o->flip = f >> 6 & 1; o->dithering_strength = f >> 7 ? (int)(b8(t) % 110) : 0;
  o->alpha_dithering_strength = g & 1 ? (int)(b8(t) % 110) : 0;
  unsigned a = b16(t), b = b16(t), d = b16(t), e = b16(t), sw = b16(t), sh = b16(t);
  if (wild < 240 && w > 0 && h > 0) {
    o->crop_left = a % w; o->crop_top = b % h; o->crop_width = 1 + d % (w - o->crop_left); o->crop_height = 1 + e % (h - o->crop_top);
  } else { o->crop_left = (int16_t)a; o->crop_top = (int16_t)b; o->crop_width = (int16_t)d; o->crop_height = (int16_t)e; }
  o->scaled_width = wild & 1 ? sw % 1200 : sw % 40; o->scaled_height = wild & 2 ? sh % 1200 : sh % 40;
  c->output.colorspace = (WEBP_CSP_MODE)(b8(t) % MODE_LAST);
  return 1;
}

// The size of the picture that comes out. 0: the options are wrong.
static int out_size(const WebPDecoderConfig* c, int* w, int* h) {
  const WebPDecoderOptions* o = &c->options;
  if (o->use_cropping) { *w = o->crop_width; *h = o->crop_height; }
  if (o->use_scaling) {
    int sw = o->scaled_width, sh = o->scaled_height;
    if (*w <= 0 || *h <= 0) return 0;
    if (sw == 0) sw = (int)(((uint64_t)*w * sh + *h - 1) / *h);
    if (sh == 0) sh = (int)(((uint64_t)*h * sw + *w - 1) / *w);
    *w = sw; *h = sh;
  }
  return *w > 0 && *h > 0 && (int64_t)*w * *h <= (4 << 20);
}

static int external(WebPDecBuffer* b, Plane pl[4], Tail* t, int w, int h) {
  const unsigned x = b8(t), y = b8(t); const int neg = (x & 3) == 3, cut = (x >> 2 & 15) == 15;
  b->is_external_memory = x & 64 ? 2 : 1;    // 2: slow memory, some modes decode to a copy first
  if (b->colorspace < MODE_YUV) {
    pl[0] = plane(w * kBpp[b->colorspace], h, y, neg, cut);
    b->u.RGBA.rgba = pl[0].at; b->u.RGBA.stride = pl[0].stride; b->u.RGBA.size = pl[0].size; return 1;
  }
  WebPYUVABuffer* q = &b->u.YUVA; const int cw = (w + 1) / 2, ch = (h + 1) / 2;
  pl[0] = plane(w, h, y, neg, cut); pl[1] = plane(cw, ch, y >> 1, neg, 0); pl[2] = plane(cw, ch, y >> 2, neg, 0); pl[3] = plane(w, h, y >> 1, neg, 0);
  q->y = pl[0].at; q->y_stride = pl[0].stride; q->y_size = pl[0].size; q->u = pl[1].at; q->u_stride = pl[1].stride; q->u_size = pl[1].size;
  q->v = pl[2].at; q->v_stride = pl[2].stride; q->v_size = pl[2].size;
  if (b->colorspace == MODE_YUVA) { q->a = pl[3].at; q->a_stride = pl[3].stride; q->a_size = pl[3].size; }
  return 1;
}

static void peek(WebPIDecoder* id) {
  int l = 0, tp = 0, w = 0, h = 0, last = 0, st = 0, uvst = 0, ast = 0; uint8_t *u = NULL, *v = NULL, *a = NULL;
  const WebPDecBuffer* b = WebPIDecodedArea(id, &l, &tp, &w, &h);
  if (b && h > 0) read_buffer(b, tp + h);
  uint8_t* p = WebPIDecGetRGB(id, &last, &w, &h, &st); (void)p;
  p = WebPIDecGetYUVA(id, &last, &u, &v, &a, &w, &h, &st, &uvst, &ast); (void)p;
}

static void feed(WebPIDecoder* id, const uint8_t* d, size_t n, Tail* t) {
  if (!id) return;
  const int update = b8(t) & 1, every = b8(t) & 1; unsigned steps[4] = {b8(t), b8(t), b16(t), b16(t)};
  size_t at = 0; uint8_t* whole = NULL; VP8StatusCode s = VP8_STATUS_SUSPENDED; int wrong = 0;
  for (int k = 0; at < n && k < 400 && wrong < 3; ++k) {
    size_t step = 1 + steps[k % 4]; if (k > 300) step = n; if (step > n - at) step = n - at;
    if (update) {
      uint8_t* next = copy(d, at + step); s = WebPIUpdate(id, next, at + step); free(whole); whole = next;    // the data may move
    } else { uint8_t* part = copy(d + at, step); s = WebPIAppend(id, part, step); free(part); }
    at += step;
    if (every) peek(id);
    if (s != VP8_STATUS_OK && s != VP8_STATUS_SUSPENDED) ++wrong;
    if (s == VP8_STATUS_OK) break;
  }
  peek(id);
  WebPIDelete(id); free(whole);
}

static void demux(const uint8_t* d, size_t n, Tail* t) {
  WebPData wd = {d, n}; const unsigned f = b8(t); WebPDemuxState st;
  WebPDemuxer* m = f & 1 ? WebPDemuxPartial(&wd, &st) : WebPDemux(&wd);
  if (!m) return;
  for (int i = WEBP_FF_FORMAT_FLAGS; i <= WEBP_FF_FRAME_COUNT; ++i) sink = WebPDemuxGetI(m, (WebPFormatFeature)i);
  WebPIterator it; int k = 0;
  if (WebPDemuxGetFrame(m, (int8_t)b8(t), &it)) {
    do {
      touch(it.fragment.bytes, it.fragment.size);
      if (it.complete && it.width * (int64_t)it.height < (1 << 18)) {
        int w, h; uint8_t* p = WebPDecodeBGRA(it.fragment.bytes, it.fragment.size, &w, &h); if (p) DEFINED(p, (size_t)w * h * 4); WebPFree(p);
      }
    } while (++k < 12 && (f & 2 ? WebPDemuxPrevFrame(&it) : WebPDemuxNextFrame(&it)));
    WebPDemuxReleaseIterator(&it);
  }
  static const char* const kTags[] = {"ICCP", "EXIF", "XMP ", "ANIM", "VP8X", "abcd"};
  for (int i = 0; i < 6; ++i) {
    WebPChunkIterator c;
    if (WebPDemuxGetChunk(m, kTags[i], (int8_t)b8(t) % 4, &c)) {
      k = 0; do touch(c.chunk.bytes, c.chunk.size); while (++k < 20 && (f & 4 ? WebPDemuxPrevChunk(&c) : WebPDemuxNextChunk(&c)));
      WebPDemuxReleaseChunkIterator(&c);
    }
  }
  WebPDemuxDelete(m);
}

static void animation(const uint8_t* d, size_t n, Tail* t) {
  static const WEBP_CSP_MODE kModes[] = {MODE_RGBA, MODE_BGRA, MODE_rgbA, MODE_bgrA};
  WebPData wd = {d, n}; WebPAnimDecoderOptions o; const unsigned f = b8(t);
  if (!WebPAnimDecoderOptionsInit(&o)) return;
  o.color_mode = kModes[f & 3]; o.use_threads = (f >> 2 & 3) == 3;
  WebPAnimDecoder* a = WebPAnimDecoderNew(&wd, &o); WebPAnimInfo info; if (!a) return;
  if (WebPAnimDecoderGetInfo(a, &info) && info.canvas_width * (uint64_t)info.canvas_height <= (1 << 20))
    for (int k = 0; k < 16 && WebPAnimDecoderHasMoreFrames(a); ++k) {
      uint8_t* p; int ts;
      if (!WebPAnimDecoderGetNext(a, &p, &ts)) { if (f & 32) WebPAnimDecoderReset(a); else break; } else DEFINED(p, info.canvas_width * (size_t)info.canvas_height * 4);
      if ((f & 16) && k == 2) WebPAnimDecoderReset(a);
    }
  WebPAnimDecoderDelete(a);
}

static void simple(const uint8_t* d, size_t n, Tail* t, int w, int h) {
  const unsigned k = b8(t) % 12, y = b8(t); int ow, oh, st, uvst; uint8_t *p = NULL, *u, *v;
  typedef uint8_t* (*Fn)(const uint8_t*, size_t, int*, int*); typedef uint8_t* (*Into)(const uint8_t*, size_t, uint8_t*, size_t, int);
  static const Fn fn[] = {WebPDecodeRGBA, WebPDecodeARGB, WebPDecodeBGRA, WebPDecodeRGB, WebPDecodeBGR};
  static const Into into[] = {WebPDecodeRGBAInto, WebPDecodeARGBInto, WebPDecodeBGRAInto, WebPDecodeRGBInto, WebPDecodeBGRInto};
  if (k < 5) { p = fn[k](d, n, &ow, &oh); if (p) DEFINED(p, (size_t)ow * oh * (k < 3 ? 4 : 3)); WebPFree(p); return; }
  if (k == 5) {
    p = WebPDecodeYUV(d, n, &ow, &oh, &u, &v, &st, &uvst);
    if (p) { read_plane(p, ow, oh, st); read_plane(u, (ow + 1) / 2, (oh + 1) / 2, uvst); read_plane(v, (ow + 1) / 2, (oh + 1) / 2, uvst); }
    WebPFree(p); return;
  }
  if (w <= 0) return;
  const int neg = (y >> 6) == 3, cut = (y >> 6) == 2;
  if (k < 11) {
    const int bpp = k - 6 < 3 ? 4 : 3; Plane q = plane(w * bpp, h, y & 63, neg, cut);
    if (into[k - 6](d, n, q.at, q.size, q.stride)) read_plane(q.at, w * bpp, h, q.stride);
    free(q.mem); return;
  }
  const int cw = (w + 1) / 2, ch = (h + 1) / 2; Plane a = plane(w, h, y & 63, neg, cut), b = plane(cw, ch, y & 31, neg, 0), c = plane(cw, ch, y & 15, neg, 0);
  if (WebPDecodeYUVInto(d, n, a.at, a.size, a.stride, b.at, b.size, b.stride, c.at, c.size, c.stride)) { read_plane(a.at, w, h, a.stride); read_plane(b.at, cw, ch, b.stride); read_plane(c.at, cw, ch, c.stride); }
  free(a.mem); free(b.mem); free(c.mem);
}

int LLVMFuzzerInitialize(int* c, char*** v) { (void)c; (void)v; if (getenv("API_FUZZ_C")) VP8GetCPUInfo = NULL; read_uv = getenv("API_FUZZ_UV") != NULL; if (getenv("API_FUZZ_BIG")) max_pixels = 1 << 24; return 0; }

int LLVMFuzzerTestOneInput(const uint8_t* in, size_t len) {
  if (len < TAIL) return 0;
  Tail t = {in + len - TAIL, 0}; const size_t n = len - TAIL; uint8_t* d = copy(in, n);
  WebPBitstreamFeatures f; int w = 0, h = 0;
  scaling = 0;
  const unsigned what = b8(&t) % 8, fail = b8(&t), few = b8(&t);
  if (WebPGetFeatures(d, n, &f) == VP8_STATUS_OK) { w = f.width; h = f.height; if ((int64_t)w * h > max_pixels) { free(d); return 0; } }
  fail_at = fail < 40 ? 1 + few % 40 : -1;
  if (what == 0) demux(d, n, &t);
  else if (what == 1) animation(d, n, &t);
  else if (what == 2) simple(d, n, &t, w, h);
  else if (what == 3) {    // WebPINewRGB, WebPINewYUVA, WebPINewDecoder
    const unsigned k = b8(&t) % 5, y = b8(&t); const WEBP_CSP_MODE m = (WEBP_CSP_MODE)(b8(&t) % MODE_YUV); Plane q[4] = {{0}};
    if (k == 0) feed(WebPINewDecoder(NULL), d, n, &t);
    else if (k == 1) feed(WebPINewRGB(m, NULL, 0, 0), d, n, &t);
    else if (w > 0 && k == 2) { q[0] = plane(w * kBpp[m], h, y & 63, 0, y >> 6 == 3); feed(WebPINewRGB(m, q[0].at, q[0].size, q[0].stride), d, n, &t); }
    else if (w > 0 && k == 4) {
      q[0] = plane(w, h, y & 63, 0, 0); q[1] = plane((w + 1) / 2, (h + 1) / 2, y & 31, 0, 0); q[2] = plane((w + 1) / 2, (h + 1) / 2, y & 15, 0, 0);
      feed(WebPINewYUV(q[0].at, q[0].size, q[0].stride, q[1].at, q[1].size, q[1].stride, q[2].at, q[2].size, q[2].stride), d, n, &t);
    } else if (w > 0) {
      const int cw = (w + 1) / 2, ch = (h + 1) / 2; q[0] = plane(w, h, y & 63, 0, 0); q[1] = plane(cw, ch, y & 31, 0, 0); q[2] = plane(cw, ch, y & 15, 0, 0); q[3] = plane(w, h, y & 7, 0, 0);
      feed(WebPINewYUVA(q[0].at, q[0].size, q[0].stride, q[1].at, q[1].size, q[1].stride, q[2].at, q[2].size, q[2].stride, y & 128 ? q[3].at : NULL, y & 128 ? q[3].size : 0, y & 128 ? q[3].stride : 0), d, n, &t);
    }
    for (int i = 0; i < 4; ++i) free(q[i].mem);
  } else {    // WebPDecode, WebPIDecode
    WebPDecoderConfig c; Plane q[4] = {{0}}; int ow = w, oh = h;
    if (options(&c, &t, w, h)) {
      scaling = c.options.use_scaling;
      const int size = out_size(&c, &ow, &oh), ext = b8(&t) & 1; sink = WebPValidateDecoderConfig(&c);
      if (size && ext && w > 0) external(&c.output, q, &t, ow, oh);
      if (size || !c.options.use_scaling) {
        if (what < 6) { if (WebPDecode(d, n, &c) == VP8_STATUS_OK) read_buffer(&c.output, c.output.height); }
        else feed(WebPIDecode(what == 6 ? NULL : d, what == 6 ? 0 : n < 30 ? n : 30, &c), d, n, &t);
      }
      WebPFreeDecBuffer(&c.output);
    }
    for (int i = 0; i < 4; ++i) free(q[i].mem);
  }
  fail_at = -1; free(d); return 0;
}

// Half of the mutations are of the options only.
size_t LLVMFuzzerMutate(uint8_t* d, size_t n, size_t max);
size_t LLVMFuzzerCustomMutator(uint8_t* d, size_t n, size_t max, unsigned seed) {
  if (max < 2 * TAIL) return n;
  if (n < TAIL) { memset(d + n, 0, TAIL - n); n = TAIL; }
  srand(seed);
  uint8_t tail[TAIL]; memcpy(tail, d + n - TAIL, TAIL);
  const int k = rand() % 8;
  if (k < 4) for (int i = k == 0 ? TAIL : 1 + rand() % 4; i > 0; --i) tail[k == 0 ? i - 1 : rand() % TAIL] = rand();
  size_t m = n - TAIL; if (k >= 3) m = LLVMFuzzerMutate(d, m, max - TAIL);
  memcpy(d + m, tail, TAIL); return m + TAIL;
}
