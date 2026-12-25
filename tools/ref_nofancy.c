// Reference for testing the port's point-sampling output (io_dec.c EmitSampledRGB, with
// yuv.c WebPSamplerProcessPlane and YuvToRgbaRow), which the default config never reaches:
// libwebp, plain-C paths, WebPDecode into MODE_RGBA with options.no_fancy_upsampling = 1.
//
//   ref_nofancy IN.webp OUT    "OK <width> <height>\n" then width*height*4 bytes of RGBA, or
//                              "ERR <VP8StatusCode>\n"
//
// `webp_cli yuv2rgba IN.yuv OUT EXTRA nofancy` writes the same from the planes that
// `ref_decode yuv` wrote for a lossy file.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include "webp/decode.h"

typedef int (*VP8CPUInfo)(int feature);
extern VP8CPUInfo VP8GetCPUInfo;

int main(int argc, char** argv) {
  if (argc != 3) {
    fprintf(stderr, "usage: ref_nofancy IN.webp OUT\n");
    return 2;
  }
  VP8GetCPUInfo = NULL;
  FILE* f = fopen(argv[1], "rb");
  if (f == NULL) return 2;
  fseek(f, 0, SEEK_END);
  long n = ftell(f);
  fseek(f, 0, SEEK_SET);
  uint8_t* data = (uint8_t*)malloc(n > 0 ? (size_t)n : 1);
  if (n > 0 && fread(data, 1, (size_t)n, f) != (size_t)n) return 2;
  fclose(f);
  FILE* out = fopen(argv[2], "wb");
  if (out == NULL) return 2;

  WebPDecoderConfig config;
  if (!WebPInitDecoderConfig(&config)) return 2;
  VP8StatusCode st = WebPGetFeatures(data, (size_t)n, &config.input);
  if (st == VP8_STATUS_OK) {
    config.output.colorspace = MODE_RGBA;
    config.options.no_fancy_upsampling = 1;
    st = WebPDecode(data, (size_t)n, &config);
  }
  if (st != VP8_STATUS_OK) {
    fprintf(out, "ERR %d\n", (int)st);
  } else {
    const WebPRGBABuffer* const b = &config.output.u.RGBA;
    fprintf(out, "OK %d %d\n", config.output.width, config.output.height);
    for (int y = 0; y < config.output.height; ++y) {
      fwrite(b->rgba + (size_t)y * b->stride, 1, (size_t)config.output.width * 4, out);
    }
  }
  WebPFreeDecBuffer(&config.output);
  fclose(out);
  free(data);
  return 0;
}
