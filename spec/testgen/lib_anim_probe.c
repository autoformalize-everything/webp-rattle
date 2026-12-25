// Values of libwebp's own static functions `BlendPixelNonPremult`, `BlendPixelRowNonPremult` and
// `IsKeyFrame` (src/demux/anim_decode.c, included as source), for spec/testgen/gen_anim_quirks.py:
// the expected values of the formula tests of spec/proofs/AnimQuirksTests.antt.
//
//   lib_anim_probe alpha  SA DA ...        -> blend_a of BlendPixelNonPremult for each pair
//   lib_anim_probe color  SC SA DC DA ...  -> the blended red channel for each quadruple
//   lib_anim_probe byte   C SC SA DC DA ...-> channel C (0..3) after BlendPixelRowNonPremult
//   lib_anim_probe key                     -> IsKeyFrame over its 128 cases, in the order of
//                                             gen_anim_quirks.py (see `key_cases` there)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../../libwebp/src/demux/anim_decode.c"

static uint32_t Pack(int r, int g, int b, int a) {
  return (uint32_t)r | ((uint32_t)g << 8) | ((uint32_t)b << 16) | ((uint32_t)a << 24);
}

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  if (!strcmp(argv[1], "alpha")) {
    for (int i = 2; i + 1 < argc; i += 2) {
      const int sa = atoi(argv[i]), da = atoi(argv[i + 1]);
      printf("%u\n", BlendPixelNonPremult(Pack(0, 0, 0, sa), Pack(0, 0, 0, da)) >> 24);
    }
  } else if (!strcmp(argv[1], "color")) {
    for (int i = 2; i + 3 < argc; i += 4) {
      const int sc = atoi(argv[i]), sa = atoi(argv[i + 1]), dc = atoi(argv[i + 2]), da = atoi(argv[i + 3]);
      printf("%u\n", BlendPixelNonPremult(Pack(sc, 0, 0, sa), Pack(dc, 0, 0, da)) & 0xff);
    }
  } else if (!strcmp(argv[1], "byte")) {
    for (int i = 2; i + 4 < argc; i += 5) {
      const int c = atoi(argv[i]);
      const int sc = atoi(argv[i + 1]), sa = atoi(argv[i + 2]), dc = atoi(argv[i + 3]), da = atoi(argv[i + 4]);
      // channel c holds (sc, dc); for c = 3 it is the alpha itself
      uint32_t src = (c == 3) ? Pack(0, 0, 0, sa) : (Pack(0, 0, 0, sa) | ((uint32_t)sc << (8 * c)));
      const uint32_t dst = (c == 3) ? Pack(0, 0, 0, da) : (Pack(0, 0, 0, da) | ((uint32_t)dc << (8 * c)));
      BlendPixelRowNonPremult(&src, &dst, 1);
      printf("%u\n", (src >> (8 * c)) & 0xff);
    }
  } else if (!strcmp(argv[1], "key")) {
    // canvas 4 x 2; bits of n: first, has_alpha, no_blend, covers, prev_disposed, prev_covers, prev_key
    for (int n = 0; n < 128; ++n) {
      WebPIterator curr, prev;
      memset(&curr, 0, sizeof(curr));
      memset(&prev, 0, sizeof(prev));
      curr.frame_num = (n & 1) ? 1 : 2;
      curr.has_alpha = (n >> 1) & 1;
      curr.blend_method = ((n >> 2) & 1) ? WEBP_MUX_NO_BLEND : WEBP_MUX_BLEND;
      curr.width = ((n >> 3) & 1) ? 4 : 2;
      curr.height = 2;
      prev.dispose_method = ((n >> 4) & 1) ? WEBP_MUX_DISPOSE_BACKGROUND : WEBP_MUX_DISPOSE_NONE;
      prev.width = 4;
      prev.height = ((n >> 5) & 1) ? 2 : 1;
      printf("%d\n", IsKeyFrame(&curr, &prev, (n >> 6) & 1, 4, 2));
    }
  } else {
    return 2;
  }
  return 0;
}
