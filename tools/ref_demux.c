// Reference dump of what libwebp's demuxer finds in a file, for testing the Rattle port of
// src/demux/demux.c without any decoding: `webp_cli demux IN OUT` writes the same text.
//
//   ref_demux IN.webp OUT
//
// For WebPDemux and then for WebPDemuxPartial: the state, the six WebPDemuxGetI values, every
// frame through the frame iterator (forwards with WebPDemuxGetFrame / WebPDemuxNextFrame, then
// the last frame with number 0 and backwards with WebPDemuxPrevFrame), and the ICCP, EXIF, XMP
// and ANIM chunks through the chunk iterator (forwards, then the last and backwards).
// Offsets are from the start of the file.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "webp/demux.h"

static void DumpFrame(FILE* out, const WebPIterator* it, const uint8_t* data) {
  fprintf(out, "frame %d/%d x=%d y=%d w=%d h=%d dur=%d dispose=%d blend=%d complete=%d alpha=%d off=%zu size=%zu\n",
          it->frame_num, it->num_frames, it->x_offset, it->y_offset, it->width, it->height,
          it->duration, (int)it->dispose_method, (int)it->blend_method, it->complete, it->has_alpha,
          (size_t)(it->fragment.bytes - data), it->fragment.size);
}

static void DumpChunk(FILE* out, const WebPChunkIterator* it, const uint8_t* data) {
  fprintf(out, "chunk %d/%d off=%zu size=%zu\n", it->chunk_num, it->num_chunks,
          (size_t)(it->chunk.bytes - data), it->chunk.size);
}

static void Dump(FILE* out, const char* name, WebPDemuxer* dmux, int state, const uint8_t* data) {
  static const char* const kTags[4] = {"ICCP", "EXIF", "XMP ", "ANIM"};
  fprintf(out, "%s %s state=%d\n", name, dmux != NULL ? "OK" : "NULL", state);
  if (dmux == NULL) return;
  fprintf(out, "flags=%u canvas=%ux%u loop=%u bgcolor=%u frames=%u\n",
          WebPDemuxGetI(dmux, WEBP_FF_FORMAT_FLAGS), WebPDemuxGetI(dmux, WEBP_FF_CANVAS_WIDTH),
          WebPDemuxGetI(dmux, WEBP_FF_CANVAS_HEIGHT), WebPDemuxGetI(dmux, WEBP_FF_LOOP_COUNT),
          WebPDemuxGetI(dmux, WEBP_FF_BACKGROUND_COLOR), WebPDemuxGetI(dmux, WEBP_FF_FRAME_COUNT));
  {
    WebPIterator it;
    if (WebPDemuxGetFrame(dmux, 1, &it)) {
      do { DumpFrame(out, &it, data); } while (WebPDemuxNextFrame(&it));
    }
    fprintf(out, "backwards\n");
    if (WebPDemuxGetFrame(dmux, 0, &it)) {
      do { DumpFrame(out, &it, data); } while (WebPDemuxPrevFrame(&it));
    }
    WebPDemuxReleaseIterator(&it);
  }
  for (int t = 0; t < 4; ++t) {
    WebPChunkIterator it;
    fprintf(out, "chunks %s\n", kTags[t]);
    if (WebPDemuxGetChunk(dmux, kTags[t], 1, &it)) {
      do { DumpChunk(out, &it, data); } while (WebPDemuxNextChunk(&it));
    }
    fprintf(out, "backwards\n");
    if (WebPDemuxGetChunk(dmux, kTags[t], 0, &it)) {
      do { DumpChunk(out, &it, data); } while (WebPDemuxPrevChunk(&it));
    }
    WebPDemuxReleaseChunkIterator(&it);
  }
}

int main(int argc, char** argv) {
  if (argc != 3) {
    fprintf(stderr, "usage: ref_demux IN.webp OUT\n");
    return 2;
  }
  FILE* f = fopen(argv[1], "rb");
  if (f == NULL) return 2;
  fseek(f, 0, SEEK_END);
  long n = ftell(f);
  fseek(f, 0, SEEK_SET);
  uint8_t* buf = (uint8_t*)malloc(n > 0 ? (size_t)n : 1);
  if (n > 0 && fread(buf, 1, (size_t)n, f) != (size_t)n) return 2;
  fclose(f);
  FILE* out = fopen(argv[2], "wb");
  if (out == NULL) return 2;

  WebPData wd;
  wd.bytes = buf;
  wd.size = (size_t)n;
  {
    WebPDemuxer* dmux = WebPDemux(&wd);
    Dump(out, "full", dmux, dmux != NULL ? 2 : -1, buf);
    WebPDemuxDelete(dmux);
  }
  {
    WebPDemuxState state;
    WebPDemuxer* dmux = WebPDemuxPartial(&wd, &state);
    Dump(out, "partial", dmux, (int)state, buf);
    WebPDemuxDelete(dmux);
  }
  fclose(out);
  free(buf);
  return 0;
}
