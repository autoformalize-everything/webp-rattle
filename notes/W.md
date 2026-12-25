# Notes of W: container, output stage, demuxer, animation (`dsp_yuv`, `dec_webp`, `demux`, `cli`)

Status (2026-12-18): the port is complete for what was asked, builds, runs on the real `dec_vp8`
and `dec_vp8l` (no stub is left), and agrees with libwebp on every file of the three corpora in
all three modes. No functional contracts or proofs were written.

## What is there

| Crate | C files | Lines (`.rt`, with comments) | Code lines | `bazel build` |
|---|---|---|---|---|
| `dsp_yuv` | `dsp/yuv.h`, `dsp/yuv.c`, `dsp/upsampling.c`, `dsp/alpha_processing.c` (the plain C functions that the RGBA output reaches) | 268 | 167 | passes |
| `dec_webp` | `dec/webp_dec.c`, `dec/io_dec.c`, `dec/buffer_dec.c`, with the constants of `webp/format_constants.h` and four helpers of `utils/utils.{h,c}` | 1,393 | 888 | passes |
| `demux` | `demux/demux.c`, `demux/anim_decode.c` | 1,733 | 1,250 | passes |
| `cli` | test program `webp_cli`, `proved = False`, `o3 = True` | 374 (`src/main.rs`) | | builds |

No `unsafe`, no `proved = False` on a library, no hand-written proof, no `wrapping_*` except the
two places where the C wraps (below). Every library crate built and verified on its first build;
each takes under 10 s.

Deps: `dsp_yuv` -> std; `dec_webp` -> `dec_common`, `dec_vp8`, `dec_vp8l`, `dsp_yuv`;
`demux` -> `dec_common`, `dec_webp`; `cli` -> `dec_common`, `dec_webp`, `demux`.

`dec_common` was not changed. Nothing outside my crates, `tools/` and this file was edited.

Tools (mine, in `tools/`):
- `test_all.sh`, `test_one.sh`: `ref_decode` against `webp_cli` over directories, `xargs -P 32`,
  modes `still anim info` (and `demux` on request); prints every file that differs or aborts,
  with totals; all results in `runs_tmp/test_all.results`.
- `ref_demux.c`, `ref_nofancy.c`, `build_ref_extra.sh`: two more reference programs built from
  the libwebp checkout into `runs_tmp/`. `ref_demux` dumps what `WebPDemux` and
  `WebPDemuxPartial` find (state, the six `WebPDemuxGetI` values, every frame through the frame
  iterator forwards and backwards, the ICCP/EXIF/XMP/ANIM chunks through the chunk iterator);
  `webp_cli demux` writes the same text. `ref_nofancy` is `WebPDecode` with
  `no_fancy_upsampling`.
- `test_output_stage.sh`: `io_dec` + `dsp_yuv` without the lossy decoder (below).
- `mutate_container.py`, `mutate_anim.py`: make malformed containers and animations from corpus
  files (run with `uv run --no-project`).

## Test results

All with `.out-W/bin/cli/webp_cli` built from the tree as it was at 21:25 (`dec_vp8l` of 21:24,
`dec_vp8` of 21:13), `TMPDIR` on a local disk.

`tools/test_all.sh -m "still anim info demux"` on the three corpora (131 + 7,274 + 36 files):

| Mode | Files | Identical | Different | Aborted | Timeout | Skipped (> 2^24 px) |
|---|---|---|---|---|---|---|
| still | 7,441 | 7,432 | 0 | 0 | 0 | 9 |
| anim | 7,441 | 7,432 | 0 | 0 | 0 | 9 |
| info | 7,441 | 7,441 | 0 | 0 | 0 | 0 |
| demux | 7,441 | 7,441 | 0 | 0 | 0 | 0 |

Per corpus, still and anim alike: `libwebp-test-data` 130 identical + 1 skipped, `fuzz/corpus/diff`
7,267 + 7, `fuzz/repro` 35 + 1. What libwebp says on these files (so that "identical" can be
weighed): still: 2,883 OK, 1,527 status 3, 2,468 status 4, 594 status 7; anim: 4,584 OK (frames
compared byte for byte, a `FAIL` line included), 2,888 `ERR`; info: 7,033 OK, 417 status 3, 22
status 7; demux: 4,609 complete, 96 more with a demuxer from `WebPDemuxPartial` only, the rest
NULL. (These counts are of 7,472 files: they were taken with the 31 files of the test data's
`.git` still in the list, which are all rejected.)

The skip rule: `still` and `anim` are skipped for both programs when `ref_decode info` says
width * height > 2^24 (`info` and `demux` are not skipped). The nine files: `bryce.webp`
(11158 x 2156) of the test data, `overflow-anim.webp` (32768 x 32768) of
`repro/image-webp-canvas-overflow`, and `051edde4..`, `130de54a..`, `56c08387..`, `a404e8b5..`,
`cd24c358..`, `df4300a9..`, `f1dd069f..` of the fuzz corpus. I ran these nine once by hand, one
at a time, in both modes: all 18 outputs are identical too.

More malformed input than the corpora hold (the seeds are corpus files under 40 kB, those with
VP8X, ALPH or ANMF four times as often):

| Input | Files | info | demux | anim | still |
|---|---|---|---|---|---|
| `mutate_container.py`, seed 1 | 30,000 | 30,000 same | 30,000 same | 29,923 same, 77 skipped | 29,923 same, 77 skipped |
| `mutate_anim.py`, seed 7 | 12,000 | 12,000 same | 12,000 same | 11,978 same, 22 skipped | 11,978 same, 22 skipped |

No difference, no abort. Of the 30,000, libwebp decodes 2,434 as a still and 3,676 as an
animation, and `WebPDemuxPartial` gives a demuxer in a partial state for 2,797; of the 12,000,
4,061 are animations that libwebp plays.

`tools/test_output_stage.sh` (the planes of `ref_decode yuv` through `WebPDecParams`' hooks, in
the row batches that the lossy decoder makes for filter delays 0, 2 and 8): 1,880 lossy files
that libwebp decodes (with and without alpha) x 3 delays x {fancy upsampler against
`ref_decode still`, point sampling against `ref_nofancy`} = 11,280 cases, all identical.

## Integration with the decoders below

Both are the real crates; `dec_webp/src/stub_dec.rt` is deleted. `dec_webp` calls exactly the
PORTING.md signatures: `dec_vp8::{vp8_get_info, VP8Decoder::new, vp8_get_headers, vp8_decode}`
with `dec.alpha_data` and `dec.status` as fields, and `dec_vp8l::{vp8l_check_signature,
vp8l_get_info, VP8LDecoder::new, vp8l_decode_header, vp8l_decode_image}` with `dec.status`. No
signature had to change on my side.

## Interface as it ended up

```rattle
// dec_webp (re-exported at the crate root)
pub struct WebPBitstreamFeatures { pub width: usize, pub height: usize, pub has_alpha: bool,
                                   pub has_animation: bool, pub format: u32 } // 0 mixed, 1 lossy, 2 lossless
pub struct WebPDecoderConfig { pub input: WebPBitstreamFeatures, pub output: WebPDecBuffer,
                               pub is_external_memory: bool }
pub struct WebPDecParams { pub output: WebPDecBuffer, pub is_external_memory: bool, .. } // impl VP8IoHooks
pub fn webp_get_info(data: &[u8]) -> Option<(usize, usize)>;                                  // WebPGetInfo
pub fn webp_get_features(data: &[u8], features: &mut WebPBitstreamFeatures) -> VP8StatusCode; // WebPGetFeatures
pub fn webp_decode(data: &[u8], config: &mut WebPDecoderConfig) -> VP8StatusCode;             // WebPDecode
pub fn webp_decode_rgba(data: &[u8]) -> Result<WebPDecBuffer, VP8StatusCode>;                 // what `ref_decode still` does
// dec_webp::webp_dec, also public: parse_riff, parse_vp8x, parse_optional_chunks, parse_vp8_header,
//   parse_headers_internal, webp_parse_headers, WebPHeaderStructure<'a>, decode_into, get_features
// dec_webp::io_dec: custom_setup, custom_put, custom_teardown, emit_fancy_rgb, emit_sampled_rgb,
//   emit_alpha_rgb, get_alpha_source_row, OutputFunc, OutputAlphaFunc
// dec_webp::buffer_dec: webp_allocate_dec_buffer, allocate_buffer, check_dec_buffer,
//   webp_free_dec_buffer, min_buffer_size, k_mode_bpp
// dec_webp::format_constants, dec_webp::utils (get_le16/24/32, has_tag, check_size_overflow,
//   check_size_arguments_overflow, check_stride)

// demux (re-exported at the crate root)
pub fn webp_demux<'a>(data: &'a [u8]) -> Option<WebPDemuxer<'a>>;                                  // WebPDemux
pub fn webp_demux_partial<'a>(data: &'a [u8], state: &mut WebPDemuxState) -> Option<WebPDemuxer<'a>>; // WebPDemuxPartial
pub fn webp_demux_get_i(dmux: &WebPDemuxer<'_>, feature: WebPFormatFeature) -> u32;                // WebPDemuxGetI
pub fn webp_demux_get_frame(dmux: &WebPDemuxer<'_>, frame_number: usize, iter: &mut WebPIterator) -> bool;
pub fn webp_demux_next_frame(dmux: &WebPDemuxer<'_>, iter: &mut WebPIterator) -> bool;
pub fn webp_demux_prev_frame(dmux: &WebPDemuxer<'_>, iter: &mut WebPIterator) -> bool;
// demux::demux, also public: webp_demux_get_chunk / _next_chunk / _prev_chunk with WebPChunkIterator
//   (the fourcc is a [u8; 4]), and every parsing function of demux.c under its snake_case name
pub struct WebPAnimInfo { pub canvas_width: u32, pub canvas_height: u32, pub loop_count: u32,
                          pub bgcolor: u32, pub frame_count: u32 }
pub struct WebPAnimDecoder<'a> { pub info: WebPAnimInfo, pub curr_frame: Vec<u8>, .. }
pub fn webp_anim_decoder_new<'a>(webp_data: &'a [u8]) -> Option<WebPAnimDecoder<'a>>;  // WebPAnimDecoderNew(data, NULL)
pub fn webp_anim_decoder_get_info(dec: &WebPAnimDecoder<'_>) -> WebPAnimInfo;
pub fn webp_anim_decoder_has_more_frames(dec: &WebPAnimDecoder<'_>) -> bool;
pub fn webp_anim_decoder_get_next(dec: &mut WebPAnimDecoder<'_>) -> Option<i32>;  // the timestamp; the canvas is dec.curr_frame
pub fn webp_anim_decoder_reset(dec: &mut WebPAnimDecoder<'_>);

// dsp_yuv
yuv::{vp8_yuv_to_r, vp8_yuv_to_g, vp8_yuv_to_b, vp8_yuv_to_rgb, vp8_yuv_to_rgba, yuv_to_rgba_row,
      webp_sampler_process_plane, mult_hi, vp8_clip8}
upsampling::{upsample_rgba_line_pair, load_uv}
alpha_processing::dispatch_alpha
```

`webp_cli still|anim|info IN OUT` writes what `ref_decode` writes. Two more modes are for tests:
`demux IN OUT` (what `ref_demux` writes) and `yuv2rgba IN.yuv OUT [EXTRA [nofancy]]`.

## What differs from the C

The crate roots and module headers say this where it applies; this is the whole list.

Pointers and data structures:
1. A pointer into the file is the input slice and an offset. A `(data, data_size)` pair that the
   C advances together is the slice and one `pos` (`*data_size` is `data.len() - pos`).
   `WebPHeaderStructure::alpha_data` is `Option<usize>`, `WebPIterator::fragment` and
   `WebPChunkIterator::chunk` are an offset and a size, `ChunkData` already was.
2. `ParseHeadersInternal`'s five nullable out-pointers (`width`, `height`, `has_alpha`,
   `has_animation`, `format`) are the fields of one `&mut WebPBitstreamFeatures`; `headers` is an
   `Option<&mut WebPHeaderStructure>`. Its label `ReturnWidthHeight` is the function
   `return_width_height`, called at each `goto`.
3. `WebPDecParams` owns the `WebPDecBuffer` during a decode (`webp_decode` moves it in from the
   config and back with `std::mem::swap`), where the C holds a pointer to `config->output`.
4. `is_external_memory` is a field of `WebPDecoderConfig` and `WebPDecParams`, beside the
   buffer, because `dec_common::WebPDecBuffer` has none. The C's `private_memory == NULL` is
   `rgba.is_empty()` and `u.RGBA.size` is `rgba.len()`.
5. Function pointers: `p->emit` / `p->emit_alpha` are the enums `OutputFunc` / `OutputAlphaFunc`
   and a `match`; `WebPInitCustomIo` is `impl VP8IoHooks for WebPDecParams`; the dsp tables
   (`WebPUpsamplers[]`, `WebPSamplers[]`, `WebPDispatchAlpha`) are direct calls of the RGBA
   entry; `kMasterChunks` (tag, `parse`, `valid`) is the enum `MasterChunk` and two matches; the
   animation decoder's `blend_func` is always `BlendPixelRowNonPremult`.
6. The demuxer's linked lists `frames` and `chunks` (with tail pointers) are `Vec`s; `f->next !=
   NULL` is `i + 1 < frames.len()`. A `switch` whose cases `goto` into `default` (`StoreFrame`'s
   `Done`, `ParseVP8XChunks`' `Skip`) is an `if` chain that sets a flag for the label.
7. The iterators' `private_` (a pointer to the demuxer) is an argument `dmux` of
   `webp_demux_next_frame` etc. `WebPDemuxReleaseIterator`, `WebPDemuxDelete`,
   `WebPAnimDecoderDelete` have nothing to do and do not exist.
8. `UPSAMPLE_FUNC` and `ROW_FUNC` are written out for `VP8YuvToRgba` and step 4.
   `UpsampleRgbaLinePair`'s `bottom_y == NULL` is an `Option`; its two output rows are two
   offsets in one buffer.

Behaviour that is not the C's, all unobservable in the three modes:
9. `EmitAlphaRGB` / `GetAlphaSourceRow`: the C steps `io->a` back one row (`*alpha -=
   io->width`) to redo the row that the fancy upsampler held back. The `a` of `VP8IoHooks::put`
   starts at the current row, so `emit_alpha_rgb` keeps the last alpha row of each call in a new
   field `WebPDecParams::tmp_a` and reads it instead. Same bytes: the C's alpha window always
   keeps that row, and a row once given does not change (no alpha dithering).
10. `WebPAnimDecoderGetNext` decodes straight into the canvas (`buf->rgba = curr_frame +
    out_offset`, external memory). `WebPDecBuffer` owns its bytes, so `webp_anim_decoder_get_next`
    copies the `size` bytes of the canvas from `out_offset` (or as many as the canvas has) into
    the buffer, calls `webp_decode` with `is_external_memory`, and copies them back, also when
    decoding failed (the C leaves partly decoded rows in the canvas). One extra copy in and out
    of the frame's rows per frame.
11. In the same function: if a decoded frame's last row ended past the copied region, the port
    panics ("libwebp decodes this frame past the end of the canvas"), since the C would have
    written outside its allocation. It cannot happen as far as I can see (the demuxer checks
    every frame against the canvas with the bitstream's own size) and never did in testing.
12. Allocation: a failing `malloc` aborts in Rattle, so `VP8_STATUS_OUT_OF_MEMORY` and the
    demuxer's `PARSE_ERROR` for a NULL from the allocator are not returned for that reason. The
    *size limit* of `WebPSafeMalloc` / `WebPSafeCalloc` (`WEBP_MAX_ALLOCABLE_MEMORY` = 2^34) is
    ported (`check_size_arguments_overflow`) and gives `OutOfMemory` in `allocate_buffer` and
    `None` in `webp_anim_decoder_new`; no input can reach either (RGBA is at most 2^30 bytes, a
    canvas less than 2^34).
13. `CustomSetup`'s scratch rows and the buffers of `AllocateBuffer` are zeroed; the C's
    `WebPSafeMalloc` leaves them uninitialized. Every byte is written before it is read.
14. `AddFrame` always succeeds, see "Suspected libwebp bugs" 1.
15. `webp_decode` returns `InvalidParam` for `WebPCspMode::Bgra` (only RGBA is ported). No
    `WebPDecoderOptions`: the config asks for nothing, the branches on options are comments.
16. `FindBlendRangeAtRow` sets the `left` of an empty range to 0 where the C sets -1 (never read).
17. `webp_demux_partial` always writes `*state` (the C takes NULL). `WebPDemuxInternal`'s ABI
    version check and its NULL checks are gone; `data.len() == 0` remains.
18. `IsValidSimpleFormat` reads `dmux.frames[0]` where the C dereferences `dmux->frames` without
    a NULL test; a frame is always there when that line is reached (the state is past
    `PARSING_HEADER` only after `ParseSingleImage` added it).
19. Types: sizes and counts are `usize`, flags `bool`; `canvas_width` / `canvas_height` of the
    demuxer are `i32` (they start at -1); `WebPDemuxState` is an enum without numbers (the test
    program prints -1, 0, 1, 2).
20. `assert`s of the C are not checked (libwebp is built without them), except the two that
    became panics: 11 above, and `custom_put` with `emit` still `Null` ("put before setup").

Where the C's unsigned arithmetic wraps and the port says so: `check_size_arguments_overflow`
(`nmemb * size` in `uint64_t`, as `CheckSizeArgumentsOverflow`), and the timestamp in
`webp_anim_decoder_get_next` (`prev_frame_timestamp + duration` in `uint32_t`, then to `int`).

Not ported, as PORTING.md says, plus: `EmitYUV` and everything YUV or rescaled in `io_dec.c`;
the other color spaces and `WebPDecode*Into`; premultiplication (`MODE_RGBA` is not a
premultiplied mode, so `WebPApplyAlphaMultiply` is never called, and the animation decoder
blends non-premultiplied); `BlendPixelPremult`; `WebPAnimDecoderOptions` (RGBA, no threads);
`DispatchAlphaToGreen_C`, `ExtractAlpha_C`, `ExtractGreen_C` (nothing of mine calls them; I had
ported them and took them out again rather than leave untested code).

`EmitSampledRGB` (with `WebPSamplerProcessPlane`, `YuvToRgbaRow`) is ported although no decoder
reaches it: `webp_io_init_from_options` always turns fancy upsampling on. It is tested through
`webp_cli yuv2rgba .. nofancy` only.

## libwebp's choices that the port reproduces (checked on the repro inputs)

All of `fuzz/repro` is identical in every mode, so these FINDINGS.md items behave as in libwebp:
- 5, nested chunks in ANMF: `ParseAnimationFrame` leaves the read position after the frame's
  image chunks, not at the end of the ANMF payload, and `ParseVP8XChunks` goes on from there
  (`repro/nested-anmf/0f53f2e0..webp`: 16 frames).
- 6, the ANMF's width and height are only tested against `MAX_IMAGE_AREA`; `SetFrameInfo` then
  overwrites them with the bitstream's (`repro/libwebp-anim-frame-size-mismatch`).
- 7, `ParseSingleImage` drops the ALPH chunk when the VP8X alpha flag is off, while `WebPDecode`
  uses it (`repro/libwebp-alpha-flag-inconsistency`).
- 9, `DecodeInto` gives the decoder the file from the bitstream to its end, not the chunk
  (`repro/libwebp-reads-past-chunk`).
- 11, `webp_dec.c` wants a VP8X payload of exactly 10 bytes, `demux.c` accepts 10 or more, and
  `WebPAnimDecoderNew` asks `WebPGetFeatures` first (`repro/vp8x-oversized`).
- 12, `IsKeyFrame` trusts `has_alpha` (`repro/libwebp-anim-alpha-hint`).
Also as in the C: a frame's stored chunk size includes the padding byte; `*headers = hdrs` in
`ParseHeadersInternal` clears `headers->have_all_data`; a second ANIM chunk is skipped and not
stored; RIFF size against file size (`ParseRIFF` with `have_all_data`, `ReadHeader` cutting the
buffer at the RIFF end).

## Suspected libwebp bugs

Neither has an input that shows a wrong result; both are from reading the code.

1. `demux.c:193`, `AddFrame`: `last_frame = *dmux->frames_tail` is always NULL, because
   `frames_tail` points at the `next` field of the last frame (or at `dmux->frames` while the
   list is empty). So `if (last_frame != NULL && !last_frame->complete) return 0;` never fires,
   and the callers' "last frame was left incomplete" branches are dead. No effect on results that
   I can find: a frame after an incomplete one is refused later by `IsValidExtendedFormat`, and
   on complete data an incomplete frame is already an error.
2. `anim_decode.c:381`: `buf->size = iter.height * stride` with `buf->rgba = curr_frame +
   out_offset`. For a frame with `x_offset > 0` that reaches the bottom of the canvas this claims
   `x_offset * 4` bytes more than the canvas has from that address. Nothing writes there (a row
   is `width * 4` bytes), so it is a wrong size given to `CheckDecBuffer`, not an overflow.

## Found in other crates

- `dec_vp8l/src/vp8l_dec.rt:1429` (`shift_window_32b`, `*last_cached -= shift_pixels`):
  "attempt to subtract with overflow" on `libwebp-test-data/lossless_big_random_alpha.webp`
  (still and anim) and `fuzz/corpus/diff/997d6555bd6d8babcd01da799902a4cb131ebb45` (still), with
  `dec_vp8l` as of 21:11. In the C, `last_cached` is only kept up to date when there is a color
  cache; without one it stays behind `src`, and `ShiftWindow32b` moves that pointer to before
  `data` without ever reading through it. Gone with `dec_vp8l` as of 21:24; all three cases are
  identical now.
- Nothing found in `dec_vp8`.

## Pitfalls

- A Rattle panic ends the program with status 132 (SIGILL, the shell says "Illegal
  instruction"); stderr has `panicked at CRATE/src/FILE.rt:LINE:COL` and the reason, which says
  whose crate it is.
- `.bazelrc` has a `--disk_cache` that all output bases share: someone else's crate "builds" in
  0.3 s under your output base. That is a cache hit of their verified build, not a skipped check.
- A C pointer that is moved out of its buffer and never read there (`last_cached` above,
  `alpha -= io->width`) is an index that aborts or a slice that cannot be stepped back. Look for
  these when a decoder passes rows through a trait.
- Test harness, not Rattle: `prog | tee >(head -n 1 > f) | sha256sum` gives random false
  differences and exit status 141, because `tee` dies of SIGPIPE when `head` leaves. Hash in one
  run and fetch the first line in a second run, for failures only.
- `find` on `libwebp-test-data` also finds its `.git` (31 files) and its reference images;
  `test_all.sh` leaves them out.
- These worked as in Rust and need no workaround: `Option<&mut Struct<'a>>` parameters,
  `Option<&[u8]>`, `std::mem::swap` of struct fields, borrowing two fields of one struct (one
  `&mut`), `vec![0u8; n]`, `.fill(0)`, `copy_from_slice`, a generic trait impl in another crate.

## Open

- Nothing is on a stub and no difference is unexplained.
- No contracts, no proofs (not asked yet).

## Not tested

- `webp_anim_decoder_reset` after frames were decoded, and `webp_demux_get_frame` with a number
  other than 0 and 1 (`next` / `prev` cover the rest of the walk).
- `webp_decode` with external memory that is too small, or with a wrong stride
  (`check_dec_buffer`'s `InvalidParam`), and `InvalidParam` for BGRA.
- The two size-limit paths of 12 above (unreachable).
- `webp_get_info` (a wrapper of `get_features`, which `info` mode tests).
- Files over 2^24 pixels beyond the nine named above; no input with a canvas near 2^32 pixels.
- The point-sampling output only through the test program, as said.
- Speed was not measured.
