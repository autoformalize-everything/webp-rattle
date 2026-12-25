# Notes of V: lossy (VP8) key-frame decoder (`utils_vp8`, `dsp_dec`, `dec_vp8`, `dec_vp8_cli`)

Status: the port is complete for what was asked, builds, and agrees with libwebp on every lossy
still of the three corpora. No functional contracts or proofs were written.

## What is there

| Crate | C files | Lines (`.rt`, with comments) | `bazel build` |
|---|---|---|---|
| `utils_vp8` | `utils/bit_reader_utils.{c,h}` (VP8 half), `utils/bit_reader_inl_utils.h` | 260 + 23 generated | passes |
| `dsp_dec` | `dsp/dec.c`, `dsp/dec_clip_tables.c` | 1,200 + 185 generated | passes |
| `dec_vp8` | `dec/vp8_dec.c`, `tree_dec.c`, `quant_dec.c`, `frame_dec.c`, `vp8i_dec.h`, `vp8_dec.h`, `common_dec.h` | 2,189 + 1,129 generated (1,550 lines of code without comments and tables) | passes |
| `dec_vp8_cli` | test program, `proved = False` | 528 (`src/main.rs`) | builds |

No `unsafe`, no `proved = False` on a library, no hand-written proof.

`dec_vp8` was not split. It is past 1,500 lines only when comments are counted, and a split has
to cut `vp8_dec.c` in two: `vp8_dec.c` calls `frame_dec.c` (`VP8EnterCritical`, `VP8InitFrame`,
`VP8ProcessRow`, `VP8ExitCritical`) and `frame_dec.c` calls `vp8_dec.c` (`VP8SetError`,
`VP8InitScanline`), so the lower crate would hold the types, `frame_dec.rt` and those two
functions plus `VP8New`, and the upper crate the parsing. Say so if you want it.

Tools (all mine, in `tools/`):
- `gen_vp8_tables.py`: writes the three `tables.rt` from the C sources (`--check` compares).
  Run it as `uv run --no-project tools/gen_vp8_tables.py`.
- `test_lossy.sh`: `dec_vp8_cli yuv` against `ref_decode yuv`, in parallel; results in
  `runs_tmp/test_lossy.results`.
- `ref_yuv_crop.c`, `build_ref_yuv_crop.sh`, `test_lossy_crop.py`: a second reference program
  (libwebp with `options.use_cropping` and `options.bypass_filtering`, built into `runs_tmp/`)
  and the comparison with `dec_vp8_cli crop`, since `ref_decode yuv` never crops and never
  switches the filter off.

## Test results (2026-12-18, with the real `dec_vp8l`)

`tools/test_lossy.sh` (no arguments: the three corpora):

| Corpus | Files | Skipped (reach the lossless decoder) | Compared | Identical | Different | Aborted |
|---|---|---|---|---|---|---|
| `corpus-src/libwebp-test-data` | 162 | 43 | 119 | 119 (88 decoded, 31 same error) | 0 | 0 |
| `fuzz/corpus/diff` | 7,274 | 1,460 | 5,814 | 5,814 (1,773 decoded, 4,041 same error) | 0 | 0 |
| `fuzz/repro` | 36 | 3 | 33 | 33 (20 decoded, 13 same error) | 0 | 0 |
| total | 7,472 | 1,506 | 5,966 | 5,966 | 0 | 0 |

The 4,085 files with the same error are 1,075 with status 3, 2,458 with status 4 and 552 with
status 7. Of the 1,881 decoded files, 1,054 have an ALPH chunk.

`tools/test_lossy_crop.py` (every decoded file again with five option sets: no crop without the
filter, four crop windows, two of them without the filter): 9,405 cases, 9,395 identical, 0
different, 10 aborted. All 10 aborts are inside `dec_vp8l`, see "Found in `dec_vp8l`" below.
Before the switch to `dec_vp8l` the same test on the 827 decoded files without alpha was 4,135
of 4,135 identical.

## Interface as it ended up

```rattle
// dec_vp8
pub fn vp8_check_signature(data: &[u8]) -> bool;
pub fn vp8_get_info(data: &[u8], chunk_size: usize) -> Option<(usize, usize)>;
pub struct VP8Decoder<'a> { pub status: VP8StatusCode, pub alpha_data: Option<&'a [u8]>, .. } // all fields are pub
impl<'a> VP8Decoder<'a> { pub fn new() -> VP8Decoder<'a>; }
pub fn vp8_get_headers<'a>(dec: &mut VP8Decoder<'a>, io: &mut VP8Io, data: &'a [u8]) -> bool;
pub fn vp8_decode<'a, H: VP8IoHooks>(dec: &mut VP8Decoder<'a>, io: &mut VP8Io, hooks: &mut H) -> bool;
// also public: vp8_status, vp8_status_message, vp8_set_error, vp8_clear, and re-exported from
// dec_vp8l: AlphaState, vp8_decompress_alpha_rows
```

Changes against PORTING.md: none in the six signatures (`vp8_decode` names its lifetime, which a
caller does not see). `dec_vp8` follows the changes that notes/L.md records for the alpha
interface (`AlphaState<'a>`, the offset into the sliding window, `state.status()`).

`dec_common` was not changed.

`utils_vp8`: `VP8BitReader<'a>` (`new()`), `vp8_init_bit_reader(br, start: &'a [u8]) -> bool`,
`vp8_bit_reader_set_buffer`, `vp8_load_new_bytes`, `vp8_load_final_bytes`,
`vp8_get_bit(br, prob: u32) -> u32`, `vp8_get_bit_alt`, `vp8_get_signed(br, v: i32) -> i32`,
`vp8_get_value(br, num_bits: u32) -> u32`, `vp8_get(br) -> u32`,
`vp8_get_signed_value(br, num_bits: u32) -> i32`.

`dsp_dec`: `BPS`, `vp8_transform(input: &[i16], dst: &mut [u8], off: usize, do_two: bool)`,
`vp8_transform_ac3 / _uv / _dc / _dc_uv(input, dst, off)`, `vp8_transform_wht(input, out: &mut [i16])`,
`vp8_pred_luma4 / vp8_pred_luma16 / vp8_pred_chroma8(mode: usize, dst, off)`,
`vp8_{v,h}_filter16{,i}(p, off, stride, thresh, ithresh, hev_thresh)`,
`vp8_{v,h}_filter8{,i}(u, u_off, v, v_off, stride, thresh, ithresh, hev_thresh)`,
`vp8_simple_{v,h}_filter16{,i}(p, off, stride, thresh)`, `vp8_dsp_init()`.

## What differs from the C

The crate roots and module headers say this where it applies; this is the whole list.

Pointers:
1. `VP8BitReader`: `buf`, `buf_end`, `buf_max` are one slice `buf` and the indices `pos`,
   `buf_max`.
2. `dec->mem` is not one block. `intra_t`, `yuv_t`, `mb_info`, `f_info`, `yuv_b`, `mb_data`,
   `cache_y`, `cache_u`, `cache_v` are separate `Vec`s. `mb_info` has `mb_w + 1` entries and the
   C's `mb_info[i]` is index `i + 1` (index 0 is the C's `mb_info[-1]`, the left context).
   `cache_y_off`, `cache_u_off`, `cache_v_off` are the C's `cache_y`, `cache_u`, `cache_v`
   pointers as indices (the extra rows for the delayed filter are before them).
3. `yuv_b` is used with the indices `Y_OFF`, `U_OFF`, `V_OFF`; predictors, transforms and filters
   take a buffer and an index and read at "negative offsets" by subtracting from the index.
4. `dec->proba.bands_ptr[t][b]` holds `kBands[b]` (an index into `bands[t]`), not a pointer.
   `GetCoeffs` takes the row of `bands` and the row of `bands_ptr`.
5. A `VP8BitReader*` that points into the decoder is not passed: functions take the decoder, and
   the token partition is its index in `dec.parts`.
6. `io->data` / `io->data_size` are the argument `data` of `vp8_get_headers`, kept in `dec.data`
   so that `vp8_decode` can parse the headers itself when `!dec.ready`, as the C does.
7. `io->y`, `io->u`, `io->v`, `io->a` are arguments of `VP8IoHooks::put`: each cache from the
   row's first sample to the end of the buffer, and the alpha window from the row's first sample.
8. `kCat3456` (an array of pointers) is a `match`; `VP8PredLuma4/16/Chroma8` and the function
   pointers of `VP8DspInit` are matches and direct calls.

Memory:
9. `AllocateMemory`: every buffer is allocated anew and zeroed. The C keeps a large enough older
   block and does not clear it; nothing reads a byte before it is written (checked by reading
   the code: borders of `yuv_b`, `yuv_t` at `mb_y == 0`, the cache's extra rows, `f_info`), so
   this is not observable. The two `VP8_STATUS_OUT_OF_MEMORY` paths are not ported: the size is
   below 2^34 for every picture (`mb_w <= 1024`, alpha at most 16383 x 16383), and a failing
   allocation aborts in Rattle.
10. The alpha plane is allocated by `dec_vp8l` on the first call, not by `AllocateMemory`.

Arithmetic:
11. `WEBP_TRANSFORM_AC3_MUL1/MUL2` use `wrapping_mul` (see the libwebp finding below).
12. `VP8GetSigned` uses `wrapping_*` where the C is marked `WEBP_UBSAN_IGNORE_UNSIGNED_OVERFLOW`.
13. Stores into `int16_t` (`GetCoeffs`: `VP8GetSigned(..) * dq[..]`, `TransformWHT`) are `as i16`.
14. `VP8EnterCritical`: `(io->crop_left - extra_pixels) >> 4` clamped at 0 is written as a test
    before the subtraction, since the fields are `usize`.

Not ported: incremental decoding (`VP8RemapBitReader`, `dec->incremental`, the SUSPENDED
branches), threads (`mt_method > 0`, the worker), dithering (`VP8InitDithering`, `DitherRow`,
`DitherCombine8x8`, `dqm.dither` is always 0), `GetCoeffsAlt` (`vp8_get_bit_alt` exists),
`BITTRACE`, the SIMD variants, `VP8InitIoInternal`, `VP8Delete` (the decoder is a value).

Asserts: the C's `assert`s are kept as `assert!` where they are cheap (`VP8SetError`: not
SUSPENDED; `DoFilter`: `limit >= 3`; `FinishRow`: `delta_y` even; `VP8Decode`: `dec->ready`).
The reference build has `-DNDEBUG`. None of them can fail for a caller that sets the crop
window the way `WebPIoInitFromOptions` does (even `crop_top`).

Alpha: on `None` from `vp8_decompress_alpha_rows`, `FinishRow` first sets `dec.alpha.status()`
if it is not `Ok` (the C's `VP8DecompressAlphaRows` calls `VP8SetError` itself) and then
`VP8_STATUS_BITSTREAM_ERROR`, which changes nothing if a status is already set.

`dec_vp8/src/alpha_stub.rt` is not compiled any more. It is the stand-in that was used until
`dec_vp8l` built, and the comment in `lib.rt` says how to go back to it. Delete it when
`dec_vp8l` is settled.

## libwebp findings

1. Signed integer overflow (undefined behaviour) in `TransformOne_C`, `src/dsp/dec.c:79` and
   `:81`: in the second pass `WEBP_TRANSFORM_AC3_MUL2(tmp[4])`, `..MUL1(tmp[12])` and
   `..MUL2(tmp[12])` multiply an `int` of up to about 2^17 by 35468 or 20091. The range comments
   in the function assume coefficients in [-2048, 2047]; a corrupted stream gives any `int16_t`
   (`GetCoeffs` truncates `v * dq`). Confirmed with a UBSan build of this checkout
   (`-fsanitize=signed-integer-overflow`, plain C paths), e.g. "signed integer overflow:
   -65274 * 35468 cannot be represented in type 'int'". Inputs, all in `fuzz/corpus/diff/`:
   - `418705ddc946e7fe1c6eca6fa0adf9e3ce960978` (decodes, 160 x 160)
   - `421bbedc2acbc63088cd09aa1828cdd47a9bf91e` (decodes, 100 x 37)
   - `9791f080b4f6457bc470bfd7f98fc090857bbdad` (decodes, 352 x 288)
   - `2f6bd9756d4f4bba3662527ee248e40c121395a4` (decodes, 100 x 37)
   - `265c07a7b26c1dff2eea538f0fd7ab06df34e8f3` (status 3 later; also overflows `* 20091`)

   The x86-64 build of `tools/ref_decode` computes the products with a 32-bit `imul` and
   `sar $16` (checked in its disassembly), so the result wraps; the port does the same and
   agrees on all five. This is the plain-C side of rows 9 and 10 of FINDINGS.md's table
   "libwebp vs RFC 6386".
2. Nothing else: the same UBSan build (signed overflow, shifts, array bounds) reports no other
   error on the 5,966 compared files, and an ASan + UBSan build reports nothing on the ten crop
   cases below. No out-of-bounds read was found in the lossy decoder; the port has no index
   abort on any corpus file.

The behaviours of FINDINGS.md and `build/dixie/README.md` (end of a partition, a partition that
starts with 0xFF, an empty last partition, `color_space` and `clamp_type` ignored, absolute
segment mode by default, the filter level clamped after the deltas, the pad byte visible to the
decoder) are all reproduced: they are what the C code does and the corpora hold such files.

## Found in `dec_vp8l` (for L)

`dec_vp8l/src/alpha_dec.rt:65`, `get_alpha_window_row_offset`: "attempt to subtract with
overflow" (`row - alph_dec.output_start_row`), reached from `decode_alpha_data` through
`vp8_decompress_alpha_rows`, when the image is cropped with `crop_top` beyond the alpha window
and the alpha is lossless with a palette and no filter. libwebp decodes these cases and is clean
under ASan and UBSan there, so in C the negative value is harmless: most likely it is the
`src_offset` that `WebPShiftAlphaWindow` passes to `VP8LShiftWindowBuffer` (`current_end_row` is
`dec->last_out_row`, which stays 0 while rows above `crop_top` are skipped), where a negative
`copy_pixels` copies nothing. It does not happen without cropping. To reproduce:

```sh
tools/build_ref_yuv_crop.sh
.out-V/bin/dec_vp8_cli/dec_vp8_cli crop 401 219 1 1 1 ../fuzz/corpus/diff/0f25a911b011fac88a4f1188e807ca226c479c3f /dev/null
uv run --no-project tools/test_lossy_crop.py    # lists all ten
```

## Pitfalls

- A checked `*`, `+`, `-` that overflows builds and verifies; it aborts at run time. The build is
  no evidence that the C's arithmetic fits: run the corrupted corpus with checked operators
  first, and put `wrapping_*` only where the C really wraps.
- The C's `sclip1` and `sclip2` are `uint8_t` tables read through `const int8_t*`; generate them
  as `u8` and convert with `as i8 as i32` at the use.
- Disjoint borrows of fields through one `&mut VP8Decoder` are accepted (`&dec.proba.bands`,
  `&mut dec.mb_data[x]` and `&mut dec.parts[i]` together), so fields need not be passed apart.
- A decoder that keeps a bit reader over the input needs a lifetime, and it spreads to every
  struct that holds it (`VP8Decoder<'a>`, `AlphaState<'a>`).
- A Rattle program's panic gives no backtrace in gdb. `break core::panicking::failed_operator_at`,
  `run`, `x/60a $rsp` shows the callers' names.
- `tee >(head -c 80 ...)` in a test script kills the producer on large outputs (status 141) and
  this machine's `tee` (uutils) panics on it; read the first line with bash's `read` instead.
- Bazel's disk cache is shared between output bases, so building another person's crate in your
  own output base costs nothing once they built it.

## Open, untested

- No functional contracts, no proofs (not asked yet).
- Scaling (`io.use_scaling`) is not exercised: the lossy decoder itself does not read it.
- `vp8_decode` on a decoder whose headers were not parsed (`!dec.ready` with `dec.data` from an
  earlier call), and a second `vp8_decode` on the same decoder, were not run.
- A `put` that returns false (`VP8_STATUS_USER_ABORT`) and a `setup` that returns false
  (`VP8_STATUS_INVALID_PARAM`) were not run.
- The 4x4 predictors `RD4`, `LD4`, `VR4`, `VL4`, `HU4`, `HD4` in `dsp_dec/src/dec.rt` were
  converted from the C by a one-off script that is not kept; they are checked by the corpus only.
- `dec_vp8_cli`'s container scan is a copy of `ParseHeadersInternal` for this test only; it is
  not `dec_webp`.
- The ten crop cases above abort until `dec_vp8l` is fixed.
