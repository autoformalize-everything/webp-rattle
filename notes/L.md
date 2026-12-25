# Notes of L: lossless decoder and alpha plane (`utils_vp8l`, `dsp_lossless`, `dec_vp8l`)

Status: done. The three library crates build and verify (no `unsafe`, no `proved = False`), the
comparison with libwebp is clean on the three corpora and on 21,607 generated files, and the
lossy decoder's tests pass on top of the real `dec_vp8l`. No functional contracts or proofs are
written. Nothing is committed.

## Interface changes against PORTING.md (read this if you call `dec_vp8l`)

The libwebp checkout (646eb380) differs from the release that PORTING.md's alpha interface
describes: the alpha plane is now a *sliding window* (`ALPHDecoder.num_output_rows`,
`output_start_row`, `WebPShiftAlphaWindow`), there is no `AllocateAlphaPlane` and no
`alpha_prev_line` in `VP8Decoder` any more (`prev_line` lives in `ALPHDecoder`), and the plane is
allocated by `frame_dec.c` `AllocateMemory` with `pic_hdr.width * WebPGetAlphaWindowRows(dec, io)`
bytes. The lossless decoder's own pixel buffer is a sliding window too.

1. `AlphaState` has a lifetime: `pub struct AlphaState<'a>`, and
   `vp8_decompress_alpha_rows<'a>(state: &mut AlphaState<'a>, alpha_data: &'a [u8], io: &VP8Io,
   row: usize, num_rows: usize) -> Option<usize>`.
   Reason: as in C, the lossless decoder inside keeps its bit reader, which points at the ALPH
   payload, from one call to the next.
2. `AlphaState` allocates the alpha plane itself, on the first call of
   `vp8_decompress_alpha_rows` (`io.width * webp_get_alpha_window_rows(io)` bytes), since
   `AlphaState::new()` takes no size. `dec_vp8`'s `AllocateMemory` therefore has no `alpha_size`.
   `webp_get_alpha_window_rows(io)` is public.
3. The offset that `vp8_decompress_alpha_rows` returns is an offset into the *window*
   `state.alpha_plane()`, not `row * width`: C returns `alpha_plane + (row - start_row) * width`.
   Rows before `row - 1` may be gone. (`io->a` for `put` is `&state.alpha_plane()[offset..]`.)
4. On `None`, C has already called `VP8SetError(dec, status, ..)` with a status of its own before
   `FinishRow` sets `VP8_STATUS_BITSTREAM_ERROR` (which then does nothing). That status is
   `state.status()`; it is `Ok` if the C set none (bad `row`/`num_rows`).
5. `vp8l_decode_image` leaves `params->last_y` in `dec.last_out_row` (public field).

## The interface as it ended up

```rattle
// dec_vp8l (re-exported from the crate root)
pub fn vp8l_check_signature(data: &[u8]) -> bool;                       // VP8LCheckSignature
pub fn vp8l_get_info(data: &[u8]) -> Option<(usize, usize, bool)>;      // VP8LGetInfo: width, height, has_alpha
pub struct VP8LDecoder<'a> { pub status: VP8StatusCode, pub last_out_row: usize, .. }  // all fields are pub
impl<'a> VP8LDecoder<'a> { pub fn new() -> VP8LDecoder<'a>; }            // VP8LNew
pub fn vp8l_decode_header<'a>(dec: &mut VP8LDecoder<'a>, data: &'a [u8], io: &mut VP8Io) -> bool;        // VP8LDecodeHeader
pub fn vp8l_decode_image(dec: &mut VP8LDecoder<'_>, io: &mut VP8Io, output: &mut WebPDecBuffer) -> bool; // VP8LDecodeImage

pub struct AlphaState<'a> { .. }
impl<'a> AlphaState<'a> {
    pub fn new() -> AlphaState<'a>;
    pub fn alpha_plane(&self) -> &[u8];        // dec->alpha_plane: the window, rows of io.width bytes
    pub fn status(&self) -> VP8StatusCode;     // what the C gave to VP8SetError, or Ok
    pub fn is_alpha_decoded(&self) -> bool;    // dec->is_alpha_decoded
}
pub fn vp8_decompress_alpha_rows<'a>(state: &mut AlphaState<'a>, alpha_data: &'a [u8], io: &VP8Io,
                                     row: usize, num_rows: usize) -> Option<usize>;   // VP8DecompressAlphaRows
pub fn webp_get_alpha_window_rows(io: &VP8Io) -> usize;                 // WebPGetAlphaWindowRows
```

`data` of `vp8l_decode_header` is `io->data` with `io->data_size`: libwebp gives the bytes from
the start of the VP8L payload to the end of the *input buffer*, not the chunk (`DecodeInto`).
`output.rgba` must hold `io.height` rows of `output.stride` bytes; `output.colorspace` is `Rgba`
or `Bgra`. `vp8l_decode_image` calls `webp_io_init_from_options(io)` itself, as the C does.

Also public, for whoever proves or tests the parts: `dec_vp8l::vp8l_dec::*` (`VP8LMetadata`,
`ProcessRowsFunc`, `read_huffman_codes_helper`, `vp8l_get_window_rows`,
`vp8l_shift_window_buffer`, `vp8l_decode_alpha_header`, `vp8l_decode_alpha_image_stream`,
`vp8l_delete`), `dec_vp8l::alpha_dec::*` (`ALPHDecoder`, `webp_shift_alpha_window`), and the
modules of `utils_vp8l` (`bit_reader_utils`, `huffman_utils`, `color_cache_utils`,
`format_constants`) and `dsp_lossless` (`lossless`, `filters`).

## What is done

| Crate | C files | Rattle |
|---|---|---|
| `utils_vp8l` | `utils/bit_reader_utils.{c,h}` (VP8L half), `utils/huffman_utils.{c,h}`, `utils/color_cache_utils.{c,h}`, the VP8L and ALPH constants of `webp/format_constants.h` | 771 lines |
| `dsp_lossless` | `dsp/lossless.c`, `lossless.h`, `lossless_common.h` (plain C), `dsp/filters.c` (unfilters) | 1,082 lines |
| `dec_vp8l` | `dec/vp8l_dec.c`, `vp8li_dec.h`, `dec/alpha_dec.c`, `alphai_dec.h` | 2,783 lines |
| `dec_vp8l_cli` | test program, `proved = False` | 519 lines |

`bazel build //utils_vp8l //dsp_lossless //dec_vp8l` passes; that is the memory-safety verdict.
`dec_vp8l` is *not* split in two crates: `alpha_dec.c` calls `VP8LDecodeAlphaHeader` and
`VP8LDecodeAlphaImageStream`, and `vp8l_dec.c` calls `WebPShiftAlphaWindow` and reads the
`ALPHDecoder`, so the two files are two modules of one crate.

Two things differ from PORTING.md's crate table: `dsp_lossless` depends on `dec_common` (for
`WebPCspMode`, the argument of `VP8LConvertFromBGRA`), and the constants of
`format_constants.h` that the lossless side needs are `utils_vp8l::format_constants`.
`dec_common` is not changed.

Also in the crate directories: `dec_vp8l/tools/gen_tables.py` (prints `kCodeToPlane` from the
C), `dec_vp8l/tools/gen_window_tests.py` and `dec_vp8l/tools/mutate.py` (test files, see
"Tests").

## What differs from the C, and why

Aliasing and pointers:

1. `VP8LDecoder.io` and `io->opaque` (which points back at `WebPDecParams` or at the
   `ALPHDecoder` that owns the decoder) are gone. The functions take the `VP8Io`, the output
   buffer or the `ALPHDecoder` as arguments; for alpha `dec->io` is `alph_dec.io`.
2. The function pointer of `DecodeImageData` is the enum `ProcessRowsFunc { None,
   ProcessRows(&mut VP8Io, &mut WebPDecBuffer), ExtractAlphaRows(&mut ALPHDecoder) }`.
   `DecodeAlphaData` calls `ExtractPalettedAlphaRows` directly, as in C.
3. `VP8LDecoder.pixels`, which the C uses as `uint32_t*` or `uint8_t*`, is two buffers: `pixels:
   Vec<u32>` and `pixels8: Vec<u8>`. `argb_cache` is an offset in `pixels`.
4. `DecodeImageData` and `DecodeAlphaData` get `data` (the C's `dec->pixels`, or the buffer of a
   transform) beside `dec`. The callers move `dec.pixels` / `dec.pixels8` out of the decoder for
   the call (`core::mem::replace`) and back after it, and `process_rows`, `extract_alpha_rows`,
   `apply_inverse_transforms`, `extract_paletted_alpha_rows` take `data` as an argument.
5. `ALPHDecoder.vp8l_dec` is `Option<VP8LDecoder>`; `vp8l_decode_alpha_image_stream` takes it
   out of the `ALPHDecoder` for the call and puts it back, so both can be borrowed.
6. `ALPHDecoder.output` and `VP8Decoder.alpha_plane` are one buffer with two pointers in C. Here
   the plane is owned by the `ALPHDecoder` while there is one and by the `AlphaState` before and
   after; `AlphaState::alpha_plane()` gives it in both cases. `prev_line` is an offset in it.
7. `HTreeGroup.htrees[i]` (pointers into `HuffmanTables`) are `HTreeRef { segment, offset }`;
   the segments are a `Vec<HuffmanTablesSegment>` with `curr_segment` an index (the C's linked
   list). A `HTreeGroup*` is an index in `hdr.htree_groups`.
8. `HTreeGroup.packed_table` aliases the segment's memory as `HuffmanCode32*` in C. Here it is a
   `Vec<HuffmanCode32>` of its own (empty for NULL); `build_packed_table` still reserves the 128
   codes in the segment (`EnsureCapacity`, `curr_table += 128`), so that every table has the
   offset it has in C.
9. `ReadHuffmanCodes` fills local `HuffmanTables` and `htree_groups` and stores them in `hdr` on
   success; the C writes into `hdr->huffman_tables` directly and frees on error. Same result.
10. Pointers into buffers (`src`, `src_end`, `src_last`, `last_cached`, `in`, `out`, `rows`) are
    offsets. `VP8LInverseTransform(transform, row_start, row_end, in, out)` takes one buffer and
    two offsets, since `in` and `out` are both in `dec->pixels`.
11. The unfilter functions take `(prev: Option<usize>, input: Option<&[u8]>, in_pos, out: &mut
    [u8], out_pos, width)`: `prev` is an offset in `out`, and `input` is `None` when the C is
    called with `in == out` (`AlphaApplyFilter`). `WebPUnfilters[]` is a `match`.
12. `VP8LShiftWindowBuffer(void*, .., elem_size, ..)` is two functions, for `u8` and for `u32`.
13. `ExpandColorMap` reads and writes the color map through `uint8_t*`; here bytes are taken out
    of the `u32`s in little-endian order. `is_big_endian()` is `false` (the target is x86-64).
14. `CopySmallPattern8b/32b` and `CopyBlock8b` test the alignment of the address `dst`; here the
    offset is tested (the buffer comes from `malloc`, so both are aligned alike). What is copied
    does not depend on it.
15. `goto End` / `goto Error` are `break`s out of a labeled block; `goto AdvanceByOne` is a flag.

Arithmetic:

16. Sizes, rows and offsets are `usize`. Signed where the C's value can be negative:
    `min_keep_row` (`i32`), `GetAlphaWindowRowOffset` and `src_offset` of
    `VP8LShiftWindowBuffer` (`isize`, see "Fixed after the first tests"), `num_open` /
    `num_nodes` in `BuildHuffmanTable`, `mapping` (`-1` for unmapped), `ColorTransformDelta`, the
    predictors' intermediate values.
17. `hdr.huffman_mask` is `usize`, all ones for the C's `~0`. `DecodeLiterals`'s `tile_end_col`
    is then above any width in both.
18. `wrapping_*` only where the C wraps on unsigned values: `VP8LHashPix` (multiplication),
    `VP8LAddPixels` and the predictor additions (per-channel sums in a `u32`), the unfilters'
    `(uint8_t)(pred + in[i])`.
19. `ShiftWindow32b`: `*last_cached -= shift_pixels` is `saturating_sub` (see "libwebp
    findings", 1).
20. `ExtractAlphaRows` computes `num_rows = last_row - cur_row` after the early return, not
    before it (it is not negative, and is unused before).
21. `ProcessRows`: `num_rows > 0` is tested as `row > dec.last_row` before the subtraction.

Memory:

22. A failed allocation aborts, so `VP8_STATUS_OUT_OF_MEMORY` is never returned and those
    branches are gone or dead. `WebPSafeMalloc`'s limit (2^34 bytes) cannot be reached by the
    sizes here (at most 16384 x 16384 pixels in a window of rows).
23. Buffers that the C leaves uninitialized after `WebPSafeMalloc` (`pixels`, transform data,
    `code_lengths`, Huffman segments) are zero here. No difference showed on any test file,
    corrupted ones included.
24. After an error `VP8DecompressAlphaRows` sets `dec->alpha_plane = NULL`, and a further call
    would hit `assert(dec->alpha_plane != NULL)`. Here a further call starts again (allocates and
    initializes). The lossy decoder stops at the first error, so this is not reached.

Not ported: incremental decoding (`incremental`, `saved_br`, `saved_last_pixel`, `SaveState`,
`RestoreState`, `saved_color_cache`, `VP8LBitReaderSetBuffer`), rescaling
(`AllocateAndInitRescaler`, `Export`, `EmitRescaledRows*`), YUVA output of the lossless decoder
(`ConvertToYUVA`, `ExportYUVA`, `EmitRowsYUVA`, `CheckNonOpaque`, `accumulated_rgb_pixels`),
alpha dithering (`alpha_dithering`, `WebPDequantizeLevels`), the colorspaces other than RGBA and
BGRA in `VP8LConvertFromBGRA`, the encoder side of `lossless.c` and `filters.c`, SIMD.
`WebPExtractGreen` (`ExtractGreen_C` of `dsp/alpha_processing.c`) is copied into `vp8l_dec.rt`,
since that file is in no crate that `dec_vp8l` depends on. `SetCropWindow` is ported whole, but
`webp_io_init_from_options` never crops for the lossless decoder.

## Tests

`dec_vp8l_cli` (modes `still`, `alpha`, `bgra`, `stage`, `noalpha`; the head of `src/main.rs` describes
them) and `tools/test_lossless.sh` (its head describes the result lines):

    bazel --output_base=/home/null/.cache/bazel/webp-L build --symlink_prefix=.out-L/ //dec_vp8l_cli
    tools/test_lossless.sh                 # the three corpora; -c CLI, -j JOBS, -e "0 2 8", DIR...

- `still`: the whole output against `ref_decode still`. The container is read by a copy of
  `ParseHeadersInternal` (two passes, as `WebPGetFeatures` then `WebPDecode` do), so parse
  errors have libwebp's status too. A file whose parse reaches a lossy bitstream is skipped.
- `alpha`: the alpha plane of a lossy image with an ALPH chunk, decoded alone by
  `vp8_decompress_alpha_rows` in the bands of `FinishRow` (once per macroblock row, shifted by
  0, 2 and 8 rows as the three loop filters do), against the A plane at the end of `ref_decode
  yuv`. If `ref_decode` fails, it is run again on the file with its ALPH chunk renamed: if that
  succeeds the alpha plane is what fails, and the port must fail with the same status. If the
  lossy part fails by itself the port is only run to see that it does not abort ("ref-error").

Results with the final code (2026-12-18). No file differs and none aborts.

| Files | Test | Skipped | Compared | Identical | Different | Aborted | Ref-error (no abort) |
|---|---|---|---|---|---|---|---|
| `corpus-src/libwebp-test-data` (162) | still | 119 | 43 | 43 (43 decoded) | 0 | 0 | |
| | alpha | 144 | 18 | 18 (18 decoded) | 0 | 0 | 0 |
| `fuzz/corpus/diff` (7,274) | still | 2,948 | 4,326 | 4,326 (957 decoded, 3,369 same error) | 0 | 0 | |
| | alpha | 5,942 | 1,208 | 1,208 (1,034 decoded, 174 same error) | 0 | 0 | 124 |
| `fuzz/repro` (36) | still | 25 | 11 | 11 (2 decoded, 9 same error) | 0 | 0 | |
| | alpha | 31 | 5 | 5 (2 decoded, 3 same error) | 0 | 0 | 0 |
| generated: window tests (1,183) | still | 735 | 448 | 448 (160 decoded, 288 same error) | 0 | 0 | |
| | alpha | 565 | 515 | 515 (414 decoded, 101 same error) | 0 | 0 | 103 |
| generated: mutants (20,424) | still | 8,424 | 12,000 | 12,000 (1,953 decoded, 10,047 same error) | 0 | 0 | |
| | alpha | 12,000 | 8,424 | 8,424 (3,850 decoded, 4,574 same error) | 0 | 0 | 0 |

Of the 4,380 corpus files compared in `still`, 3,185 end in the container parse (2,445 are
animations, status 4), 122 fail in `VP8LDecodeHeader`, 71 fail in `VP8LDecodeImage` and 1,002
decode (`dec_vp8l_cli stage`).

The generated files are not in the repository; they are made again, byte for byte, by:

    uv run dec_vp8l/tools/gen_window_tests.py ../build/libwebp-tools/cwebp DIR      # 1,183 files, 2.2 GB
    uv run dec_vp8l/tools/mutate.py DIR COPIES FILE...   # 12 copies of each of the 1,002 decoded
                                                         # lossless files, 8 of each of the 1,054 with alpha

Why the first set: a coverage build of libwebp (gcov, `ref_decode still` and `yuv` over the
corpora) showed that the corpora reach the sliding window of the lossless decoder with one file
(`lossless_big_random_alpha.webp`), never the window of the one-byte-per-pixel alpha mode
(`ShiftWindow8b`), and never a second segment of `HuffmanTables`
(`VP8LHuffmanTablesEnsureCapacity`). The generated images are larger than the windows
(lossless up to 4000 x 700 and 300 x 9000, palettes of 2 to 200 colors, a 1024 x 1024 image of
32 x 32 blocks with statistics of their own for many Huffman groups; lossy with alpha up to
16000 x 1000, alpha filters none and horizontal, alpha methods 0 and 1, quantized alpha; the
vertical and gradient filters are in `libwebp-test-data`), each with 12 corrupted copies. With them every line of the ported functions of `vp8l_dec.c`,
`alpha_dec.c`, `huffman_utils.c` is executed by some test file but for: the out-of-memory
branches, the two "Not reached" branches, the failures of `ReadImageInfo` in `VP8LGetInfo` and
`VP8LDecodeHeader` (the container parse has checked the same five bytes before),
`ReadHuffmanCodesHelper`'s first check (its callers never fail it), `BuildHuffmanTable`'s two defensive returns (a code length above 15; `offset`
beyond the size), `DecodeLiterals`'s `fast_end >= src_last` clamp, `SetCropWindow`'s two crop
branches, `VP8LDecodeAlphaImageStream`'s "done" return (rows asked for twice),
`VP8DecompressAlphaRows`'s bad-argument return, and `WebPShiftAlphaWindow`'s jump without a copy
(which only cropping reaches; it is covered by the lossy crop test below). In `lossless.c` the
14 predictors, the three inverse transforms with every pixel packing, and the RGBA conversion
are executed; `VP8LPredictor0_C` and `VP8LPredictor1_C` are not (nothing calls them: the C's
`PredictorAdd0_C` and `PredictorAdd1_C` do not), nor is the BGRA conversion. All four unfilters
of `filters.c` are executed.

With the lossy decoder on top (`dec_vp8` depends on the real `dec_vp8l`; `dec_vp8_cli` built in
my output base from the final `dec_vp8l`): `tools/test_lossy.sh --one` over the three corpora
gives 5,966 SAME, 1,506 SKIP, nothing else; `tools/test_lossy_crop.py` gives 9,405 cases, 9,405
identical, 0 different, 0 aborted (it had 10 aborts before the fix below).

Speed, for information: `still` on a 2048 x 1400 lossless file takes 53 ms against 45 ms for
`ref_decode` (both include reading and writing).

### Fixed after the first tests

Both were places where the port aborted and the C does not, on valid files:

1. `ShiftWindow32b`, `*last_cached -= shift_pixels` ("attempt to subtract with overflow"), on
   `lossless_big_random_alpha.webp`: see "libwebp findings", 1.
2. `GetAlphaWindowRowOffset`, `row - alph_dec.output_start_row` (found by V's crop test; 10
   cases, e.g. `dec_vp8_cli crop 401 219 1 1 1 ../fuzz/corpus/diff/0f25a911b011fac88a4f1188e807ca226c479c3f`).
   With cropping, paletted alpha and no filter, `ExtractPalettedAlphaRows` writes no row above
   `crop_top`, `dec->last_out_row` stays 0, and `WebPShiftAlphaWindow` moves the window's start
   past it; the `src_offset` it then gives to `VP8LShiftWindowBuffer` is negative, and nothing
   is copied. The offset is an `isize` now, as the C's `ptrdiff_t`, and nothing is clamped. Where
   the offset is used as a pointer (`alpha_window_row_pos`) a negative value would be a pointer
   before the plane in C; the port would abort there on the index. No file does that.

### Not tested

- `Bgra` output (`VP8LConvertFromBGRA` with `MODE_BGRA`) is not compared with libwebp: no
  reference program writes it. `dec_vp8l_cli bgra` equals `still` with the bytes swapped on the
  1,002 corpus files that decode, which is a check of the port against itself only.
- Cropping in the lossless decoder itself (`SetCropWindow`'s branches): `dec_common` never
  crops there. Alpha under cropping is tested only through `dec_vp8`'s crop test.
- Lossless frames and alpha planes inside animations (ANMF): they come through `demux`.
- `vp8_decompress_alpha_rows` called again for rows that are already decoded, or after an error.
- The alpha plane of a file on which libwebp's lossy part fails (227 files): only "no abort".
- Out of memory.

## libwebp findings

No out-of-bounds read or write was found: every index is checked in the port, and it aborts on
no file (after the two fixes above, both for values that are harmless in C).

1. Suspected undefined behaviour, without effect: `ShiftWindow32b` (`vp8l_dec.c:1307`) does
   `*last_cached -= shift_pixels`. Without a color cache `last_cached` is never advanced
   (`DecodeImageData` only moves it under `color_cache != NULL`), so after the first shift it
   points before the start of `data`, which is pointer arithmetic outside the object. The
   pointer is not read then. Input: `corpus-src/libwebp-test-data/lossless_big_random_alpha.webp`
   (any lossless image without a color cache that is taller than `GetWindowRows(width)`).
2. Observation, not reachable from `FinishRow`: `VP8DecompressAlphaRows` returns `alpha_plane +
   (row - start_row) * width` with `start_row = 0` once `is_alpha_decoded` is set. If the window
   has been shifted, a later call for an earlier band would get a pointer that is not that row.
   The lossy decoder asks for each band once, in order, so it never happens.

## Pitfalls

- A build that verifies says nothing about checked arithmetic: `a - b` on `usize` builds and
  aborts at run time. Both aborts above were C values that go negative (a pointer before its
  buffer, a `ptrdiff_t`) only on large or cropped images. Run inputs that reach every branch
  (a coverage build of the C tells which ones are missing) before trusting an unsigned type.
- No two-phase borrows through a field path: `f(&mut dec.br, dec.br.bit_pos + n)` is rejected
  ("this is read while it is mutably borrowed"); compute the argument in a `let` first.
  `f(br, br.bit_pos + n)` with `br: &mut T` is accepted.
- To pass a buffer of a struct beside the struct (`data` and `dec`), move the `Vec` out with
  `core::mem::replace(&mut dec.pixels, Vec::new())` and put it back after the call; same with
  `Option::take` for an owned sub-object. Both verify without annotations.
- A C function pointer with context works as an enum with `&mut` payloads
  (`ProcessRowsFunc<'b, 'c>`), matched through `&mut`; no closure or `dyn` is needed.
- `goto End` is a labeled block (`'end: { .. break 'end; .. }`); it builds in the Rust dialect.
- Two modules of one crate may `use` each other (`alpha_dec` and `vp8l_dec`).
- A bit reader that keeps `&'a [u8]` gives its lifetime to everything that owns it
  (`VP8LDecoder<'a>`, `ALPHDecoder<'a>`, `AlphaState<'a>`), and the functions that store the
  slice need `<'a>` written out on both arguments.
- Test scripts: `tail -c N` reading from a *pipe* gives wrong bytes now and then with uutils
  coreutils 0.10 (about 1 run in 7 here); it made a false DIFF. `test_lossless.sh` writes
  `ref_decode yuv` to a temporary file and uses `tail -c` on the file.
- `tools/test_lossy.sh` and `tools/test_lossless.sh` write a fixed results file in `runs_tmp/`;
  to run someone else's script without overwriting their results, call its `--one` mode
  through `xargs` yourself.

## Open

- `dec_webp/src/stub_dec.rt` still stands in for `dec_vp8l` there; its one `use` line can now
  name the real crate. `dec_vp8/src/alpha_stub.rt` is no longer compiled and can be deleted (V).
- notes/V.md, "Found in `dec_vp8l`", describes the abort that is fixed (item 2 above).
- Functional contracts and proofs: none yet. For whoever writes them: the places where the C's
  behaviour on corrupted input is subtle are `ReadSymbol` past the end of the stream (`eos` is
  only tested later, at the points the C tests it, and the port keeps each of them),
  `DecodeLiterals`'s local copy of the bit reader, and the `SUSPENDED` status that
  `DecodeAlphaData` sets on a truncated stream and `ALPHDecode` turns into `BITSTREAM_ERROR`.
