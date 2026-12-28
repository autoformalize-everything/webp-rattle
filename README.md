# webp-rattle

libwebp's decoder (`main` at `7dbad401`, 2026-12-23) ported to [Rattle](https://github.com/anthropics/rattle), with the WebP specification of
`../webp-lean` translated to AnTT, and proofs that tie the two together.

Three things are here, and they are verified to different degrees. Read the tables below as the
claim; nothing beyond them is claimed.

## 1. The port (memory-safe, bit-exact against libwebp but for five choices)

A function-by-function port of libwebp's decoding side (plain-C paths, no SIMD, no threads,
RGBA output only), in Rattle's Rust dialect. `bazel build` verifies every
library crate: no `unsafe`, no `proved = False` on a library. In this dialect that verdict means
memory safety: an out-of-range index, an overflow of a checked operator, or a bad shift stops the
program instead of corrupting memory.

| Crate | libwebp files | Lines |
|---|---|---|
| `dec_common` | `decode.h` types: status codes, `VP8Io`, `WebPDecBuffer` | 155 |
| `utils_vp8l` | `bit_reader_utils` (VP8L half), `huffman_utils`, `color_cache_utils` | 771 |
| `dsp_lossless` | `dsp/lossless.c`, `dsp/filters.c` (unfilters) | 1,082 |
| `dec_vp8l` | `dec/vp8l_dec.c`, `dec/alpha_dec.c` | 2,783 |
| `utils_vp8` | `bit_reader_utils` (VP8 half), `bit_reader_inl_utils.h` | 283 |
| `dsp_dec` | `dsp/dec.c`, `dsp/dec_clip_tables.c` | 1,386 |
| `dec_vp8` | `dec/vp8_dec.c`, `frame_dec.c`, `tree_dec.c`, `quant_dec.c` | 3,361 |
| `dsp_yuv` | `dsp/yuv.c`, `upsampling.c`, `alpha_processing.c` (RGBA paths) | 268 |
| `dec_webp` | `dec/webp_dec.c`, `io_dec.c`, `buffer_dec.c`, `idec_dec.c` | 1,393 |
| `demux` | `demux/demux.c`, `demux/anim_decode.c` | 1,733 |

Test programs (not proved): `cli` (`webp_cli still|anim|info|demux IN OUT`, `webp_cli inc LIST OUT`), `dec_vp8_cli`,
`dec_vp8l_cli`.

Compared with libwebp itself (`tools/ref_decode.c`, linked against `../build/libwebp-tools`),
byte for byte, corrupted files included (`tools/test_all.sh`):

| Mode | Files | Identical | Different | Aborted | Skipped |
|---|---|---|---|---|---|
| still (RGBA or status) | 7,457 | 7,394 | 54 | 0 | 9 (over 2^24 pixels) |
| anim (every composed frame) | 7,457 | 7,323 | 125 | 0 | 9 (same) |
| info (`WebPGetFeatures`) | 7,457 | 7,405 | 52 | 0 | 0 |
| demux (frames and chunks found) | 7,457 | 7,393 | 64 | 0 | 0 |

Every difference comes from one of five choices of the user, where the port follows the specification
instead: a one-byte VP8 partition, an ALPH chunk before a VP8L chunk, a 'VP8X' chunk of more than ten bytes, and reserved bits in an 'ALPH' chunk or in the 'VP8X' flags (`PROOFS-STATUS.md`, "Where
the port follows the specification and not libwebp"). Against libwebp with these choices patched in, 223,677 files,
most of them made by fuzzing, gave no difference (same place).

The files are `../corpus-src/libwebp-test-data`, `../fuzz/corpus/diff` and `../fuzz/repro`.
Per-stage tests (`tools/test_lossy.sh`, `test_lossy_crop.py`, `test_lossless.sh`,
`test_output_stage.sh`) and generated inputs (mutated containers and animations, large images that
reach the sliding windows) are described in `notes/V.md`, `notes/L.md`, `notes/W.md`, with what
each leaves untested.

Apart from these five, the port follows libwebp where libwebp and the specification differ
(`../FINDINGS.md`). Where the C relies on wrapping or on a
pointer that leaves its buffer without being read, the port says so explicitly; each such place is
listed under "Deviations" in the notes.

### `webp`: the crate to use, which is not a port

`webp::decode_webp(bytes, mode)` decodes a still image. The caller says what to do with a file that breaks the specification
but that libwebp decodes: `Decoding::Lenient` decodes it, and lists what is wrong in `Decoded::warnings`; `Decoding::Strict` refuses it.

```rust
let decoded = decode_webp(bytes, Decoding::Lenient)?;   // decoded.image.{width, height, rgba}, decoded.warnings
```

The same choice is there for animations and for the demuxer. Both take stills too, as one frame:

```rust
let mut dec = AnimationDecoder::new(bytes, Decoding::Strict)?;   // dec.info(), dec.warnings()
while let Some(frame) = dec.next_frame() { let frame = frame?; } // frame.image is the whole canvas; frame.timestamp is when it ends, in ms

let file = demux_webp(bytes, Decoding::Lenient)?;                // file.frames, .iccp, .exif, .xmp, .loop_count, .background, .warnings
```

`check_webp(bytes)` lists what is wrong with a file as far as can be seen without decoding it. These four functions take any input: they
refuse one of 2 GiB or more with `Error::TooLarge`. What is proved of these, and what is only
tested, is in `PROOFS-STATUS.md`, "The crate `webp`: strict and lenient". `dec_webp` and `demux` keep libwebp's own functions.

## 2. The specification (AnTT, pinned to the Lean)

`spec/` (RFC 9649 lossless, alpha, animation, container, top-level decoding) and `spec_vp8/`
(RFC 6386 key frames) are definition-by-definition translations of `../webp-lean/WebP/Spec`, with
the Lean name above each definition. Every definition is tested by `refl` against values printed
by the Lean original (about 280 tests in `spec/proofs/*Tests.antt`, 1,811 in `spec_vp8/proofs/`),
including 40 whole lossless streams and 15 whole VP8 key frames. The generators are in
`spec/testgen/` and `spec_vp8/testgen/`. `notes/S1.md` and `notes/S2.md` list every rendering
that is not literal (`Except String` is `Option`, `UInt32` is `ℕ` with `% 2 ^ 32` written out,
`termination_by` is fuel) and the limits of the tests (no VP8 frame above 2x2 macroblocks fits
AnTT's step budget; lossless tests go to 8x8 pixels).

Lean theorems about the specification alone, translated and proved:
`spec/proofs/SpecFacts.antt` (6) and `spec/proofs/SpecUnique.antt` (13: a file has at most one
layout, and at most one decoding).

## 3. Proofs that the port computes the specification

The method and the shape of every statement are in `PROOFS.md`. Since the port is libwebp, and
libwebp is not the specification on every input, each theorem says: wherever the specification
accepts, the port gives what the specification gives. Any further hypothesis is named in the
statement.

The main theorem, `port_decodes` in `demux/specs/Port.antt`, goes from the bytes of a file to its pixels, for stills and
animations, lossless and lossy, with and without alpha. The incremental decoder is proved to
end with the same picture for a still image, however the file is cut into pieces. Every call is proved to end, on
any input, valid or corrupted, and never to panic, in all eleven library crates; what is left is a lack of memory or stack. Inputs have to be shorter than 2 GiB: a `requires` in the port's crates, a check at run time in `webp`. `PROOFS-STATUS.md` has its conditions, what is proved function by
function, and what is open.

## Building

It needs x86-64 Linux with AVX2, `gcc`, [Bazelisk](https://bazel.build/install/bazelisk) installed as `bazel`, and the Rattle
toolchain. Rattle publishes no built compiler, so build it once; its README says four to six hours on 12 cores with 32 GiB of
memory, and lists what that needs (rustup, and more):

```sh
git clone https://github.com/anthropics/rattle && cd rattle
git checkout 3237c1496bb7566637d2bacf51c67d8c984d4e56    # the version that these proofs were checked with
(cd antt && rustup target add x86_64-unknown-linux-musl) && rattle/bootstrap.sh
```

Then say where that clone is, and build:

```sh
export RATTLE_DIR=/path/to/rattle    # the folder that holds rattle/ and antt/
bazel build //...                    # compile and verify everything
```

Without `RATTLE_DIR` it is looked for in `../rattle`. To set it once for all, put
`common --override_module=rattle=/path/to/rattle/rattle` in `user.bazelrc` here (git ignores that file).

Shorter output, and the comparison with libwebp:

```sh
tools/b.sh build //...                      # compile and verify everything; exit 0 is the verdict
tools/b.sh run //CRATE:CRATE.dev -- --only PREFIX   # open goals of one crate, while proving
tools/build_ref.sh && tools/test_all.sh     # compare with libwebp
```

Paths that start with `../` (`../webp-lean`, `../FINDINGS.md`, `../libwebp`, `../fuzz`) are in the repository that this one is
developed in, not here. The build doesn't need them; the comparisons and the test generators do. `PORTING.md` has
the conventions of the port; `notes/` has one file per workstream.

## License

The BSD license of libwebp, which this is derived from (`LICENSE`), with libwebp's patent grant (`PATENTS`).
