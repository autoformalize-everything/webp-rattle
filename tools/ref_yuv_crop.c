// Reference for the cropping and no-filter paths of the lossy decoder (tools/test_lossy_crop.py):
// libwebp's WebPDecode into MODE_YUVA with options.use_cropping and options.bypass_filtering, on
// its plain C paths, as tools/ref_decode's mode `yuv` but for the options.
//
//   ref_yuv_crop X Y W H BYPASS IN.webp OUT
//
// X Y W H is the crop window (W = 0: no cropping), BYPASS is 0 or 1 (bypass_filtering).
// OUT: "OK <width> <height>\n" then the Y plane (width*height), U and V ((width+1)/2 *
// (height+1)/2 each) and A (width*height) of the window, or "ERR <VP8StatusCode>\n".
// Build: tools/build_ref_yuv_crop.sh (into runs_tmp/).
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "webp/decode.h"

typedef int (*VP8CPUInfo)(int feature);
extern VP8CPUInfo VP8GetCPUInfo;

int main(int argc, char** argv) {
  if (argc != 8) {
    fprintf(stderr, "usage: ref_yuv_crop X Y W H BYPASS IN.webp OUT\n");
    return 2;
  }
  VP8GetCPUInfo = NULL;
  FILE* f = fopen(argv[6], "rb");
  if (f == NULL) { fprintf(stderr, "cannot read %s\n", argv[6]); return 2; }
  fseek(f, 0, SEEK_END);
  long n = ftell(f);
  fseek(f, 0, SEEK_SET);
  uint8_t* data = (uint8_t*)malloc(n > 0 ? (size_t)n : 1);
  if (n > 0 && fread(data, 1, (size_t)n, f) != (size_t)n) return 2;
  fclose(f);
  size_t size = (size_t)n;
  FILE* out = fopen(argv[7], "wb");
  if (out == NULL) { fprintf(stderr, "cannot write %s\n", argv[7]); return 2; }

  WebPDecoderConfig config;
  if (!WebPInitDecoderConfig(&config)) return 2;
  VP8StatusCode st = WebPGetFeatures(data, size, &config.input);
  if (st == VP8_STATUS_OK) {
    config.output.colorspace = MODE_YUVA;
    config.options.use_threads = 0;
    if (atoi(argv[3]) != 0) {
      config.options.use_cropping = 1;
      config.options.crop_left = atoi(argv[1]);
      config.options.crop_top = atoi(argv[2]);
      config.options.crop_width = atoi(argv[3]);
      config.options.crop_height = atoi(argv[4]);
    }
    config.options.bypass_filtering = atoi(argv[5]);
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
  fclose(out);
  free(data);
  return 0;
}
