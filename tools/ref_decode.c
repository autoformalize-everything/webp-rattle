// Reference decoder for testing the Rattle port: libwebp itself, plain-C code paths only
// (VP8GetCPUInfo = NULL, as `dwebp -noasm` does), no dithering, no threads.
//
//   ref_decode still IN.webp OUT    WebPDecode into MODE_RGBA (what WebPDecodeRGBA does)
//   ref_decode anim  IN.webp OUT    WebPAnimDecoder, MODE_RGBA
//   ref_decode info  IN.webp OUT    WebPGetFeatures
//   ref_decode yuv   IN.webp OUT    WebPDecode into MODE_YUVA (the planes before color conversion)
//
// OUT format (the Rattle CLI writes the same, so results are compared with cmp):
//   still: "OK <width> <height>\n" then width*height*4 bytes of RGBA, or "ERR <VP8StatusCode>\n"
//   anim:  "OK <canvas_width> <canvas_height> <loop_count> <bgcolor> <frame_count>\n", then per
//          frame "FRAME <timestamp>\n" and canvas_width*canvas_height*4 bytes; "FAIL\n" if a
//          frame fails to decode; "ERR\n" if WebPAnimDecoderNew fails
//   yuv:   "OK <width> <height>\n" then the Y plane (width*height), U and V ((width+1)/2 *
//          (height+1)/2 each) and A (width*height; 255 everywhere if the file has no alpha),
//          or "ERR <VP8StatusCode>\n"
//   info:  "OK <width> <height> <has_alpha> <has_animation> <format>\n" or "ERR <VP8StatusCode>\n"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "webp/decode.h"
#include "webp/demux.h"

typedef int (*VP8CPUInfo)(int feature);
extern VP8CPUInfo VP8GetCPUInfo;

static uint8_t* ReadFile(const char* path, size_t* size) {
  FILE* f = fopen(path, "rb");
  if (f == NULL) return NULL;
  fseek(f, 0, SEEK_END);
  long n = ftell(f);
  fseek(f, 0, SEEK_SET);
  uint8_t* buf = (uint8_t*)malloc(n > 0 ? (size_t)n : 1);
  if (n > 0 && fread(buf, 1, (size_t)n, f) != (size_t)n) { fclose(f); return NULL; }
  fclose(f);
  *size = (size_t)n;
  return buf;
}

int main(int argc, char** argv) {
  if (argc != 4) {
    fprintf(stderr, "usage: ref_decode still|anim|info|yuv IN.webp OUT\n");
    return 2;
  }
  VP8GetCPUInfo = NULL;
  size_t size = 0;
  uint8_t* data = ReadFile(argv[2], &size);
  if (data == NULL) { fprintf(stderr, "cannot read %s\n", argv[2]); return 2; }
  FILE* out = fopen(argv[3], "wb");
  if (out == NULL) { fprintf(stderr, "cannot write %s\n", argv[3]); return 2; }

  if (!strcmp(argv[1], "info")) {
    WebPBitstreamFeatures f;
    VP8StatusCode st = WebPGetFeatures(data, size, &f);
    if (st != VP8_STATUS_OK) fprintf(out, "ERR %d\n", (int)st);
    else fprintf(out, "OK %d %d %d %d %d\n", f.width, f.height, f.has_alpha, f.has_animation, f.format);
  } else if (!strcmp(argv[1], "still")) {
    WebPDecoderConfig config;
    if (!WebPInitDecoderConfig(&config)) return 2;
    VP8StatusCode st = WebPGetFeatures(data, size, &config.input);
    if (st == VP8_STATUS_OK) {
      config.output.colorspace = MODE_RGBA;
      config.options.use_threads = 0;
      st = WebPDecode(data, size, &config);
    }
    if (st != VP8_STATUS_OK) {
      fprintf(out, "ERR %d\n", (int)st);
    } else {
      fprintf(out, "OK %d %d\n", config.output.width, config.output.height);
      for (int y = 0; y < config.output.height; ++y) {
        fwrite(config.output.u.RGBA.rgba + (size_t)config.output.u.RGBA.stride * y, 1,
               (size_t)config.output.width * 4, out);
      }
    }
    WebPFreeDecBuffer(&config.output);
  } else if (!strcmp(argv[1], "yuv")) {
    WebPDecoderConfig config;
    if (!WebPInitDecoderConfig(&config)) return 2;
    VP8StatusCode st = WebPGetFeatures(data, size, &config.input);
    if (st == VP8_STATUS_OK) {
      config.output.colorspace = MODE_YUVA;
      config.options.use_threads = 0;
      st = WebPDecode(data, size, &config);
    }
    if (st != VP8_STATUS_OK) {
      fprintf(out, "ERR %d\n", (int)st);
    } else {
      const WebPYUVABuffer* const b = &config.output.u.YUVA;
      const int w = config.output.width, h = config.output.height;
      const int uv_w = (w + 1) / 2, uv_h = (h + 1) / 2;
      fprintf(out, "OK %d %d\n", w, h);
      for (int y = 0; y < h; ++y) fwrite(b->y + (size_t)b->y_stride * y, 1, (size_t)w, out);
      for (int y = 0; y < uv_h; ++y) fwrite(b->u + (size_t)b->u_stride * y, 1, (size_t)uv_w, out);
      for (int y = 0; y < uv_h; ++y) fwrite(b->v + (size_t)b->v_stride * y, 1, (size_t)uv_w, out);
      for (int y = 0; y < h; ++y) fwrite(b->a + (size_t)b->a_stride * y, 1, (size_t)w, out);
    }
    WebPFreeDecBuffer(&config.output);
  } else if (!strcmp(argv[1], "anim")) {
    WebPAnimDecoderOptions opts;
    if (!WebPAnimDecoderOptionsInit(&opts)) return 2;
    opts.color_mode = MODE_RGBA;
    opts.use_threads = 0;
    WebPData wd;
    wd.bytes = data;
    wd.size = size;
    WebPAnimDecoder* dec = WebPAnimDecoderNew(&wd, &opts);
    WebPAnimInfo info;
    if (dec == NULL || !WebPAnimDecoderGetInfo(dec, &info)) {
      fprintf(out, "ERR\n");
    } else {
      fprintf(out, "OK %u %u %u %u %u\n", info.canvas_width, info.canvas_height,
              info.loop_count, info.bgcolor, info.frame_count);
      while (WebPAnimDecoderHasMoreFrames(dec)) {
        uint8_t* buf;
        int ts;
        if (!WebPAnimDecoderGetNext(dec, &buf, &ts)) { fprintf(out, "FAIL\n"); break; }
        fprintf(out, "FRAME %d\n", ts);
        fwrite(buf, 1, (size_t)info.canvas_width * info.canvas_height * 4, out);
      }
    }
    if (dec != NULL) WebPAnimDecoderDelete(dec);
  } else {
    return 2;
  }
  fclose(out);
  free(data);
  return 0;
}
