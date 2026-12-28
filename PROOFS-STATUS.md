# What is proved about the port, and what is not

"Proved" below means: `bazel build` of the crate exits 0 with the contract in the source, no hole,
no axiom, nothing marked unproved, and a bug planted in the body was refused. Every statement is
conditional in the way `PROOFS.md` describes. Exact contracts and lemma statements are in the
`notes/` file named in each row.

## The main theorem: from a file to its pixels

`demux/specs/Port.antt`, for every kind of file: stills and animations, lossless, lossy, and lossy with alpha. If the
specification decodes a file, in libwebp's mode (the quirks below), and the file meets the conditions in the
table, then, if memory and stack suffice (every call ends, and none panics: see "Every call ends" and "Panics" below):

- **a still image**: `webp_decode_rgba` gives `Ok` with exactly the specification's size and RGBA bytes;
- **an animation**: `webp_anim_decoder_new` gives a decoder, and any sequence of calls of `get_next` shows the
  specification's canvases in order, all of them, and then `None`.

| Theorem | For |
|---|---|
| `port_decodes` | all files that meet the conditions |
| `port_decodes_lossless` | files with lossless images only; no condition on the image data |
| `port_decodes_exact` | the specification without quirks, for files on which no quirk matters (`QuirkFree`) |

Each condition is on the bytes of the file:

| Condition | Files that it leaves out | `../FINDINGS.md` |
|---|---|---|
| `AllPacked` (animations) | an unknown chunk in front of a frame's image | 18 |
| `HeadersPass` (lossy) | a partition that starts with 255, an empty last partition | VP8 table 3, 4 |
| `StreamFits` (lossy) | segmentation without data, levels, quantizers and coefficients out of range | VP8 table 6 to 10 |
| `StreamLasts` (lossy) | compressed data that run out too early | VP8 table 1, 2 |
| `AlphaPlain` (lossy with alpha) | a preprocessing of 2 or 3 (undefined values) in the 'ALPH' header | 10 |
| `QuirkFree` (exact theorem only) | a macroblock where the inner-edge rules differ; frames that blend and are not opaque | VP8 table 11; 12, 16 |

`demux/specs/PortWitness.antt` proves all conditions, and applies the theorems, on six small files: a lossless still, a
lossy still, lossy stills with raw and with compressed alpha, an animation with a lossless and a lossy frame,
and one whose lossy frame has alpha. libwebp, the Lean decoder and the port show the same pixels on them.

**Not proved:**

- that memory and stack suffice: a call that runs out of either aborts;
- files of 2 GiB and more: `webp_decode_rgba`, and `get_next` for its decoder's input, require less (see "Panics");
- anything about files that the specification refuses, or that the conditions leave out;
- a still image given to `webp_anim_decoder_new` (`AnimationDecoder` of the crate `webp` has a theorem for stills, see below);
- `has_alpha`, times, loop counts and the background colour are not in this statement (all but `has_alpha` are in
  `animation_is_right`, see "The crate `webp`"; for `has_alpha` and
  times see the table below);
- `StreamLasts` is sufficient, not necessary: libwebp also decodes some files that miss it by a few bits. With bit counters
  in an instrumented libwebp, all 88 lossy files of libwebp's test data and 564 other valid ones meet
  its equivalent; the condition itself was not evaluated on them;
- that the translated specification says what the RFCs say (it is tested against the Lean original).

A failed lossy decode cannot be reported as Ok (`lossy_ok`, on `decode_into`, `webp_decode` and `webp_decode_rgba`).

## Every call ends

Every function of the port (all crates but `pilot` and the test programs) is `#[total]`: on any input that meets its `requires`,
of any file, valid or not, a call ends, and it does not end with a panic (next section).

- There is no condition but for the functions that are generic over the output hooks (`vp8_decode` and the five below it in `dec_vp8`), which end if the hooks' methods do. The port's own hooks do.
- Each loop has a measure in `proofs/Invariants.antt`. Those that are not a plain counter: the pixel loops of `dec_vp8l` count
  `src_last - src`, which the sliding window does not change; the loop over the transforms counts the free slots of the four;
  the demuxer's chunk loop counts the bytes that are left. `ReadHuffmanCodes`, `ReadTransform` and `DecodeImageStream`, which call
  one another, have sizes that go down with the level.
- libwebp's `assert`s that the port keeps are `std::process::abort()`, which counts as a panic.

## Panics

What a function needs so as not to panic is a `requires`, which each caller proves, and the function is `#[total]`. (Before, these
conditions stood in `panics_only_if` clauses, which no caller had to meet.) They hold on every stream, corrupted or not.

- `utils_vp8`, the boolean decoder: every function is `#[total]`. A reader has to be `Sound` (`utils_vp8/specs/NoPanic.antt`).
- `dec_vp8` proves that its readers are `Sound` at every call: the header's, and each token partition's (`Readable`,
  `dec_vp8/specs/NoPanic.antt`).
- `utils_vp8l`: every function is `#[total]`: the lossless bit reader and the colour cache (`utils_vp8l/specs/NoPanic.antt`), and
  the Huffman table builder with its segments (`utils_vp8l/specs/SafeBuild.antt`). The builder needs at most 65536 code lengths,
  1 to 15 root bits, and, when it stores a table, room for the size that the first pass returned and code lengths that the pass
  accepted (`Fed`). The segments have to be `Stocked`: the current one is the last, and its free part starts inside it.
- `dec_vp8l` meets those conditions at every call, on any data (`Stocked` is kept from group to group, `dec_vp8l/specs/Stock.antt`). libwebp reads several symbols between two refills without a look
  at the bit position, so this needs that a symbol takes at most 15 bits, which holds because an accepted code is complete
  (`lemmas/specs/HuffmanCover.antt`). `SafeDec` (`dec_vp8l/specs/SafeTables.antt`) says it of all tables of a decoder, and that each
  pixel's code group exists; `vp8l_decode_header` gives it and `vp8l_decode_image` requires it. For the alpha plane it goes
  through `dec_vp8` as `StateSafe`. In the pixel loops the position is at most 96 at the head and 64 after a fill. The
  functions' own indexing and arithmetic: see below.
- `VP8InitBitReader` asserts that its input is shorter than 2^31 bytes. That is a `requires` of `decode_into`, `webp_decode`,
  `webp_decode_rgba` and `webp_anim_decoder_get_next`, for lossless files too, where libwebp has no such limit. `cli/src/main.rs`
  is plain Rust, where no `requires` is checked, so it tests the size itself.
- `dsp_lossless`: every function is `#[total]`. A row function needs offsets with room behind them, and transform data that covers
  the rows (`dsp_lossless/specs/Safe.antt`).
- `dec_vp8l` meets those conditions at every call, on any data. After a header the transforms are `Valid`
  (`dec_vp8l/specs/SafeTransforms.antt`). In both pixel loops the window has room at each call of the row functions and after each
  shift; that proof follows positions only, never pixels (`SafePixels.antt`). A call that stops at a row leaves a state that the
  next call can take up (`Paused`), which the alpha decoder needs.
- The alpha rows (`dec_vp8l/specs/SafeAlpha.antt`, `dec_vp8/specs/SafeAlphaRows.antt`): `vp8_decompress_alpha_rows` requires that the
  picture is not cropped, that at most 24 rows are asked for, and that they follow those of the call before (`StateHeld`). `dec_vp8`
  proves it for each macroblock row. For a decoder with an ALPH chunk, `vp8_decode` requires that the header was read and that the
  hook `setup` leaves the picture whole (`AlphaReady`); `decode_into` proves both.
- `vp8l_decode_image` requires room for the picture in the output buffer, where the last row can be shorter than the stride, as in
  libwebp's `CheckDecBuffer`. `decode_into` proves it, for the caller's memory too.
- `dec_common`: every function is `#[total]`.
- `dec_vp8l`: all 90 functions are `#[total]`, on any data. Besides the above it rests on:
  - sizes and positions of the windows, copies and rows (`dec_vp8l/specs/SafeRoom.antt`, `SafeCopies.antt`, `SafeIndex.antt`);
  - each table holds only symbols of its own alphabet, so that the shifts and table lookups that follow a symbol are in range
    (`SafeSymbols.antt`);
  - every group that is made has a name in the stream, so all groups have safe tables, not only those that a pixel uses
    (`Onto` in `Entropy.antt`, `AllNamed` in `SafeGroups.antt`);
  - the image of the group indices covers the picture (`Covers`), and there are at most four transforms, because each kind sets
    its own bit of `transforms_seen` (`Seated`, both in `SafeState.antt`). `vp8l_decode_header` gives both, as `Steadfast`, and
    `vp8l_decode_image` requires it.

  The proofs are in `dec_vp8l/proofs/NoPanic*.antt`. The header readers and the alpha entry points require data shorter than 2^60
  bytes; `decode_into` proves it from its own limit of 2^31.
- `dsp_yuv` and `dsp_dec`: every function is `#[total]`. They need rows, blocks and edges inside their buffers, a known prediction
  mode, and filter limits below 2^30. The inverse transforms cannot overflow on any 16-bit coefficients.
- `dec_vp8`: all 57 functions are `#[total]`, on any data. Between macroblocks the decoder is `Tidy`
  (`dec_vp8/specs/SafeDecoder.antt`): its buffers cover the picture, and its tables hold small numbers. A header gives `HeaderSmall`
  (at most 1024 macroblocks each way, at most 8 partitions, bounded filter levels and quantizers), which `vp8_decode` requires.
  `Laid` and `ModesKnown` (`SafeFrame.antt`) say where the caches lie and that the modes are known ones.
- The output hooks (`VP8IoHooks` in `dec_common`) say what `put` needs (`Able`, `RowsGiven`, `AlphaRoom`) and `setup` (`Fits`).
  `dec_vp8` proves it for each row that it hands on, and `dec_webp` so meets the preconditions of `dsp_yuv`.
- `vp8_decode` requires that the header was read, that `setup` leaves the picture whole, and that the picture is at most
  `16 * mb_w` wide. `decode_into` proves these. `decode_into` and `webp_decode` require a stride below 2^31.
- `dec_webp`: all 65 functions are `#[total]`, on any data. `decode_into` also requires hooks that have not run yet
  (`last_y ≡ 0`); `webp_decode` makes them. The hooks count their rows (`Able`), and they never change the length, the
  dimensions or the stride of the output buffer, nor whose memory it is (`Size`).
- `demux`: all 80 functions are `#[total]`, on any data. The cursor stays in the file, and so does each frame and chunk that is
  stored (`Parsing`, `Browsable`), and in a file that was demuxed whole each frame lies in the canvas (`AllFit`). `get_next`
  requires `Playable`, which `webp_anim_decoder_new` gives and `get_next` and `reset` keep (`demux/specs/SafeDemux.antt`).
- **No frame is decoded past the end of the canvas**, whatever the file. libwebp decodes a frame straight into the canvas. The
  port decodes into a buffer and copies back; it used to stop the program if libwebp would have written past the canvas. That
  check is gone, because it is proved that this cannot happen (the last `prove!` after `webp_decode` in `get_next`): a frame that
  `StoreFrame` took whole has the size that the header of its image chunk states (`Genuine`, `demux/specs/ImageSize.antt`),
  `webp_decode` decodes to that size (`SizedAt`, `dec_webp/specs/Size.antt`), and the demuxer checked that a frame of that size
  lies in the canvas.
- Not covered: the command-line programs, which are plain Rust, and memory and stack.

## Proved

| Code | Against the specification's | Notes |
|---|---|---|
| `pilot`: `VP8LReadBits` + `ShiftBytes` (slow path; the study that `PROOFS.md` walks through, superseded by `utils_vp8l`) | `read_bits_val` (`spec/specs/Bits.antt`) | `PROOFS.md` |
| `dsp_yuv`: `mult_hi`, `vp8_clip8`, `vp8_yuv_to_r/g/b`, `vp8_yuv_to_rgb(a)` | `mul_hi`, `clip8`, `yuv_to_r/g/b`, `put_rgba` (`spec_vp8/specs/ToRGBA.antt`) | `notes/P6.md` |
| `dsp_yuv`: `upsample_rgba_line_pair`, `load_uv` (every width ≥ 1, with or without a bottom row) | `upsample_line_pair` | `notes/P6.md` |
| `dsp_yuv`: `yuv_to_rgba_row`, `webp_sampler_process_plane`, `dispatch_alpha` | the per-pixel conversion (the specification has no point sampler); an exact description of the bytes written and of the returned flag | `notes/P6.md` |
| `utils_vp8`: `vp8_init_bit_reader` (with `vp8_bit_reader_set_buffer`, `vp8_load_new_bytes`, `vp8_load_final_bytes`) | `init_bool_decoder` (`spec_vp8/specs/BoolDecoder.antt`), for one byte, and for two bytes or more whose first is not 0xff | `notes/P4.md`, `notes/P17.md` |
| `utils_vp8`: `vp8_get_bit`, `vp8_get`, `vp8_get_value`, `vp8_get_signed_value`, `vp8_get_signed` | `bool_get`, `get_uint`, `get_int`, and the sign step of `Tokens.antt`, under `Within` (see below) | `notes/P4.md` |
| `dsp_lossless`: `vp8l_add_pixels`, `average2/3/4`, `clip255`, `clamped_add_subtract_full/half`, `select`, `color_transform_delta`, `vp8l_sub_sample_size` | `add_pixels`, `average2`, `clamp_add_subtract_full/half`, `select`, `color_transform_delta`, `sub_sample_size` (`spec/specs/Lossless.antt`) | `notes/P3.md` |
| `dsp_lossless`: `vp8l_predictor0_c` .. `13_c`; `predictor_add0_c` .. `13_c`, `vp8l_predictors_add` (rows) | `predict mode left top top_right top_left` | `notes/P3.md` |
| `dsp_lossless`: `vp8l_add_green_to_blue_and_red_c`, `vp8l_transform_color_inverse_c` (rows) | `inverse_subtract_green`, `inverse_color_pixel` | `notes/P3.md` |
| `dsp_lossless`: `color_space_inverse_transform_c`, `predictor_inverse_transform_c` on a band of rows, in the layout `apply_inverse_transforms` uses, so that bands chain | the same rows of `inverse_color`, `inverse_predictor` of the whole image | `notes/P3.md` |
| `dsp_dec`: clip tables `vp8_ksclip1/2`, `vp8_kclip1`, `vp8_kabs0`, `clip_8b` | `saturate_int8`, `saturate_int5`, `saturate_uint8`, `iabs`, `clamp255` (`spec_vp8/specs`) | `notes/P7.md` |
| `dsp_dec`: `transform_wht_c`; `transform_one_c`, `transform_dc_c`, `transform_ac3_c`, `transform_two_c`, `transform_uv_c`, `transform_dc_uv_c` and the `vp8_transform*` wrappers | `walsh`; `idct_add` (`IdctAdd.antt`), under `WalshFits` / `ColumnsFit`; each also has an `exact` clause that holds on every input | `notes/P7.md` |
| `dsp_dec`: `hev`, `needs_filter(2)_c`, `do_filter2/4/6_c`; `simple_v/h_filter16(i)_c`, `filter_loop26/24_c`, `v/h_filter16(i)_c`, `v/h_filter8(i)_c` and the `vp8_*filter*` wrappers | `high_edge_variance`, `simple_threshold`, `normal_threshold`, `filter_common`, `filter_mb_edge` and the three edge loops (`LoopFilter.antt`); no hypothesis on the data | `notes/P7.md` |
| `dsp_dec`: 16x16 and 8x8 predictors (TM, V, H, DC and the border variants), `tm4_c`, `dc4_c`, `vp8_pred_luma16`, `vp8_pred_chroma8` | `predict_tm_nxn`, `predict_v_nxn`, `predict_h_nxn`, `predict_dc_nxn` (`Predict.antt`); the border variants under `SameBorders` / `Borders` | `notes/P7.md` |
| `dsp_dec`: the 4x4 predictors `ve4_c`, `he4_c`, `rd4_c`, `vr4_c`, `ld4_c`, `vl4_c`, `hd4_c`, `hu4_c`, and `vp8_pred_luma4` for all ten modes | `predict4x4` at the specification's mode number (libwebp's 4, 5, 6 are the specification's 5, 6, 4) | `notes/P7b.md` |
| `utils_vp8l`: `vp8l_init_bit_reader`, `vp8l_read_bits`, `shift_bytes`, `vp8l_prefetch_bits`, `vp8l_set_bit_pos`, `vp8l_is_end_of_stream`, `vp8l_fill_bit_window`, `vp8l_do_fill_bit_window` (with the 4-byte fast path) | `read_bits_val` at the specification's bit position; after a fill 32 bits are in the window or the stream is at its end; eos is not set while the position is inside the data | `notes/P2.md` |
| `utils_vp8l`: `get_next_key`, `replicate_value`, `next_table_bit_size`, `build_huffman_table`, `vp8l_build_huffman_table` | `build` (`spec/specs/Prefix.antt`): if the specification accepts the code lengths, both passes return the same nonzero size and the stored two-level table, looked up as `ReadSymbol` does, gives `code.decode` (`table_decodes`, `stored_decodes`); conversely a nonzero result means the specification accepts (`accepted_build`) | `notes/P2.md` |
| `utils_vp8l`: the color cache (`vp8l_hash_pix`, `vp8l_color_cache_init/lookup/set/insert/get_index/contains/clear/copy`) | `cache_index`, `cache_insert`, the initial cache of `cache_size bits` zeros (`spec/specs/Lossless.antt`), for `1 ≤ bits ≤ 11` | `notes/P11.md` |
| `dsp_lossless`: alpha unfilters `none/horizontal/vertical/gradient_unfilter_c`, `gradient_predictor_c`, `webp_unfilters` (a row at a time, first row and first pixel included, in place or from an input slice) | `value`, hence that row of `unfilter` (`spec/specs/Alpha.antt`) | `notes/P5.md` |
| `dsp_lossless`: `map_argb_c`, `map_alpha_c`, `color_index_inverse_transform_c`, `vp8l_color_index_inverse_transform_alpha` (bits 0..3, the unrolled and tail loops, in place) | the same rows of `inverse_color_indexing` | `notes/P5.md` |
| `dsp_lossless`: `vp8l_inverse_transform` (all four kinds on a band, with the predictor's carried row so that bands chain) | one step of `apply_inverse_transforms` (`transform_step`, `apply_step`) | `notes/P5.md` |
| `dec_webp`: `get_le16/24/32`, `has_tag`, `parse_riff`, `parse_vp8x`, `parse_optional_chunks`, `parse_vp8_header` | the specification's `u16/u24/u32`, tags, `RiffFile` header, VP8X chunk, and the walk along `ChunkSeq` to the bitstream chunk with the last ALPH before it (`spec/specs/Container.antt`) | `notes/P9.md` |
| `dec_webp`: `webp_get_features`, `get_features`, `webp_get_info` | for every file that the specification decodes in libwebp mode: status OK, and width, height, `has_animation` and `has_alpha` are the output's (`FeaturesOf`). Against RFC 9649's own output the same, with `has_alpha` under `AlphaMatches` (`FeaturesOfExact`) | `notes/P16.md` |
| `dec_webp`: `parse_headers_internal`, `webp_parse_headers`, `mkfourcc`, `check_size_overflow` | the layout's bitstream, alpha chunk and canvas; a raw VP8/VP8L chunk; a still gives OK and its headers, an animation libwebp's error status | `notes/P9.md`, `notes/P16.md` |
| `dec_vp8`: `get_large_value`, `get_coeffs_fast` / `get_coeffs` | `token_value`, `block_tokens` (`spec_vp8/specs/Tokens.antt`): the stored coefficients are the specification's block (dequantized, zigzag order, `to_short` on both sides), `min result 15` is its end position, the readers agree afterwards | `notes/P8.md` |
| `dec_vp8`: `parse_residuals` | `decode_mb_tokens`: readers, left and above non-zero contexts and the 384 coefficients, with libwebp's WHT (and its DC-only shortcut) in place of the specification's; under `WalshFits` that is `fixup_dc_coeffs` | `notes/P8.md` |
| `dec_webp`: `min_buffer_size`, `check_dec_buffer`, `allocate_buffer`, `webp_allocate_dec_buffer`, `webp_free_dec_buffer`, `custom_setup`, `emit_fancy_rgb`, `emit_sampled_rgb`, `get_alpha_source_row`, `emit_alpha_rgb`, `custom_put`, `custom_teardown` | `output_is_picture`: calls of `custom_put` that hand in a frame's rows from top to bottom, in any split that `Cut` allows, leave the specification's `frame_to_rgba` (with the alpha plane, if there is one) in the buffer and change no other byte. RGBA, without cropping, scaling or flipping | `notes/P19.md` |
| `dec_webp`: `decode_into`, `webp_decode` | for a lossless still of the specification the status is OK (under `Provided`). For the data of an animation frame: a lossless one is painted at the canvas's stride and all other bytes are kept (`frame_lossless`); a lossy one goes to `vp8_decode` with exactly the chunk's payload and the ALPH chunk's (`frame_lossy`) | `notes/P19.md`, `notes/P21.md` |
| `dec_common`: `VP8IoHooks` | the trait's ghost relations `Sets`, `Puts`, `Tears`, which `dec_webp`'s hooks satisfy: how the lossy decoder can speak of its calls | `notes/P20.md` |
| `demux`: `blend_channel_non_premult`, `blend_pixel_non_premult`, `blend_pixel_row_non_premult`, `get_pixel`, `put_pixel`, `channel_shift` | `exact`: a pure model of libwebp's integer blend. Against `blend_alpha` / `blend_color` (`spec/specs/Anim.antt`): see "Animation" below | `notes/P12.md` |
| `demux`: `is_full_frame`, `zero_fill_frame_rect`, `find_blend_range_at_row`, `zero_fill_canvas`, `copy_canvas` | `dispose_frame` on the rectangle; the blank canvas; exact descriptions | `notes/P12.md`, `notes/P16.md` |
| `demux`: `is_key_frame`, `webp_anim_decoder_get_next`, `webp_anim_decoder_reset`, `webp_demux_get_frame` | one successful call is one `step_with libwebp_quirks` (`spec/specs/AnimQuirks.antt`); `n` successful calls show the first `n` canvases of the specification's output in libwebp mode (`run_is_decodes`) and return its first `n` timestamps (`run_timestamps`). Unconditional for lossless frames: see "Animation" | `notes/P13.md`, `notes/P16.md`, `notes/P21.md` |
| `demux`: `webp_demux`, `webp_demux_internal`, `read_header`, `parse_vp8x`, `parse_vp8x_chunks`, `parse_animation_frame`, `store_frame`, `webp_anim_decoder_new` | if a demuxer (a decoder) is returned for an animation of the specification, its canvas, flags, background, loop count, frame count and every frame, in order, are the specification's (`DemuxShows`, `DecoderShows`, hence `frames_show`) | `notes/P12.md`, `notes/P16.md` |
| `dec_vp8`: `parse_residuals`, the rest of its output | `non_zero_y`, `non_zero_uv`, `dither` and the returned flag, against the stored coefficients. The flag is not the specification's `eob_mask == 0`: see "Lossy images" | `notes/P8b.md` |
| `dec_vp8`: `vp8_check_signature`, `vp8_get_info` | `parse_frame_header` | `notes/P8b.md` |
| `dec_vp8`: `vp8_parse_quant`, `vp8_parse_proba`, `parse_segment_header`, `parse_filter_header`, `parse_partitions` | `decode_quantizer_header`, `decode_entropy_header`, `decode_segmentation_header`, `decode_loopfilter_header`, `token_partitions` | `notes/P8b.md` |
| `dec_vp8`: `parse_intra_mode`, `vp8_parse_intra_mode_row` | `modemv_process_row` | `notes/P8b.md` |
| `dec_vp8`: `vp8_get_headers` | `decode_headers`: whenever it returns true on a frame the specification accepts, the decoder holds the specification's headers; it returns true if no partition starts with 0xFF and the last is not empty | `notes/P8b.md` |
| `dec_vp8`: `precompute_filter_strengths`, the filter entry in `vp8_decode_mb` | the specification's filter parameters per macroblock, with libwebp's inner-edge test (`spec_vp8/specs/Quirks.antt`); under `LevelInRange` | `notes/P15.md` |
| `dec_vp8`: `reconstruct_row` (with `check_mode`, `do_transform`, `do_uv_transform` and the copies) | `predict_process_row` on a whole row: pixels, saved top samples, the pixels to the right; under `MbOk` | `notes/P15.md` |
| `dec_vp8`: `do_filter`, `filter_row`, `finish_row`, `vp8_process_row` | `loopfilter_process_row` in libwebp mode, with the delayed lines accounted for; without alpha | `notes/P15.md` |
| `dec_vp8`: `vp8_decode` (with `vp8_enter_critical`, `allocate_memory`, `init_io`, `vp8_init_frame`, `parse_frame`, `finish_row`, `vp8_exit_critical`) | `whole_lossy`: from the bytes of the chunk to the rows handed to `put`. See "Lossy images" | `notes/P15.md`, `notes/P20.md` |
| `dec_vp8l`: `vp8l_check_signature`, `read_image_info`, `vp8l_get_info` | `read_header`, `read_header_only` | `notes/P10.md` |
| `dec_vp8l`: `read_symbol`, `get_copy_distance`, `get_copy_length`, `plane_code_to_distance`, `read_huffman_code_lengths`, `read_huffman_code`, `read_huffman_codes_helper`, the packed-table and trivial-literal shortcuts | `read_sym`, `read_code_lengths`, `read_prefix_code`, `read_groups`; a shortcut gives the pixel and position of the separate reads | `notes/P10.md`, `notes/P10b.md` |
| `dec_vp8l`: `get_meta_index`, `get_htree_group_for_pos`, `copy_block_32b`, `copy_block_8b` and their pattern copies | `group_index`, `copy_pixels` | `notes/P10b.md` |
| `dec_vp8l`: `decode_image_data` | `decode_pixels`: where the specification accepts, it succeeds with the specification's pixels and position; its calls of `process_rows` hand on all rows in order, also while the pixel window moves | `notes/P10b.md`, `notes/P18.md` |
| `dec_vp8l`: `read_huffman_codes`, `read_transform` (all four kinds), `expand_color_map`, `decode_image_stream` at both levels | `read_groups` with and without an entropy image, the specification's transforms, `decode_entropy_coded_image`, `decode_image_stream` | `notes/P10b.md`, `notes/P14.md` |
| `dec_vp8l`: `vp8l_decode_header` | on a new decoder, for every payload the specification accepts: returns true with the image's width and height, and the decoder holds the specification's entropy-coded image and transforms | `notes/P14.md` |
| `dec_vp8l`: `vp8l_decode_image` (with `process_rows`, `emit_rows`, `set_crop_window`, `shift_window_32b`) | `whole_rgba_all`: for every lossless image of the specification, of any size, the output buffer is `argb_to_rgba` of its pixels; with a larger stride the rows are, and all other bytes are kept (`whole_rows_all`) | `notes/P14.md`, `notes/P18.md`, `notes/P23.md` |
| `dec_vp8l`: the alpha plane (`alph_init`, `alph_decode`, `vp8_decompress_alpha_rows`, `vp8l_decode_alpha_header`, `decode_alpha_data`, `extract_alpha_rows`, `extract_paletted_alpha_rows`, `shift_window_8b`, ...) | `alpha_handed`: each call gives the next rows of the plane of `Alpha.decode_with`, for both compression methods; reserved bits 0 and preprocessing ≤ 1 (`../FINDINGS.md` 10) | `notes/P18.md` |
| `dsp_lossless`: `vp8l_convert_bgra_to_rgba_c`, `vp8l_convert_from_bgra` (RGBA) | `argb_to_rgba` on a run of pixels | `notes/P18.md` |
| `dsp_lossless`: `vp8l_inverse_transform`, frame clause | it writes nothing below `out - xsize` | `notes/P14.md` |

## Named hypotheses, and the inputs that make them necessary

Each of these is a place where libwebp and the specification give different results; the input
is recorded in the notes file and was replayed.

| Hypothesis | Where | Without it |
|---|---|---|
| `Within br`: the reader's position is at most the partition's length in bits at entry to a read | every boolean-decoder read | `VP8LoadFinalBytes` shifts in one zero byte past the end and then stops shifting; the specification reads zeros for ever. Partition `[219, 255]`, probability 128: the read that starts at position 17 gives 0 in libwebp and 1 in the specification. A caller that tests `eof` after a read needs no such hypothesis: `eof` false implies `Within`. |
| first byte of the partition is not 0xff, for two bytes or more | `vp8_init_bit_reader` | libwebp refuses the partition, the specification decodes it (`../FINDINGS.md`). |
| `1 ≤ bits`, `y_start < y_end`, `1 ≤ w` | `predictor_inverse_transform_c` | With `bits = 0` libwebp takes the mode of block `x - 1` for pixel `x`; with an empty band it still transforms row 0; with width 0 it still writes one pixel per row. None can come from a stream: the format has `bits = 2 + ReadBits(3)`, and the decoder calls it with non-empty bands of non-empty images. |
| `WalshFits`, `ColumnsFit`, `NoOverflow`: the intermediate values of the WHT / the IDCT's column pass / the two constant products fit 32 bits | inverse transforms | libwebp's arithmetic wraps at 32 bits, the specification's is exact: `in[0] = in[12] = 32767` gives 8192 from libwebp's WHT and 0 from `walsh`; `in[0] = in[8] = 32767` gives pixel 255 from libwebp's IDCT and 0 from `idct_add` (both sides by `refl` in `dsp_dec/specs/Witness.antt`). Such coefficients come only from corrupted streams. |
| `SameBorders`, `Borders`: the border pixels are what the specification's `fixup_left` / `fixup_above` leave (127 above, 129 to the left) | DC predictors at frame edges | libwebp special-cases the edges, the specification reads a filled border; on other border contents they differ (witnesses in the same file). The decoder's border is the caller's to establish. |
| `code_lengths_size ≤ 2 ^ 16` (table contents), `< 2 ^ 31` (converse) | `build_huffman_table` | `symbol as u16` and the `as i32` casts truncate beyond these. libwebp's own callers pass at most 2,328 symbols. (Worked out from the code, not executed.) |
| `1 ≤ bits` | `vp8l_color_cache_init` | With `bits = 0` libwebp makes a one-entry cache, the specification's is empty (lemma `init_zero`). libwebp asserts `hash_bits > 0`; the format gives 1..11. |
| `bits ≤ 3` | color indexing | With `bits = 4`, 16 pixels, index byte `0x21`, libwebp writes two pixels and the specification sixteen. The format has only 0..3. |
| `Above`, `Layout` | alpha unfilters | How the rows may lie: no previous row only for row 0; the previous row apart from the written one and already unfiltered; in place, the input not after the output. These are what the decoder's calls satisfy, not restrictions on streams. |
| `33 ≤ off` | `ld4_c`, `vl4_c` | An artefact of how the specification is rendered, not of VP8: at `off = 32` its `p - stride - 1` stops at 0 in ℕ and shifts the row above by one (witness in `dsp_dec/specs/Witness.antt`: 0 against 191 and 64). libwebp's first block is at offset 40. |
| the token reader's `eof` is false after the macroblock | `get_coeffs`, `parse_residuals` | The boolean decoder's `Within`, in the form the decoder has it: `VP8DecodeMB` tests `!token_br->eof` after the call. |
| `Started d`: the specification's range is at most 254 | `vp8_get_signed` | Right after initialisation (range 255) libwebp's `VP8GetSigned` shifts by one where the specification shifts by none. Every other reader establishes `Started` for its result, and the decoder never reads a sign first. |

## Files the specification accepts and libwebp treats differently

These are not corrupted streams. Each was run through libwebp, the port and the Lean decoder; the
files and the outputs are in `findings/container/`.

| File | Specification | libwebp and the port | In the theorems |
|---|---|---|---|
| `vp8x-12-bytes.webp`: a VP8X chunk whose payload is longer than ten bytes (`../FINDINGS.md` 11) | a 16x16 still | libwebp: status 3; the port decodes it, by the user's choice | covered, no condition |
| `alph-without-flag.webp`, `flag-without-hint.webp`, `hint-without-flag.webp`: the VP8X alpha flag disagrees with the ALPH chunk or the VP8L `alpha_is_used` bit (`../FINDINGS.md` 14) | `has_alpha` is the VP8X flag | `has_alpha` from the ALPH chunk or the VP8L bit | a quirk (`alpha_flag`): proved in libwebp mode without a hypothesis, in exact mode under `AlphaMatches` |
| `../fuzz/repro/libwebp-demux-reserved-flags/`: a reserved VP8X flag bit in an animation (17) | decodes | libwebp's demuxer refuses; the port decodes, by the user's choice | covered, no condition |
| `../fuzz/repro/libwebp-demux-unknown-chunk/`: an unknown chunk before the bitstream in an ANMF (18; the file is malformed, the specification tolerates it) | decodes | the demuxer refuses | left out by `AllPacked` |

The `has_alpha` case concerns only what `WebPGetFeatures` reports, not the decoded pixels. The first
row was an exclusion until 2026-12-26 (`Vp8xTen`, which the older `notes/` still name). All differences are listed in
`../FINDINGS.md`.

## Animation: libwebp does not compute the specification's canvas

This is a difference on valid files, and the theorems say so instead of hiding it. With `sa`, `da`
the source and destination alpha (`demux/specs/BlendSpec.antt`, `KeyFrame.antt`, witnesses in
`Witness.antt`; the exhaustive model is `demux/model/`):

| Case | libwebp against the specification | Status |
|---|---|---|
| `sa = 255` | equal | proved |
| `sa = 0`, and `da ≥ 1` or the channel is 0 | equal | proved |
| `sa = 0`, `da = 0`, channel not 0 | libwebp keeps the channel, the specification gives 0 | proved |
| alpha, any input | within 1; equal when `da` is 0 or 255 | proved |
| `1 ≤ sa ≤ 254` over `da = 255` (translucent over opaque) | equal or one less; exactly when is proved | proved |
| `1 ≤ sa ≤ 254` over `da = 0` | equal or one less; exactly when is proved | proved |
| `1 ≤ sa ≤ 254` over `1 ≤ da ≤ 254` | up to 127 apart at low result alpha, at most 2 at result alpha ≥ 192 | measured over all 2^32 inputs, not proved; witnesses proved |
| a frame that covers the canvas, blends, and is marked as having no alpha while a pixel's alpha is below 255 (`../FINDINGS.md` 12) | libwebp does not blend, the specification does | proved on both sides (`is_key_frame` equals the quirks mode's `lib_key_frame`) |

### The quirks option

The user asked for an option in the specification for this. `spec/specs/AnimQuirks.antt` has
`Quirks { blending, alpha_flag : exact | libwebp }`; `alpha_flag` is the reported `has_alpha`, on which no canvas depends. With `no_quirks` (the default) composition is proved equal
to the translated Lean `compose` on every input (`spec/proofs/QuirksFacts.antt`). With
`libwebp_quirks` it is libwebp's integer blend, its key-frame rule, and no blending inside a
rectangle that the previous frame's disposal cleared. It is not from RFC 9649 and not in `webp-lean`.
60 `refl` tests hold both modes to real outputs: libwebp's for one, the Lean decoder's for the other.

**The theorem for lossless animations** (`lossless_file_plays`, `demux/specs/Played.antt`), from the bytes of the
file to the canvases: if the specification accepts and decodes the file, all its frames are
lossless, and `AllPacked` holds (`../FINDINGS.md` 18), then
`webp_anim_decoder_new` gives a decoder; any number of successful calls of `get_next` show the first
canvases of the specification's output in libwebp mode; and a call gives `None` exactly when all
have been shown. Nothing is assumed about a decoder. `demux/specs/FileWitness.antt` is a 132-byte file
that meets all of it.

With lossy frames too: `mixed_animation` (`demux/specs/Mixed.antt`), without hypotheses on calls; see "The main
theorem" for what it leaves open.

`webp_demux` and `webp_anim_decoder_new` do return one (`passes`, `notes/P19.md`) for every animation of
the specification without an unknown chunk
before a frame's bitstream. This also proves the deliberate deviation for an ALPH chunk before VP8L.
After the last frame `get_next` gives `None` and changes nothing; an earlier `None` means that
`webp_decode` refused the frame (`run_ends`), which `mixed_animation` rules out under the conditions of the main theorem. Of
1,348 animations in the corpora that the specification decodes, the port opens 1,325 (2026-12-26); the
other 23 have no reserved flag set, and are refused for an unknown chunk before the bitstream (18).

`demux/specs/RunWitness.antt` gives a concrete two-call run that meets the hypotheses.

Code changed for the proof: five enum comparisons in `anim_decode.rt` became calls of four `match`
helpers, since `==` on an enum is opaque to the prover. Corpus output is unchanged.

## Lossless images: what is and is not a theorem

`whole_rgba_all` (`dec_vp8l/specs/Whole.antt`): for every payload that the specification decodes, of any size,
`vp8l_decode_header` and `vp8l_decode_image` on a new decoder return true, and the RGBA buffer holds
exactly the specification's bytes. No disagreement with the specification was found.

The moving pixel window was also run, not only proved: on the 1,183 files of
`dec_vp8l/tools/gen_window_tests.py` the port equals libwebp wherever `tools/test_lossless.sh` compares them, and on
the 91 intact ones (42 of them over 2,096,912 pixels) libwebp, the port and Lean give the same RGBA
bytes (`runs_tmp/check_tall2.py`).

- There the buffer is RGBA with rows of `4 * width` bytes. `whole_rows_all` is the same for a frame in a
  larger picture: any stride whose rows do not overlap, and every byte outside the rows is kept.
- It speaks of the decoder crate, given the chunk's payload, which is what `decode_into` gives it.
  `webp_decode` has the whole statement for the data of an animation frame (`frame_lossless`) and
  for a still image file (`still_shown`, `dec_webp/specs/StillPixels.antt`, at any stride).

## Lossy images: what is and is not a theorem

**The quirk.** libwebp skips the inner edges of the loop filter on macroblocks where RFC 6386 filters
them (`../FINDINGS.md`, VP8 table, 11). As the user decided, the specification has an option for it:
`spec_vp8/specs/Quirks.antt`, `Quirks { inner_edges : exact | libwebp }`. With `no_quirks` (the default)
it is proved equal to the translated decoder on every input (`decode_quirks_exact`); the libwebp mode
is tested by `refl` against libwebp's output.

**The theorem** (`whole_lossy`, `dec_vp8/specs/Whole.antt`): for a chunk whose headers the specification
accepts, without alpha, `vp8_decode` either

- returns true, has called `setup` once, then `put` with the rows of the frame of
  `decode_quirks libwebp_quirks`, in order, then `teardown`; or
- returns false, because one of its bit readers was at its end where libwebp tests for it
  (`ReaderEnds`; `../FINDINGS.md`, VP8 table, 1 and 2), or because `put` refused (`PutRefused`).

`whole_alpha` is the same with alpha data: each call of `put` also gets the rows of the specification's alpha
plane. Under `StreamLasts` (`Lasts.antt`), a condition on the stream in terms of the specification's own decoder, no reader ends
too early (`no_reader_ends`, `headers_open`), so with a `put` that accepts, the result is true (`lossy_true`,
`alpha_true`). `notes/P22.md`.

Nothing is assumed about the decoder's state. Its hypotheses about the stream exclude the known
differences: `HeadersPass` (3, 4), `LevelInRange` (7), no stale segment quantizer (8), segment data
present (6), and coefficients that fit 16 and 32 bits. `proofs/Witness.antt` applies it to a real 58-byte chunk.

`lossy_joined` (`dec_webp/specs/LossyJoin.antt`) joins this to the output stage, with `put` proved to accept.
Cropping is not covered.

## Limits of the contracts here

The `spec` and `exact` clauses speak of normal returns. That a call does return is `#[total]`'s part: on inputs that meet the
`requires` it ends and does not panic, so a change that turns a result into an overflow stop is refused by the build. (Before the
functions were `#[total]`, only the corpus comparison showed this.) What the contracts do not say is that the port refuses a file
exactly when libwebp does: libwebp's C has no formal model here, so that is tested ("Do libwebp and the port accept the same files?" below).

A dispatcher is only as distinguishing as its callees' clauses: `vp8_pred_chroma8` could call
`dc8uv_no_left_c` where it calls `dc8uv_no_top_c` and still satisfy its `spec` clauses, since under
`SameBorders` both are the specification's DC. Their `exact` clauses tell them apart.

## Lemmas (pure AnTT, no code)

| File | Contents | Lean source |
|---|---|---|
| `lemmas/specs/BitLaws.antt` | little-endian windows, `read_bits_val` as a bit field, the 64-bit window of libwebp's reader | `Proofs/Bits.lean`, extended |
| `lemmas/specs/PrefixLaws.antt` | canonical codes are prefix-free (`matches_unique`) | `Proofs/Prefix.lean` up to `matches_unique` |
| `lemmas/specs/PrefixKeys.antt` | bit reversal; libwebp's `GetNextKey` is the reversed increment; a codeword starts the stream iff `ReadBits` gives its reversal | new |
| `lemmas/specs/PrefixKraft.antt` | libwebp's acceptance test (`num_open`, `num_nodes == 2n - 1`) is the specification's Kraft equality (`complete_iff`) | new |
| `lemmas/specs/PrefixOrder.antt`, `PrefixBuild.antt` | codewords in (length, symbol) order; what a successful `build` gives | new |
| `lemmas/specs/WindowLaws.antt` | the 64-bit window between fills | new |
| `lemmas/specs/HuffmanTable.antt`, `HuffmanSort.antt`, `HuffmanSize.antt`, `HuffmanFill.antt`, `HuffmanAccept.antt` | a model of libwebp's two-level table and its lookup; the counting sort; the table size; that the fill loops produce the model; acceptance | new (takes the place of the `puff` and lookup-table sections of `Proofs/Prefix.lean`, which are about the Lean project's own decoder) |
| `lemmas_vp8/specs/BoolLaws.antt` | table-driven renormalisation is the specification's bit-by-bit `normalize` | `Proofs/VP8Bool.lean` |
| `lemmas_vp8/specs/ReaderLaws.antt`, `CoreLaws.antt`, `IntLaws.antt` | libwebp's `value`/`range - 1`/`bits` representation against the specification's `value`/`range`/`bit_count` (a Python model of both is in `lemmas_vp8/model/`) | new |
| `dsp_lossless/specs/Scan.antt` | what `inverse_color`, `inverse_predictor`, `inverse_color_indexing` leave at each pixel | new |
| `dsp_lossless/specs/AlphaLaws.antt` | the alpha predictor by cases; `value` without fuel; `unfilter` at each pixel | `Proofs/Alpha.lean` (`predictor_congr`, `value_eq`) |
| `dsp_yuv/specs/Order.antt` | `frame_to_rgba` in the order `EmitFancyRGB` calls the upsampler | new |
| `spec/proofs/SpecFacts.antt`, `SpecUnique.antt` | 19 theorems about the specification alone | `Proofs/SpecFacts.lean`, `SpecUnique.lean` |

## Not proved

Everything not listed above. In `demux`: still images in the demuxer, the partial
demuxer.
In `dec_vp8l`: cropping.
In `dec_vp8`: cropping.
In `dec_webp`: output other than RGBA.
For whole files, see the list under "The main theorem".

## Where the port follows the specification and not libwebp

Decided by the user on 2026-12-19, the last three on 2026-12-26. What should go to libwebp is in `UPSTREAM.md`. Everywhere else the port follows libwebp.

- **In the tree: a VP8 partition of one byte** (`../FINDINGS.md`, VP8 table, 12). The byte is ignored,
  zeros are read and the end of the partition is never reported, as in RFC 6386; libwebp reads the
  byte. Proved in `utils_vp8` for any number of reads (`one_byte_run`, `notes/P17.md`). Four files of
  the corpora differ from libwebp for this reason: three now equal the specification, the fourth
  (`af008bf8...`) gives another error than libwebp's, because its token data runs out as well.
- **In the tree: an ALPH chunk before a VP8L chunk** is ignored; libwebp's demuxer refuses the file
  (`../FINDINGS.md` 15). 44 files of the corpora differ from libwebp for this reason; on each the port's
  animation output equals libwebp's on the file without these chunks (`runs_tmp/check_alph.py`). That
  such animations are accepted is proved (`passes`, `notes/P19.md`).
- **In the tree: a 'VP8X' chunk of more than ten bytes** is accepted, and the bytes after the ten are skipped
  (`../FINDINGS.md` 11; RFC 9649 §2.7: "Unknown fields MUST be ignored"); libwebp's decoder refuses the file,
  its demuxer does not. The rest of the header parser counts the chunk's real size where libwebp counts 18
  bytes, so chunks past the end of the RIFF payload are refused as before. Proved: the container theorems
  (`Finds`, `Opens`) and the main theorem hold for any size of the chunk.
- **In the tree: the two reserved bits of an 'ALPH' header** are ignored (`../FINDINGS.md` 10; RFC 9649 §2.7.1.2: "Readers MUST
  ignore this field"), as image-webp does; libwebp refuses the image. The condition `AlphaPlain` no longer speaks of them. A
  preprocessing of 2 or 3 is another matter: the RFC does not define these values and does not say what to do with them. libwebp and
  image-webp refuse the image, and so does the port, by the user's decision; the specification here (and Lean) ignores the field.
- **In the tree: the reserved bits of the 'VP8X' flags** are ignored (`../FINDINGS.md` 17; RFC 9649 §2.7: "Readers MUST ignore this
  field"); libwebp's demuxer, and so its animation decoder, refuses the file, its `WebPDecode` does not. The condition `NoReservedFlags`
  is gone from every theorem (the older `notes/` still name it).

Until 2026-12-26 there were two more: the data of the VP8 and of the VP8L decoder ends where the chunk ends (`../FINDINGS.md` 9).
libwebp does the same since `c3fe5bb6` (2026-11-10), so they are not deviations any more. The proofs did not change (`notes/P19.md`,
`notes/P21.md`).

## Do libwebp and the port accept the same files?

Tested, not proved: libwebp's C has no formal model here. `tools/chosen.patch` makes the five choices above in libwebp's C and
changes nothing else; `tools/build_ref_chosen.sh` builds it. Against that build (libwebp `7dbad401`) the port gave the same output
on every file, byte for byte with the error codes, in the modes `still`, `anim`, `info` and `demux` (`tools/cmp_many.c`,
2026-12-26):

| Files | Number |
|---|---|
| the corpora, and random damage to the container, the animation headers and the image data | 29,394 |
| new random damage, other seeds (`tools/mutate_container.py`, `mutate_anim.py`, byte flips) | 71,033 |
| systematic edge cases of small files: every prefix, chunk sizes 0 to 24, chunks moved, removed, doubled (`tools/edge_files.py`) | 94,162 |
| what a coverage-guided campaign of `../fuzz` on libwebp `7dbad401` kept (28 workers for 75 s, and its findings) | 30,494 |

(1,406 files of over 2^24 pixels were compared in `info` and `demux` only.) The files of the last row may hold duplicates. The
campaign's coverage is that of libwebp and the Lean decoder; the port itself is not instrumented.

Those counts are from before the last three choices. With all five in both programs, 223,677 files (nearly all of the above) and 15,936 made
for it (`tools/vp8x_files.py`: other sizes of the 'VP8X' chunk, with right and wrong RIFF sizes, cut off, doubled) and 15,360 with
every value of the 'ALPH' header byte (`tools/alph_files.py`), and 7,680 with every value of the 'VP8X' flags (`tools/flag_files.py`), gave no difference. (A few
animations with huge canvases, mostly of 0.5 to 2.8 billion pixels, ran out of time in `anim`; run one at a time, they are the same too.)

Against libwebp as it is, 1,400 of 29,080 files (those of the first row of at most 2^24 pixels) differ:

| Choice | Files | Modes |
|---|---|---|
| a 'VP8X' chunk of more than ten bytes is accepted | 433 | `info`, `still`, `anim`; two files without a RIFF header in `demux` |
| ALPH before VP8L is ignored; libwebp refuses the frame | 243 | `demux`, `anim` |
| the reserved bits of the 'VP8X' flags are ignored | 620 more | `demux`, `anim` |
| the reserved bits of an 'ALPH' header are ignored | 69 | `still`, `anim` |
| a partition of one byte reads as zeros | 35 | `still`, `anim` |

## How much of libwebp's decoder is covered

| | Public functions | In the port |
|---|---|---|
| `demux.h` | 20 | 14; the other 6 are clean-up, initialization and the version |
| `decode.h` | 31 | 9: `WebPGetInfo`, `WebPGetFeatures`, `WebPDecode` (RGBA only, no options), `WebPDecodeRGBA`, `WebPFreeDecBuffer`, `WebPINewRGB` (RGBA, memory of its own), `WebPIAppend`, `WebPIUpdate`, `WebPIDecGetRGB` |

Without the incremental decoder, the paths that the port has run 5,841 of the 9,385 lines (62%) of the decoder's portable C (`llvm-cov`, with `tools/ref_decode.c`
and `ref_demux.c`). Not ported: scaling, cropping, the output formats other than RGBA, flipping, dithering, threads, SIMD.

`tools/api_fuzz.c` tests libwebp itself there: the whole public API with every option, buffers of the exact size, failing allocations, under ASan with
UBSan and under MSan, with SIMD and in plain C (`tools/build_api_fuzz.sh`). It runs 94% of those lines. It is a test, not a proof. On `7dbad401`
(2026-12-26), in about 5.8 million runs, it found no access out of bounds, no use after free and no undefined behaviour; three planted bugs were
found. One defect:

* A bug: an incremental decoder that scales to YUV reports `last_y` rows, but U and V can be up to a few rows behind until the picture is done.
  A caller that draws them sees memory that was not written. Not out of bounds, and the finished picture is right. `UPSTREAM.md` 6,
  `tools/uv_rows.c`.

## The incremental decoder

`dec_webp/src/idec_dec.rt` is `idec_dec.c` for RGBA. Its input comes in pieces: `webp_i_append` gives the next one, `webp_i_update` all that there is so far.

Proved: no call panics and each one ends, whatever the bytes are and however they are cut, as long as there are fewer than 2 GiB of them. What a
caller keeps between two calls is `IdecReady` (`dec_webp/specs/Incremental.antt`): `webp_i_new_decoder` gives it, and each call needs it and leaves it.
Behind it, a decoder that has given up its input (`Waiting` in `dec_vp8/specs/SafePart.antt`, `Waits` in `dec_vp8l/specs/SafeWait.antt`) can go
on over any other input of a possible length.

Proved too: a still image that decodes at once gives the same picture in pieces (below). Before that it was tested. `tools/inc_log.c` and `webp_cli inc` log the status, the rows and a hash of
the finished rows after each call, for several ways to cut the file. Against libwebp with `tools/chosen.patch`, no line differs:

| Files | Images of at most | Runs |
|---|---|---|
| the 223,677 of the comparison above | 6,000 pixels | 553,215 |
| 29,080 of them | 40,000 pixels | 179,080 |
| some larger ones | 4,000,000 pixels | 1,395 |

`tools/inc_same.c` compares libwebp in pieces with libwebp at once. The pixels and rows are the same; the status can differ for a file that fails at once.
So the theorem is: if `webp_decode` succeeds, then so does the incremental decoder on any pieces, with the same picture.

That statement was tested with every cut in two pieces (`webp_cli inc` and `tools/inc_log.c` with a size as the last argument), on files of at most
1,500 bytes: 3,866,070 runs, and the port and libwebp log the same in each. Counted by file, from libwebp's log and `WebPDecode`:

| `WebPDecode` at once | In pieces | Files |
|---|---|---|
| succeeds | the same picture for every cut | 2,502 |
| fails | never finishes | 6,146 |
| fails | the same picture for every cut | 1,765 |
| fails | finishes or waits for more, depending on the cut | 6 |

The six are cut-off files, for which `WebPDecode` says `NOT_ENOUGH_DATA`. The theorem says nothing about files that fail at once.

### The proof that pieces give the same picture: done for stills

The theorem is `still_pieces` in `dec_webp/specs/PiecesSame.antt`. Let `F` be a still image file under 2 GiB, lossless or lossy, that the
specification decodes, with the conditions of the theorem for `webp_decode_rgba` (`rgba_shown`; `LossyPasses` for a lossy file). A new
decoder that is given `F` with `webp_i_append`, in any pieces, is `Done` after the last one, and `webp_decode_rgba` returns for `F` the
picture that it holds. `still_updates` is the same for `webp_i_update`. The calls are described by their contracts (`Appended`, `Updated`).

The lossy half is `dec_webp/specs/PiecesLossy.antt` (`lossy_pieces`, `lossy_updates`):

* A part of the data has the bits of the whole for the boolean decoder too, as long as it has not run out. When it does, the macroblock
  is given up, and the decoder goes back to what it saved before it (`dec_vp8/specs/Pieces.antt`: `Dozes` between two calls, `Awake` in one).
* A macroblock has at most 4,080 bytes, so the test against `MAX_MB_SIZE` (4,096) never refuses a frame that the specification decodes.
* All the calls of `vp8_decode_part` together are the one call that `decode_into` makes (`all_done`), so the theorem about its picture
  holds of them. The pixels are not proved a second time.
* The driver does not decode while the last partition has one byte, because the port reads such a partition as zeros, which is a deviation from libwebp.

The lossless half is `dec_webp/specs/PiecesLossless.antt`:

* `pieces_picture`: let `F` be a still image file with a 'VP8L' chunk that the specification decodes (`LessFile`: the grammar `Demux`, a picture of
  the canvas's size, under 2 GiB). A new decoder that is given `F` with `webp_i_append`, in any pieces, is `Done` after the last one, and its output is
  the specification's picture. Pieces can be empty.
* `pieces_same`: it is the picture that `webp_decode_rgba` returns for `F`.
* `updates_picture`: the same for `webp_i_update`, which is given a longer first part of `F` each time.

They are about sequences of calls (`Run`, `RunUp`) of which each is known by its contract, the clauses `pieces` of `webp_i_append` and
`webp_i_update`. These also say what each call returns: `Ok` when the picture is done, and otherwise `Suspended`, which can only be while the file is not
complete. `Fed` and `ShownPart` say what the decoder holds between two calls.

Not covered: bitstreams without a RIFF header, files that fail when they are decoded at once, and the rows that can be
shown before the end (`webp_i_dec_get_rgb`). `Between` has what the last one needs, but no clause says it.

What it is made of:

* `utils_vp8l/specs/Part.antt`: a part of the data has the same bits as the whole (`part_bits`, `part_le`), and a reader in place over a part of at
  least 8 bytes is in place over the whole (`over_loaded`). A reader that went past its buffer stays past it, and the next refill or
  `VP8LReadBits` tells (`Past`, the clauses `past`).
* `dec_vp8l/specs/PartSymbol.antt`: what `ReadSymbol` does depends on the window only (`Looks`), so its contract holds of the reader over the whole
  file too (`symbol_over`). A symbol whose codeword does not end in the window takes more bits than the window has (`looks_over`).

* All the other reads have the same two facts: the packed table (`PartPacked.antt`, `PartFetch.antt`), and `VP8LReadBits` with the prefix codes of
  lengths and distances (`PartReader.antt`, the clauses `tells` and `past` of `get_copy_length` and `get_copy_distance`).
* `RoomTo e br n` (`PartReader.antt`): the window has `n` bits, or the reader is at the end `e` of the data that have come. `PartMode.antt` turns the
  contract of a read into one about the reader over the whole file, whether its buffer is the whole file or a part that it has not
  gone past (`Mode`).
* The pixel loop of `DecodeImageData` (the clause `part`, `ImagePart` in `Main.antt`): started where the specification is, on a part of at
  least 8 bytes or on the whole file, a call that succeeds did what the specification does on the whole file, and so did one that fails without having
  gone past its data (so such a call does not fail). A call that fails with `eos` set is the case where the incremental decoder goes back;
  the clause `stopped` (`Stopped.antt`) says what it leaves: the pixels before its start are as they were, and no row went out. The clause for the whole file, `resumed`, now follows from this one (`advanced_of`).
* What makes the end-of-stream test exact is that the window is full enough when it is made (`Full`, `utils_vp8l/specs/Part.antt`; the clauses `full`).
  `DecodeLiterals` reads one symbol ahead without a test, so its contract is about the case where its last reader is not past the data (`Mode`).
* Going back to the checkpoint (`Pieces.antt`). `Between` says what is true between two calls of `vp8l_decode_image_part`: the rows that are out are
  the specification's for the whole file, and the decoder can go on from where it is. The clause `pieces` of that function: if the specification
  decodes the whole file, a call on a part of it (at least 8 bytes) succeeds and leaves `Between`, whether it went back or not; with all of the data, all
  rows are out. `Between` is kept when more data come (`between_more`, and the clauses of `vp8l_suspend` and `vp8l_resume`).
* For this the function fills the bit window once before its first batch, which the C does not do there. After data that end with a codeword
  the window can be empty, and the reads need a bit in it as soon as more data follow. The C fills it before the next symbol, so no result changes.
* The header (`PartHeader.antt`, `PartStream.antt`, `PartHead.antt`). Every function that reads it, from `ReadHuffmanCodeLengths` to
  `DecodeImageStream`, has a contract of the form `Part`: on the whole file, or on a part of at least 8 bytes where the call succeeds, it did
  what the specification does on the whole file. The clause `part` of `vp8l_decode_header` gives `Headed`, which is what the first call of
  `vp8l_decode_image_part` needs. So a header that was cut off is never taken for a whole one. `try_vp8l_header` (`dec_webp/src/idec_dec.rt`)
  hands both clauses on.
* Parts of fewer than 8 bytes need no proof: there the reader does not notice the end of its data at once, and `try_vp8l_header` does not try
  while more data can come. (The C tries and fails.)
* The container (`PartHeaders.antt`, `PartFile.antt`): on a first part of a lossless still, `webp_parse_headers` says that data are missing, or
  gives the headers of the whole file. On all of the file it does not say that data are missing.
* The states of `idec_dec.rt` (`PiecesLossless.antt`): each step waits, or goes on with what the next one needs.
* The 8-bit loop (alpha) is only proved for the whole of its data.

## The crate `webp`: strict and lenient

The crate `webp` is not a port. Its functions use the port's, and list the ways in which a file breaks the specification (`Warnings`); with
`Strict` they refuse such a file (`NotConforming`). `decode_webp` (`src/lib.rt`) decodes stills, `AnimationDecoder`
(`src/animation.rt`) stills and animations, `demux_webp` (`src/demuxing.rt`) lists frames and metadata, and `check_webp` only checks.

Proved, for every input (every function is `#[total]`):

* An input of 2 GiB or more is refused with `Error::TooLarge` by all four functions, and no other input is (`limit`). It is a check at run time: none of
  them has a precondition. The functions below them do (`requires small`). The only `requires` of a public function of the crate is
  `Live`, of `AnimationDecoder::next_frame`; `new` and `next_frame` give it, and the fields are private. What follows is of the
  smaller inputs.
* `check_webp` is exact about the chunks. None of its six warnings about them is set exactly if the file is one of the container grammar
  (`Demux`, spec/specs/Container.antt), still or animated. (`Contained`, webp/specs/Walk.antt; the grammars are in Frame.antt and Animated.antt.)
* All three entry points: a result without a warning about the chunks is that of a file with that grammar; `Strict` gives no result with a warning;
  only `Strict` refuses a file as `NotConforming`, and only with a warning.
* `decode_webp`: the image is the one that `webp_decode_rgba` decoded. With the conditions of `port_decodes_exact` (demux/specs/Port.antt), if
  the specification decodes the file, the image is the specification's, in both modes: `image_is_right`, `image_is_given` (webp/specs/Shows.antt).

* `AnimationDecoder`, for animations and stills: `animation_is_right` (webp/specs/Frames.antt). With the same conditions, if the specification
  decodes the file, `new` gives a decoder; `info` has the specification's canvas, loop count, background and number of frames; and the calls
  of `next_frame` give its frames in order, each with its pixels and timestamp, and then `None`. The one exception: `Strict` may still refuse the
  file for a warning about the image data. FramesWitness.antt applies it to three whole files, so that the conditions can be met.
* `demux_webp`, for animations: an accepted file is listed (but for the same exception), with the specification's canvas, loop count,
  background and frames, and for each frame its place, size, duration, blending, disposal and the bytes of its data (`ListsAnimation`,
  `ListPasses`, webp/specs/Listing.antt).
* `demux_webp`, for stills that the specification decodes: if there is a result, it is one frame at 0, 0 of the size of the image, with the bytes of
  its data (`ListsStill`). That there is a result is only tested: the ported demuxer has no contract for stills.

Not proved:

* Of `demux_webp`: `has_alpha`, and the places of the ICC, EXIF and XMP data.
* That an image without a warning is one that the specification decodes. The container is proved; of the image data, the code looks at the
  things that libwebp is known to let pass: uncompressed alpha data of the wrong size, the reserved bits of a lossy image, and a
  frame whose image has another size than its 'ANMF' header says. That there is nothing else is only tested.
* That `Strict` accepts every file that the specification accepts. It does not: where libwebp refuses a file that readers may or must accept (a preprocessing of 2 or 3 in
  'ALPH', lossy data that end early, an empty last partition or one that starts with 255) both modes give `Error::Decode`. Nor is it proved that a
  warning about the image data is never wrong.

For a still, `demux_webp` gives the loop count 1 and the background 0xFFFFFFFF, the defaults of libwebp's demuxer; `AnimationDecoder` gives 0 and 0, as the
specification does. The clauses for stills do not speak of these two fields of `demux_webp`.

Unlike libwebp, `demux_webp` and `AnimationDecoder` use the 'ALPH' chunk of a still whose 'VP8X' flag for alpha is not set, as `decode_webp` does.

Tested on 223,677 files (the corpora, damaged files, systematic edge cases, and files of the fuzzer):

* `tools/judge.py`, against the Lean decoder. `decode_webp` gives 48,717 images; Lean judged all but the largest, and accepts every one without a
  warning (23,719) and refuses every one with one. `AnimationDecoder` decodes 59,353 files; Lean accepts every one without a warning (32,379) and
  refuses every one with one. `Strict` never calls a file that Lean accepts `NotConforming`. The frames and times of animations are those of
  `webp_anim_decoder_get_next`.
* `tools/judge_demux.py`, against the Lean demuxer: 48,663 files are listed without a warning, and all have the frames and fields that Lean gives; no file that
  Lean accepts gets a warning about its chunks.

## Moving to a newer libwebp

On 2026-12-26 the port moved from `646eb380` to `7dbad401`. What changed in the port, because libwebp's behaviour did:

- `demux`: the chunks inside an 'ANMF' chunk must fill it, a truncated one is an error and not "more data needed", and after the
  image only unknown chunks may follow (`ac7db8b2`; `store_anmf_image`, `skip_anmf_trailing_chunks`). `store_anmf_image` is a
  function of the port only: the C has it inside `ParseAnimationFrame`.
- `demux`: `webp_demux_next_chunk` and `prev_chunk` give false for an iterator that is at no chunk.
- `dec_webp`: the image data ends at its chunk; internal output memory is always allocated anew, so a configuration used twice is
  covered by the contracts now.
- `dec_vp8l`: the end of the data is noticed while the code lengths are read and at the end of the 8-bit pixel loop, which only
  changes which error is given.

Not taken over, because it changes no output: the bounds annotations, the compact Huffman tables, the new 32-bit pixel loop, the
smaller rectangles of the animation decoder.

## Future work

- **The quirks option in the Lean specification.** The user decided on 2026-12-19 not to add it to
  `webp-lean` now; it exists only in `spec/specs/AnimQuirks.antt` and `DecodeQuirks.antt`. A mirror
  would be counterparts of those definitions beside `Spec/Anim.lean` and `Spec/Decode.lean`, plus
  the theorems that the default equals the existing definitions. `notes/P13.md` lists the names.
