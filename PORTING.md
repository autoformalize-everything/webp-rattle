# Porting conventions

This folder is a Bazel module that holds two translations:

- libwebp's decoder (`../libwebp/src`, C) into Rattle, crate by crate;
- the Lean specification and proofs (`../webp-lean/WebP`) into AnTT, in `spec/` and in each
  crate's `specs/` and `proofs/`.

Rattle is not Rust and AnTT is not Lean. Before writing either, read
`skills/rattle/SKILL.md` (and its `references/`) and `rattle/docs/GUIDE.md` in the Rattle repository (README.md, "Building"),
and for `.antt` files its `skills/antt/SKILL.md`. Paths in those skills start at the root of that repository.

## Building

The compiler is already built. From this folder:

```sh
bazel build //CRATE                 # compiles and verifies the crate; exit 0 is the verdict
bazel run //CRATE:NAME.dev          # incremental check, prints open goals; gives no verdict
bazel build //CRATE:BINARY && bazel-bin/CRATE/BINARY args   # run a program
```

Several people work here at once, and one Bazel server serves one command at a time. Use your own
server so that nobody waits for anybody: pick a short name `WHO` and always write

```sh
bazel --output_base="$HOME/.cache/bazel/webp-WHO" build --symlink_prefix=.out-WHO/ //CRATE
```

Programs are then under `.out-WHO/bin/CRATE/`. A disk cache is shared (`user.bazelrc`), so the
standard library is not checked again. Send long output to a file under `runs_tmp/` and read the
file; Bazel's progress lines end in `\r`, so filter with
`tr '\r' '\n' < runs_tmp/x.log | grep -vE '^\[|^$'`.

## Layout

One crate per part of libwebp, one module per C file, with the C file's name.

| Crate | libwebp sources | Depends on |
|---|---|---|
| `spec` (`webp_spec`) | none: `../webp-lean/WebP/Spec/*.lean` as `specs/*.antt` | |
| `spec_vp8` (`webp_spec_vp8`) | none: `../webp-lean/WebP/Spec/VP8/*.lean` | `spec` |
| `dec_common` | types of `webp/decode.h`, `dec/vp8_dec.h`, `dec/webpi_dec.h` | |
| `utils_vp8l` | `utils/bit_reader_utils.c` (VP8L half), `utils/huffman_utils.c`, `utils/color_cache_utils.c` | |
| `dsp_lossless` | `dsp/lossless.c`, `dsp/filters.c` (plain C paths) | |
| `dec_vp8l` | `dec/vp8l_dec.c`, `dec/alpha_dec.c` | the three above, `dec_common` |
| `utils_vp8` | `utils/bit_reader_utils.c` (VP8 half), `utils/bit_reader_inl_utils.h` | |
| `dsp_dec` | `dsp/dec.c`, `dsp/dec_clip_tables.c` | |
| `dec_vp8` | `dec/vp8_dec.c`, `dec/tree_dec.c`, `dec/quant_dec.c`, `dec/frame_dec.c` | `utils_vp8`, `dsp_dec`, `dec_vp8l`, `dec_common` |
| `dsp_yuv` | `dsp/yuv.c`, `dsp/upsampling.c`, `dsp/alpha_processing.c` | |
| `dec_webp` | `dec/webp_dec.c`, `dec/io_dec.c`, `dec/buffer_dec.c` | all of the above |
| `demux` | `demux/demux.c`, `demux/anim_decode.c` | `dec_webp` |
| `webp` | none: `decode_webp`, `AnimationDecoder`, `demux_webp` and `check_webp`, with the choice between strict and lenient | `dec_webp`, `demux` |
| `cli` | none: a program for tests (`proved = False`) | `demux`, `webp` |

A library crate's `BUILD.bazel`:

```
load("@rattle//bazel:rules.bzl", "rattle_library")

rattle_library(
    name = "utils_vp8l",
    visibility = ["//visibility:public"],
    deps = ["@rattle//library/std"],
)
```

A test program adds `rattle_binary(name = .., proved = False, o3 = True, deps = [..])` with its
root in `src/main.rs`; such a file is ordinary Rust dialect and may use `std::env::args()`,
`std::fs::read`, `std::fs::write`, `println!`.

## The port

**Faithful.** The goal is libwebp's decoder, not a new one: same functions, same order of
operations, same tables, same checks, same status codes, the same result on every input, valid or
corrupted. Keep each C function as one Rattle function with the C name in snake case, and say
in its doc comment which C function it is. Keep libwebp's comments where they explain the code.
Where the C can't be written as it is (pointers into a shared buffer, function pointers, unions),
say in a comment what was done instead.

**Dialect.** Every `.rt` file starts with

```rattle
#![dialect(Rust)]
#![targets("x86_64-linux")]
```

(the crate root has both; a submodule file needs neither). In this dialect an overflow, a bad
index, a bad shift and a division by zero abort instead of being undefined, casts truncate, and
`bazel build //CRATE` proves the crate memory safe with no proof written by hand. That verdict is
the first deliverable for every crate. No `unsafe`, no raw pointers, no `proved = False` on a
library.

**Shape the code for the proofs that come later**, which will tie each function to the
specification:

- Indices, sizes and counts are `usize` (or `u32` where the C stores them in a table); a C `int`
  becomes `i32` only where it can be negative. Pixels are `u32`, samples `u8`.
- Where the C relies on unsigned wrap-around (`uint32_t` arithmetic in hashes and color
  transforms), use `wrapping_mul`, `wrapping_add` and so on, with a comment. Everywhere else use
  the plain operators, so that an overflow that libwebp does not expect is caught.
- Pointers into buffers become a slice or `Vec` and an index. A C pointer pair (`src`, `src_end`)
  becomes two indices.
- Prefer `for` and `while` loops with plain bodies to iterator chains. No closures that capture
  `&mut`, no `dyn`, no `Cell`/`RefCell`, no `Rc`, no match guards.
- Keep functions small where the C does; do not inline helpers by hand, and do not merge loops.
- A lookup table of the C is a `const` array (or a `static`) with the same values. Generate large
  tables from the C source with a script rather than typing them, and keep the script in `tools/`.

**Not ported:** of the incremental decoder all but RGBA into its own memory (`dec_webp/src/idec_dec.rt`
says what differs from `idec_dec.c`), threads (`mt_method` is 0), cropping, rescaling, dithering and alpha dithering, output
color spaces other than RGBA (and the lossless decoder's own BGRA), SIMD variants (the plain C
function is the one to port: `*_C`), the encoder, the muxer. Where a C function branches on one of
these, keep the branch that runs for `WebPDecodeRGBA` / `WebPAnimDecoder` with default options,
and note the others as not ported in a comment.

**The version ported** is libwebp's `main` at `7dbad401` (2026-12-23), the commit that `../libwebp` is at. The first port was of
`646eb380` (2026-11-06); "moving to a newer libwebp" in `PROOFS-STATUS.md` says what changed.

**Do not fix libwebp.** (Five exceptions, decided by the user and marked `DEVIATION from libwebp` in the code: a one-byte VP8
partition, an ALPH chunk before VP8L, a 'VP8X' chunk of more than ten bytes, and the reserved bits of an 'ALPH' chunk and of the 'VP8X' flags. See `PROOFS-STATUS.md`; what should go to
libwebp is in `UPSTREAM.md`.) If the C accepts a corrupted file, so does the port. If you believe the C
reads out of bounds or overflows on some input, do not paper over it: write it down with the input
that shows it.

## Interfaces between crates

`dec_common/src/lib.rt` is written: `VP8StatusCode`, `WebPCspMode`, `VP8Io` (no pointers),
`VP8IoHooks` (the `setup`/`put`/`teardown` hooks, as a trait), `WebPDecBuffer` (RGBA view only),
`webp_io_init_from_options`. Read it. If you need a change there, make the smallest one and say so
in your notes.

`dec_vp8l` gives:

```rattle
pub fn vp8l_check_signature(data: &[u8]) -> bool;                       // VP8LCheckSignature
pub fn vp8l_get_info(data: &[u8]) -> Option<(usize, usize, bool)>;      // VP8LGetInfo: width, height, has_alpha
pub struct VP8LDecoder<'a> { pub status: VP8StatusCode, .. }
impl<'a> VP8LDecoder<'a> { pub fn new() -> Self; }                       // VP8LNew
pub fn vp8l_decode_header<'a>(dec: &mut VP8LDecoder<'a>, data: &'a [u8], io: &mut VP8Io) -> bool;     // VP8LDecodeHeader
pub fn vp8l_decode_image(dec: &mut VP8LDecoder<'_>, io: &mut VP8Io, output: &mut WebPDecBuffer) -> bool; // VP8LDecodeImage

// alpha_dec.c. `AlphaState` holds what the C keeps in VP8Decoder for alpha: alph_dec,
// alpha_plane_mem / alpha_plane, alpha_prev_line, is_alpha_decoded.
pub struct AlphaState { .. }
impl AlphaState { pub fn new() -> Self; pub fn alpha_plane(&self) -> &[u8]; }
/// VP8DecompressAlphaRows. Gives the offset in `alpha_plane()` of row `row` (the C returns a
/// pointer there), or None on error.
pub fn vp8_decompress_alpha_rows(state: &mut AlphaState, alpha_data: &[u8], io: &VP8Io, row: usize, num_rows: usize) -> Option<usize>;
```

`dec_vp8` gives:

```rattle
pub fn vp8_check_signature(data: &[u8]) -> bool;                                  // VP8CheckSignature
pub fn vp8_get_info(data: &[u8], chunk_size: usize) -> Option<(usize, usize)>;    // VP8GetInfo
pub struct VP8Decoder<'a> { pub status: VP8StatusCode, pub alpha_data: Option<&'a [u8]>, .. }
impl<'a> VP8Decoder<'a> { pub fn new() -> Self; }                                  // VP8New
pub fn vp8_get_headers<'a>(dec: &mut VP8Decoder<'a>, io: &mut VP8Io, data: &'a [u8]) -> bool;   // VP8GetHeaders
pub fn vp8_decode<H: VP8IoHooks>(dec: &mut VP8Decoder<'_>, io: &mut VP8Io, hooks: &mut H) -> bool; // VP8Decode
```

`dec_webp` gives `webp_get_info`, `webp_get_features`, `webp_decode_rgba` (what `ref_decode still`
does: `WebPGetFeatures`, then `WebPDecode` into `MODE_RGBA`), and `demux` gives `WebPDemux` and
`WebPAnimDecoder`.

Exact signatures may have to move a little once the code is written. Keep the names, and write
down every change in your notes so the crate above can follow.

## Testing against libwebp

`tools/ref_decode` (source beside it, `tools/build_ref.sh` rebuilds it) is libwebp itself on its
plain C paths. Its header comment gives its four modes and the exact bytes it writes:

```sh
tools/ref_decode still IN.webp OUT    # "OK w h\n" + RGBA, or "ERR status\n"
tools/ref_decode yuv   IN.webp OUT    # the Y, U, V, A planes before color conversion
tools/ref_decode anim  IN.webp OUT    # every canvas of WebPAnimDecoder
tools/ref_decode info  IN.webp OUT    # WebPGetFeatures
```

A test program of the port writes the same bytes for the same mode, and `cmp` decides. Inputs:

- `../corpus-src/libwebp-test-data/*.webp`: 131 valid files of every kind;
- `../fuzz/corpus/diff/`: 7,274 files from fuzzing, many corrupted, some animated;
- `../fuzz/repro/*/`: the inputs behind `../FINDINGS.md`.

The port has to agree with `ref_decode` on all of them: the same OK or ERR with the same status
code, and the same bytes. It must never abort: an abort is a bug in the port, or an input on
which libwebp itself misbehaves, and either is worth knowing. Run the corpus in parallel
(`xargs -P 32`) and keep the script in `tools/`.

## Notes

Keep `notes/WHO.md`: what is done, what differs from the C and why, every interface that changed,
every Rattle or AnTT pitfall that cost you time (one line each, so the next person skips it), and
what is open. Say plainly what was not tested.

## The specification in AnTT

`spec/specs/Bits.antt` shows the style. The translation is definition by definition, with the
Lean name and the RFC section in a comment above each, in the same order as the Lean file, one
`.antt` file per `.lean` file.

| Lean | AnTT |
|---|---|
| `ByteArray` | `List ℕ` of numbers below 256 |
| `Array α`, `List α` | `List α`; `a.getD i d` is `get_or a i d`, `setIfInBounds` is `set` (`native.List`) |
| `Nat` | native `ℕ` (`Prim.Native.Nat`), the one that clauses of Rattle contracts use |
| `UInt32`, `UInt8` and their operators | `ℕ` with the reduction written out: `(a + b) % 2 ^ 32`, `a / 2 ^ k`, `bit_and`, `bit_or`, `bit_xor` |
| `Int` | `ℤ` of the prelude (`pos`, `+ℤ`, `<ℤ`, ..); see `antt/lib/native/src` for its laws |
| `Except String α` | `Option α`: the messages are dropped, since no theorem needs them |
| `StateT Nat (Except String)` (the bit position) | a function `ℕ → Option (α × ℕ)`, with `>>=` and `pure` so that `do` reads the same; `rattle/examples/zlib/format/specs/Parser.antt` is a model |
| `structure` | `record`; `inductive` | `data` |
| `Prop`, relations such as `Demux d L` | a `data` family or a function into `Type 0` |
| `termination_by` | structural recursion on fuel, with a comment that says why the fuel is never used up |
| `for` in `Id.run do` | a recursive function on the count |
| `def` | `abbrev pub` if small or if types and clauses must compute through it, else `unfoldable pub` |

Write an index as `suc n`, never `n + 1`. Definitions do not unfold for their users unless they are
`abbrev` or the user says `unfolding`. Closed terms compute, so a translation can be tested: state
a small instance in `proofs/` and prove it by `refl`, with values taken from running the Lean
(`cd ../webp-lean && lake env lean --run ..` or `lake exe webp-lean ..`). Do this for each file.
A wrong value is refused with both sides printed.
