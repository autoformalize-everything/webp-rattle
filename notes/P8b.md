# P8b: the rest of VP8 bitstream parsing in `wip/dec_vp8`

Working copy: `wip/dec_vp8/` (P8's proofs are in it). Build: `WHO=P8b tools/b.sh build //wip/dec_vp8`.
Scratch and scripts: `runs_tmp/P8b/` (`bld.sh`, `dev.sh PREFIX`, `plant.sh FILE OLD NEW`, `plants.log`).

## 1. `parse_residuals`, completed (`non_zero_y`, `non_zero_uv`, `dither`, the returned flag)

### Contracts (exact text)

`src/vp8_dec.rt`:

    fn nz_code_bits(nz_coeffs: u32, nz: usize, dc_nz: bool) -> u32
        ensures { result ≡ specs.code_bits nz_coeffs nz dc_nz }

    fn parse_residuals(dec: &mut VP8Decoder<'_>, mb: usize, token_br: usize) -> bool
        ensures {
            specs.ParsesResiduals dec.old.parts dec.old.proba.bands dec.old.proba.bands_ptr dec.old.mb_data
                dec.old.mb_x dec.old.dqm dec.old.mb_info mb token_br dec.new.parts dec.new.mb_data dec.new.mb_info
                result
        }

`ParsesResiduals` (specs/Residuals.antt) is P8's clause with one more argument (`result`) and four
more conjuncts; nothing of P8's was removed:

    × ReadsMb (br, bands, bands_ptr, q, blk.is_i4x4, lm, am) br' blk'.coeffs lm' am'
        (Summary blk'.coeffs blk'.non_zero_y blk'.non_zero_uv)
    × (result ≡ eqb (bit_or blk'.non_zero_y blk'.non_zero_uv) 0)
    × (bit_and blk'.non_zero_uv 43690 ≢ 0 → blk'.dither ≡ 0)
    × (bit_and blk'.non_zero_uv 43690 ≡ 0 → blk'.dither ≡ modulo q.dither 256)

The last three hold on every input (no hypothesis). `ReadsMb e new C lm' am' Q` is P8's `ReadsMb`
with a predicate `Q` on the specification's `eob_mask`: `MbPost` has the new last conjunct
`Q r.0.1`, under P8's hypotheses (`Hyps`, and the token reader's `eof` false afterwards).

### Predicates (specs/Codes.antt)

    code3 nz dc_nz = cond (ltb 3 nz) 3 (cond (ltb 1 nz) 2 (cond dc_nz 1 0))
    code_bits nz_coeffs nz dc_nz = bit_or (nz_coeffs * 2 ^ 2 % 2 ^ 32) (code3 nz dc_nz)
    pk K a zero = 0;  pk K a (suc n) = 4 * pk K a n + K (a + n)      -- codes a .. a+n-1, the first highest
    Shape C j k = (k ≤ 3)
        × (k ≤ 2 → (q : ℕ) → q < 16 → q ≢ 0 → q ≢ 1 → q ≢ 4 → get_or C (16 * j + q) (pos 0) ≡ pos 0)
        × (k ≤ 1 → (q : ℕ) → q < 16 → q ≢ 0 → get_or C (16 * j + q) (pos 0) ≡ pos 0)
        × (k ≡ 0 → get_or C (16 * j) (pos 0) ≡ pos 0)
    Summary C nzy nzuv M = (K : ℕ → ℕ)
        × (nzy ≡ pk K 0 16) × (nzuv ≡ pk K 16 4 + 256 * pk K 20 4)
        × ((j : ℕ) → j < 24 → Shape C j (K j))
        × ((j : ℕ) → j < 24 → K j ≢ 0 → M ≢ 0)

Reading: there are codes `K j` of the 24 blocks (16 Y in raster order, then 4 U, 4 V).
`non_zero_y` is the sixteen luma codes, two bits each, block 0 in bits 30..31 — what
`do_transform` in frame_dec.rt consumes with `bits >> 30` and `bits <<= 2`. `non_zero_uv` has the U
codes in bits 0..7 (block 16 in bits 6..7) and the V codes in bits 8..15 — what `do_uv_transform`
consumes with `bits & 0xff`, `bits & 0xaa`, and `>> 8`. A block with code 0 has no non-zero
coefficient (no transform), with code 1 none but the first (DC-only transform), with code 2 none
but the coefficients 0, 1, 4 (AC3), with code 3 anything (full transform). This is in terms of the
port's stored coefficients `C`, which P8's clause relates to the specification's tokens.

Corollary `skip_reads` (pure, Codes.antt), from `Summary` and the exact clause for `result`:

    (result ≡ false → M ≢ 0)
    × (result ≡ true → (p : ℕ) → p < 384 → get_or C p (pos 0) ≡ pos 0)
    × (Loud C M → result ≡ eqb M 0)
    Loud C M = M ≢ 0 → (p : ℕ) × (p < 384) × (get_or C p (pos 0) ≢ pos 0)

### Disagreement found (worked out from the code and the specification; see "Finding A" below)

libwebp's flag is not the specification's `eob_mask == 0`. `VP8DecodeMB` uses it as
`finfo->f_inner |= !skip`, the specification's loop filter uses `eob_mask != 0 || B_PRED`
(`filter_subblocks`). The specification sets bit 31 of `eob_mask` whenever a block read at least
one token, libwebp looks at the stored coefficients. They differ exactly where tokens were read
and every stored coefficient is zero. `Loud` is the named hypothesis that excludes this.

### How it is proved

P8's `P` (the relation of the specification's contexts to the port's variables) got a fifth
argument, the specification's current `eob_mask` (`st.1`); `mid_block` hands its `step` two more
facts: `M' ≡ blk_eob i type (min result 15) M` and `Wrote first (min result 15) out_old out_new`;
`mid_i4` hands `M ≡ 0`; `mid_y2` hands `M ≡ blk_eob 24 1 (min result 15) 0` and `Wrote` of the Y2
block. Each loop invariant carries `Trk e.4 C i M R`: codes `K` of the `i` blocks read, related to
the port's variables by `R` (`RLy`, `RLx`, `RCh`, `RCx`), with `Tr`: the blocks read are as their
codes say; a non-zero code has `M` non-zero; the coefficients not read yet are zero except the DCs
that the Y2 block gave, and those too while `M` is 0.

Lemmas:
- specs/Wrote.antt (specification only, the induction of P8's DcOnly.antt with a general
  statement): `bt_wrote` — a run of `block_tokens` from position `c` that ends at `e` leaves every
  place that is not `base + zigzag k` for `c ≤ k < e` (or any `k ≥ c` if `e = 15`); `wrote_of` —
  the five consequences used (`Wrote`): nothing from 16 on; only 0, 1, 4 if `e ≤ 3`; only 0 if
  `e ≤ 1`; nothing if `e = 0`; not place 0 if the block starts at 1.
- specs/Codes.antt: `code3_is`, `pk_keep`, `pk_next`, `pk_four`, `pk_zero`, `pk_some`, `pk_push`
  (`NzCodeBits` appends a code), `pk_row` (`(non_zero_y << 8) | nz_coeffs`), `uv_push`
  (`non_zero_uv |= nz_coeffs << (4 * ch)`), `eob_mono`, `eob_big`, `eob_flag`, `eob_none`,
  `tr_block` (one `GetCoeffs` call and its code), `tr_zero`, `trk_cast`, `summary_of`,
  `summary_sound`, `summary_skip`, `skip_reads`.
- specs/Residuals.antt: `put_dcs_other`, `y2_silent`, `y2_start`, `shift_times`; `Qly`, `Qlx`,
  `Qch`, `Qcy`, `Qcx` (P8's `Ply` .. `Pcx` with `Trk`); the twelve goal lemmas take the new
  variables.

### Planted bugs (each refused, `runs_tmp/P8b/plants.log`)

`nz_coeffs <<= 2` → `<<= 3`; code `3` → `1`; code `2` → `1`; `non_zero_y << 8` → `<< 4`;
`nz_coeffs << (4 * ch)` → `(2 * ch)`; `0xaaaa` → `0x5555`; `block.coeffs[dst] != 0` →
`block.coeffs[dst + 1] != 0` (luma); `nz` → `nz + 1` in the chroma `nz_code_bits` call;
`(non_zero_y | non_zero_uv) == 0` → `&`; `block.non_zero_y = non_zero_uv`; dither `{ 0 }` → `{ 1 }`.

## 2. `vp8_check_signature`, `vp8_get_info` (the 10-byte frame header)

### Contracts (exact text)

    pub fn vp8_check_signature(data: &[u8]) -> bool
        ensures { specs.IsSignature data.now result }

    pub fn vp8_get_info(data: &[u8], chunk_size: usize) -> Option<(usize, usize)>
        ensures exact { specs.GetsInfoExact data.now chunk_size result }
        ensures spec { specs.GetsInfo data.now chunk_size result }

specs/Info.antt (`dat` is the port's `data`; `data` is a reserved word in AnTT):

    tag_of b = bit_or (bit_or (b 0) (b 1 * 2 ^ 8 % 2 ^ 32)) (b 2 * 2 ^ 16 % 2 ^ 32)
    width_of b = bit_and (bit_or (b 7 * 2 ^ 8 % 2 ^ 32) (b 6)) 16383
    height_of b = bit_and (bit_or (b 9 * 2 ^ 8 % 2 ^ 32) (b 8)) 16383
    InfoOk b chunk_size =
        (b 3 ≡ 157) × (b 4 ≡ 1) × (b 5 ≡ 42)
        × (bit_and (tag_of b) 1 ≡ 0) × (bit_and (tag_of b / 2 ^ 1) 7 ≤ 3) × (bit_and (tag_of b / 2 ^ 4) 1 ≢ 0)
        × (tag_of b / 2 ^ 5 < chunk_size) × (width_of b ≢ 0) × (height_of b ≢ 0)
    IsSignature dat result =
        (result ≡ true → (3 ≤ length dat) × (byte_at dat 0 ≡ 157) × (byte_at dat 1 ≡ 1) × (byte_at dat 2 ≡ 42))
        × (result ≡ false → 3 ≤ length dat → byte_at dat 0 ≡ 157 → byte_at dat 1 ≡ 1 → byte_at dat 2 ≢ 42)
    GetsInfoExact dat chunk_size result =
        ((w h : ℕ) → result ≡ Some (w, h)
          → (10 ≤ length dat) × InfoOk (byte_at dat) chunk_size × (w ≡ width_of (byte_at dat))
            × (h ≡ height_of (byte_at dat)))
        × (result ≡ None → 10 ≤ length dat → InfoOk (byte_at dat) chunk_size → ⊥)
    GetsInfo dat chunk_size result =
        (buf : List ℕ) (hdr : FrameHdr) → 10 ≤ length dat → ((i : ℕ) → i < 10 → byte_at buf i ≡ byte_at dat i)
        → parse_frame_header buf chunk_size ≡ Some hdr
        → hdr.is_keyframe ≡ true → hdr.is_experimental ≡ false → hdr.is_shown ≡ true
        → result ≡ Some (hdr.w, hdr.h)

`exact` has no hypothesis: `VP8GetInfo` accepts just the headers that `InfoOk` describes and
returns their 14-bit width and height. `spec`: `buf` is the specification's frame, `chunk_size`
its size (the specification's `sz`); the port's `data` need only share its first ten bytes (the
caller in dec_webp passes the file from the payload on).

### Hypotheses, and why

- `10 ≤ length dat`: with fewer bytes available libwebp returns 0 ("not enough data") whatever the
  chunk size says; the specification looks only at `sz`.
- `hdr.is_keyframe ≡ true`, `hdr.is_experimental ≡ false`, `hdr.is_shown ≡ true`: the
  specification's `parse_frame_header` accepts inter frames, experimental frames (tag bit 3) and
  invisible frames; libwebp's `VP8GetInfo` refuses them at once. The specification's
  `decode_headers` refuses the same three right after `parse_frame_header` (Dixie.antt), so for a
  frame that the specification decodes these hold. (Not a difference in what decodes.)
- No hypothesis is needed for the partition size: the specification wants `sz > part0_sz + 10`,
  libwebp only `part0_sz < chunk_size`. A frame with `chunk_size - 10 ≤ part0_sz < chunk_size` is
  accepted by `VP8GetInfo` and refused by the specification (and later by libwebp's
  `VP8GetHeaders`, "bad partition length"); the theorem is one-directional there.

### Lemmas (specs/Info.antt)

`byte_is`; `frame_facts` (what `parse_frame_header buf sz ≡ Some hdr` says of a key frame:
`SpecHdr`), by `if_none`, `if_pick`, `some_inj`; `le2`, `le3`, `le4`, `tag_sum`, `pair_sum`
(bytes joined by `|` and shifts are sums); `spec_ok`; `gets_info : Bytes dat → GetsInfoExact dat cs
result → GetsInfo dat cs result` (pure).

proofs/Info.antt: the default tactic proves the `exact` clause at five of the eight returns; the
three others (`vp8_check_signature`'s, width or height zero, accepted) are by hand; the `spec`
clause at each return is `gets_info` of the `exact` answer at the same return (the five automatic
ones are named there as `grind (auto)`).

### Planted bugs (each refused)

`0x9d` → `0x9c`; `0x2a` → `0x2b`; `data[1] << 8` → `<< 9`; `& 0x3fff` → `& 0x1fff` (w);
`data[8]` → `data[7]` (h); `data[9]`/`data[8]` swapped (h); `(bits >> 1) & 7` → `(bits >> 2) & 7`;
`(bits >> 4) & 1` → `(bits >> 3) & 1`; `bits >> 5` → `bits >> 6`; `&data[3..]` → `&data[4..]`;
`Some((w, h))` → `Some((h, w))`; `bits & 1` → `bits & 2`.

## 3. `clip`, `vp8_parse_quant` (quant_dec.rt)

### Contracts (exact text)

    fn clip(v: i32, m: i32) -> usize
        ensures { specs.ClipIs v m result }

    pub fn vp8_parse_quant(dec: &mut VP8Decoder<'_>)
        ensures { specs.ParsesQuant dec.old.br dec.old.segment_hdr dec.new.br dec.new.dqm }
        ensures kept { dec.new.segment_hdr ≡ dec.old.segment_hdr }

specs/Quant.antt:

    ClipIs v m result =
        pos 0 ≤ℤ m
        → (v <ℤ pos 0 → result ≡ 0) × (m <ℤ v → pos result ≡ m) × (pos 0 ≤ℤ v → v ≤ℤ m → pos result ≡ v)

    ParsesQuant br0 hdr br' dqm' =
        (br'.buf.now ≡ br0.buf.now) × (br0.eof ≡ true → br'.eof ≡ true)
        × ((d : BoolDecoder) → Rel br0 d → br'.eof ≡ false
            → Rel br' (decode_quantizer_header spec_prims d).1
              × ((seg : SegmentHdr) → Dequants seg (decode_quantizer_header spec_prims d).0 hdr dqm'))

    Dequants seg quant hdr dqm =
        SameSegQ seg hdr → (i : ℕ) (m : VP8QuantMatrix) → i < 4 → get_elem? dqm i ≡ Some m
        → NotStale seg quant (seg_index seg.enabled i)
        → (f : DequantFactors) × (get_elem? (dequant_init seg quant) (seg_index seg.enabled i) ≡ Some f)
          × SameFactors f.factor m × (m.uv_quant ≡ f.quant_idx +ℤ quant.uv_ac_delta_q)

    seg_index enabled i = if enabled then i else 0
    SameSegQ seg hdr =
        (seg.enabled ≡ hdr.use_segment) × (seg.enabled ≡ true → seg.abs ≡ hdr.absolute_delta)
        × ((i : ℕ) → i < 4 → get_or seg.quant_idx i (pos 0) ≡ get_or hdr.quantizer i (pos 0))
    spec_q seg quant i =     -- `q` of `dequant_init`
        let q : ℤ = pos quant.q_index in
        if seg.enabled then
          (if not seg.abs then q +ℤ get_or seg.quant_idx i (pos 0) else get_or seg.quant_idx i (pos 0))
        else q
    NotStale seg quant i = spec_q seg quant i ≡ negsuc 0 → quant.delta_update ≡ true

In words: the reader's `eof` is never cleared and its buffer is the same; where the reader is not
at `eof` after `VP8ParseQuant` (so that every bool was read inside the partition, or at most the
bit that libwebp tolerates), the reader is related to the specification's decoder after
`decode_quantizer_header`, and for every specification segment header `seg` that the port's
`segment_hdr` renders (`SameSegQ`: step 5 establishes it), matrix `i` of `dec.dqm` holds the six
factors of `dequant_init seg quant` for the specification's segment `i` (`SameFactors`, P8's
predicate: `y1_mat`, `uv_mat`, `y2_mat` are `factor[0..1]`, `[2..3]`, `[4..5]`), and `uv_quant` (the
dither part: libwebp's own field, "for dithering strength evaluation") is that segment's
quantizer index plus the `uv_ac` delta, not clipped. Without segmentation libwebp copies matrix 0
to 1..3 where the specification leaves zeros in 1..3 and never reads them (every macroblock is in
segment 0): the claim for `i` is then about the specification's segment 0 (`seg_index`).

What is covered: the clipping of the six indices (`clip(_, 127)` is `clamp_q`), `y2dc * 2`,
`y2ac * 155 / 100` (libwebp's `(x * 101581) >> 16`, equal on the 128 table entries: `ac_155`, by
computation) with minimum 8, the chroma DC limit (libwebp clips the index to 117, the
specification the factor to 132: equal on the 128 entries, `dc_117`), `kDcTable`/`kAcTable`
against `dc_q_lookup`/`ac_q_lookup` (`dc_is`, `ac_is`: the lists are the same), the absolute and
delta modes, the copy without segments.

### Hypotheses

- `br'.eof ≡ false` (utils_vp8's `Safe`, FINDINGS 2): the first partition was not exhausted.
- `NotStale` (FINDINGS 8, "Segment quantizer index −1 without update: RFC's dequant cache zeroes
  all factors", crafted): the reference decoder's cache starts at index −1 with zero factors, so
  a segment whose index is −1 keeps zeros unless `delta_update` (a delta is non-zero or
  `q_index ≠ 0`); libwebp computes the factors of the clamped index 0. Only reachable with
  segmentation in absolute mode with `quantizer[i] = -1` and `q_index = 0`, or delta mode with
  `q_index + quantizer[i] = -1`, which needs `q_index = 0` too (`delta_update` otherwise).
- `SameSegQ`: the caller's. Step 5 gives it (`same_seg_q`) from `FreshSegment` and `HasData`. Its second
  part was `seg.abs ≡ hdr.absolute_delta` without a condition; that is false with segmentation off
  (libwebp `true`, the specification `false`), so it now asks for it only where `seg.enabled`. The
  hypothesis is weaker, so `ParsesQuant` says more than before.

### Loop

`'seg` (label added). Invariant `QInv hdr base d1 d2 d3 d4 d5 dqm i`: every matrix `j < i` is
`IsMat (port_q hdr base j) d1 .. d5`, with

    port_q hdr base k = cond hdr.use_segment
        (cond hdr.absolute_delta (get_or hdr.quantizer k (pos 0)) (get_or hdr.quantizer k (pos 0) +ℤ base)) base
    IsMat q d1 d2 d3 d4 d5 m = SameFactors (factors q d1 d2 d3 d4 d5) m × (m.uv_quant ≡ q +ℤ d5)

and `factors` the six factors as `dequant_init` writes them.

### Lemmas (specs/Quant.antt)

Tables: `below`, `below_at` (a test below `n` by computation), `dc_is`, `ac_is`, `dc_117`, `ac_155`.
One matrix: `clamp_big`, `clip_clamp`, `clamp_small`, `clip_117`, `pos_132`, `dc_of`, `ac_of`,
`uvdc_of`, `y2ac_of`, `pair_set`, `tri_set`, `y2_set`, `mat_is`. Loop: `inv_set`, `inv_copy`,
`q_seg`, `q_base`. Reading: `still_open`, `Reads m old new v` (a read against a specification
action `m`), `reads_value` (`GetsValue`), `reads_maybe` (`VP8Get(br) ? VP8GetSignedValue(br, n) : 0`
is `maybe_get_int n`), `ReadsQuant`, `reads_quant`. Against `dequant_init`: `choose`, `spec_new`,
`spec_one`, `dequant_at` (the four turns of the loop, by computation), `spec_factors`, `q_core`,
`q_agree`, `is_cast`, `quant_done`.

`Reads`, `reads_value`, `reads_maybe`, `still_open` are `pub`, for the other header readers.

### Planted bugs (each refused)

index `dqy1_dc` → `dqy2_dc`; `* 2` → `* 3`; `101581` → `101580`; `>> 16` → `>> 15`; minimum `8` → `9`
(value); `< 8` → `< 9`; `117` → `116`; `uv_mat[1]` from `K_DC_TABLE`; `uv_quant = q + dquv_dc`;
`vp8_get_value(br, 6)`; `else { 1 }`; `vp8_get_signed_value(br, 5)`; `dqm[i] = dqm[1]`;
`q -= base_q0`; `clip(q + 1, 127)`; `clip`'s `0` → `1`; an entry of `K_DC_TABLE` (tables.rt).

## 4. `vp8_parse_proba` (tree_dec.rt)

### Contract (exact text)

    pub fn vp8_parse_proba(dec: &mut VP8Decoder<'_>)
        ensures {
            specs.ParsesProba dec.old.br dec.new.br dec.new.proba.bands dec.new.proba.bands_ptr dec.new.use_skip_proba
                dec.new.skip_p
        }

specs/Proba.antt:

    ParsesProba br0 br' bands bands_ptr use_skip skip_p =
        (br'.buf.now ≡ br0.buf.now) × (br0.eof ≡ true → br'.eof ≡ true)
        × ((d : BoolDecoder) → Rel br0 d → br'.eof ≡ false
            → Rel br' (decode_entropy_header spec_prims d).1
              × AllProbs (decode_entropy_header spec_prims d).0.coeff_probs bands bands_ptr
              × (use_skip ≡ (decode_entropy_header spec_prims d).0.coeff_skip_enabled)
              × (use_skip ≡ true → skip_p ≡ (decode_entropy_header spec_prims d).0.coeff_skip_prob))

`AllProbs` is P8's (the hypothesis of `parse_residuals`'s clause): for each of the four types,
`bands[t]` with `bands_ptr[t]` is the specification's flat table from `t * 264` (`SameProbs`:
each `probas[ctx]` is the row of eleven at `tp + 33 * b + 11 * ctx`, and `bands_ptr[n]` is the band
of `bands_x[n]`). The `bands_ptr` setup is covered (`kBands` against `bands_x`, sixteen entries by
computation; the seventeenth, the sentinel, is not in `SameProbs`).

Skip probability: `use_skip_proba` is `coeff_skip_enabled`; `skip_p` is `coeff_skip_prob` where
the flag is set. Where it is not set libwebp keeps the old `skip_p` (the specification has 0):
not read then (`parse_intra_mode` reads it under `use_skip_proba`), so not claimed.

Hypothesis: `br'.eof ≡ false` only (FINDINGS 2).

The specification starts from `k_default_coeff_probs` and overwrites an entry where the update
bool is set; libwebp writes every entry, the read value or `CoeffsProba0[t][b][c][p]`. Equal
because the specification's loop at turn `n` has not touched the entries from `n` on
(`probs_rest`).

### Loops

Labels `'t`, `'b`, `'c`, `'p`, `'ptr` (added). One invariant for the five,

    PInv br0 cur bands bands_ptr n t b =
        (cur.buf.now ≡ br0.buf.now) × (br0.eof ≡ true → cur.eof ≡ true) × PtrInv bands_ptr t b
        × ((d : BoolDecoder) → Rel br0 d → cur.eof ≡ false
            → Rel cur (probs_at n d).1 × Filled (probs_at n d).0 bands n)

with `probs_at n` the specification's loop after `n` turns (`for_count_m n 0 k_default_coeff_probs
prob_step`), `flat t b c p = ((t * 8 + b) * 3 + c) * 11 + p`, `Filled probs bands n` (every
`bands[t][b].probas[c][p]` with `flat t b c p < n` is `probs[flat t b c p]`), `PtrInv bands_ptr t b`
(`bands_ptr[t'][n] = kBands[n]` for `t' < t`, and for `t' = t`, `n < b`); `TInv`, `BInv`, `CInv`,
`PpInv`, `RInv` add the loop's own bound and give `n` (`flat t 0 0 0`, `flat t b 0 0`,
`flat t b c 0`, `flat t b c p`, `flat (t + 1) 0 0 0`). The default tactic proves six of the eleven
loop goals (the re-indexings); by hand: `t-init`, `p-preserved`, `ptr-preserved`, `t-preserved`,
`returns`.

### Lemmas (specs/Proba.antt)

Nested tables: `cat`, `lens`, `cat_at`, `table_at` (an entry of a `[4][8][3][11]` table in its
flattening); `bands_tab`; `row_is`. The specification's loop: `count_snoc`, `probs_next`,
`probs_set`, `probs_keep`, `default_len`, `probs_zero`, `probs_len`, `probs_rest`, `probs_low`.
One probability: `PRead`, `p_read`, `filled_set`, `p_step`. `bands_ptr`: `ptr_step`, `t_next`.
`p_start`. The whole: `Regular` (the shape of `bands`, from the port's ranges), `all_probs`,
`skip_tail`, `entropy_is` (`decode_entropy_header` is its loop, then the flag: by computation),
`Post`, `core`, `done_skip`, `done_plain`.

proofs/Proba.antt: `CoeffsUpdateProba` and `CoeffsProba0` are nested arrays, which `types` does
not give to specs; a proof names them (`tables-COEFFS_PROBA0-value {𝓁}` from
`Rattle.dec_vp8.crate.contracts`), so the eight facts "flattened it is the specification's
table, and it is regular" (`upd_flat`, `upd_l8`, `upd_l3`, `upd_l11`, `def_*`) are there, by `refl`.

### Planted bugs (each refused)

`vp8_get_value(br, 7)` in the loop; default from `COEFFS_UPDATE_PROBA`; store `v ^ 1`;
`K_BANDS[16 - b]`; `skip_p` from 7 bits; update probability at `[10 - p]`; `'ptr` to `16 + 0`;
store at `probas[2 - c]`; an entry of `COEFFS_PROBA0`, of `COEFFS_UPDATE_PROBA`, of `K_BANDS`.

## 5. `parse_segment_header`, `parse_filter_header` (vp8_dec.rt)

### Contracts (exact text)

    ensures { specs.ParsesSegment br.old hdr.old proba.old.segments br.new hdr.new proba.new.segments result }

    ensures { specs.ParsesFilter dec.old.br dec.old.filter_hdr dec.new.br dec.new.filter_hdr dec.new.filter_type result }
    ensures kept {
        dec.new ≡ record dec.old { br = dec.new.br; filter_hdr = dec.new.filter_hdr; filter_type = dec.new.filter_type }
    }

Both: the buffer stays, `eof` is monotone, `result ≡ not br'.eof`, and where the reader is not at `eof`
after the call it is the specification's decoder after `decode_segmentation_header` /
`decode_loopfilter_header`, with the values `SegVals` / `FilterVals` (specs/Segment.antt, specs/Filter.antt).

- `SegVals` is exact: an array that the header does not update keeps its old value in libwebp and is
  zero in the specification. It needs no hypothesis on the entry values.
- `FilterVals`: simple, level, sharpness, `use_lf_delta`, both delta arrays, and
  `filter_type ≡ cond (eqb lf.level 0) 0 (cond lf.use_simple 1 2)`.

### Hypotheses

- `br'.eof ≡ false` (FINDINGS 2).
- `FreshDeltas hdr0` (filter only): both delta arrays are zero at entry, as `VP8New` leaves them;
  `VP8GetHeaders` runs once per decoder.
- Only for deriving `SameSegQ`: `FreshSegment hdr0` (`ResetSegmentHeader` has just run) and `HasData seg`
  (FINDINGS 6: a header that enables segmentation brings the segments' data).

Labels `'q`, `'f`, `'m` and `'r`, `'m`. specs/Reading.antt holds the calculus used from here on: `Reads m a b v`
("from `a`, `m` gives `v` and leaves `b`") with `reads_bind`, `reads_map`, `reads_bit`, `reads_turn`, ...

### Planted bugs (each refused)

Segment: quantizer from 6 bits; default 1 for 0; `quantizer[3 - s]`; strength from 7 bits; default
probability 254; probability from 7 bits; `absolute_delta` negated; `update_map` true without segments.
Filter: level from 5 bits; sharpness + 1; `simple` negated; ref delta from 7 bits; `ref_lf_delta[3 - i]`;
mode delta negated; filter types 1 and 2 exchanged; mode delta stored in the ref array.

## 6. `parse_partitions` (vp8_dec.rt)

### Contract (exact text)

    ensures {
        specs.ParsesPartitions dec.old.br buf.now dec.new.br dec.new.num_parts_minus_one dec.new.parts result
    }
    ensures kept {
        dec.new ≡ record dec.old {
          br = dec.new.br; num_parts_minus_one = dec.new.num_parts_minus_one; parts = dec.new.parts
        }
    }

`ParsesPartitions` (specs/Partitions.antt): for every position `off` of `buf` in a file `whole`, where the
specification's `token_partitions` finds the partitions `ps`: `length ps` is the port's count; libwebp
returns `Ok` under `NoFirstFF` and `LastNotEmpty`; and whenever it returns `Ok`, its readers are the
specification's decoders (`SameParts`).

### Hypotheses

- `br'.eof ≡ false` (FINDINGS 2).
- `NoFirstFF whole ps` (FINDINGS 3): no non-empty partition starts with 0xff. Only for `result ≡ Ok`.
- `LastNotEmpty ps` (FINDINGS 4). Only for `result ≡ Ok`.
- Inside `SameParts`: `2 ≤ n` for `Rel`. The specification reads a partition of one byte as zeros, libwebp
  reads the byte (`Inits` in utils_vp8). `eof ≡ false ↔ 1 ≤ n` needs nothing.

Where a size in the table runs past the end, libwebp cuts the partition and goes on, and the
specification rejects the frame: the contract claims nothing there.

Label `'part`, invariant `PartLoop`. Lemmas: `size_port`, `sizes_loop`, `pairs_loop`, `layout` (what
`token_partitions` accepts and returns), `part_next`, `open_same`, `shut_ff`, `out_*` (one for each return).

### Planted bugs (each refused)

`2 << n`; second size byte shifted by 9; third byte read from `sz + 1`; `sz += 2`; `part_start` + 1;
`size_left -= 2 * last_part`; a cut partition emptied; last reader stored at 0; `part_start` one too far;
`Ok` for an empty last partition; `NotEnoughData` for a good one.

## 7. `parse_intra_mode`, `vp8_parse_intra_mode_row` (tree_dec.rt)

### Contracts (exact text)

    ensures {
        specs.ParsesMode dec.old.br dec.old.intra_t dec.old.intra_l dec.old.mb_data mb_x dec.old.segment_hdr.update_map
          dec.old.proba.segments dec.old.use_skip_proba dec.old.skip_p dec.new.br dec.new.intra_t dec.new.intra_l
          dec.new.mb_data
    }

    ensures {
        specs.ParsesModeRow dec.old.br dec.old.intra_t dec.old.intra_l dec.old.mb_data dec.old.mb_w
          dec.old.segment_hdr.update_map dec.old.proba.segments dec.old.use_skip_proba dec.old.skip_p dec.new.br
          dec.new.intra_t dec.new.mb_data result
    }

and for both

    ensures kept {
        dec.new ≡ record dec.old {
          br = dec.new.br; intra_t = dec.new.intra_t; intra_l = dec.new.intra_l; mb_data = dec.new.mb_data
        }
    }

specs/Modes.antt. The row clause is about the specification's `modemv_process_row` itself: the reader
after the row, `SameMode` for every macroblock, and the context left for the next row (`TopsRel`), which is
the hypothesis of the next call.

Mode numbers: `sub_mode` (4x4: libwebp 4, 5, 6 are the specification's 5, 6, 4) and `big_mode` (16x16 and
chroma: libwebp DC, TM, V, H = 0, 1, 2, 3 are 0, 3, 1, 2).

`SameMode use_skip b mb`: segment, `cond use_skip b.skip false ≡ mb.skip_coeff` (without
`use_skip_proba` libwebp leaves `skip` alone and does not read it), `is_i4x4`, the 16x16 mode or the sixteen
4x4 modes, the chroma mode.

### Hypotheses

- `br'.eof ≡ false` (FINDINGS 2).
- `SameModeHdr`: the header values are the specification's (steps 4 and 5 give it).
- `TopRel` / `TopsRel`, `LeftRel`: the context at entry. For a row: the one the row above left, and zeros
  on the left (`VP8InitScanline`).

Labels `'big`, `'row`, `'col`, `'tree`, `'copy`, `'mb`. The trees: `K_Y_MODES_INTRA4` against `b_mode_tree` entry by entry
(`trees`, 18 entries by computation), the hardcoded 16x16 and chroma trees against `read_tree`
(`y_tree_is`, `uv_tree_is`), `kBModesProba` against `kf_b_mode_probs` through `sub_mode` (`b_rows`, 900 entries
by computation, in proofs/Modes.antt).

### Planted bugs (each refused)

Segment 2 + bit as 1 + bit; second segment probability taken from index 2; `skip` negated; `is_i4x4`
at probability 146; TM and H exchanged; V and DC exchanged; `intra_t` set to 0 after a 16x16 mode;
`intra_l` likewise; the two context indices exchanged; the tree bit inverted; mode always 0;
`imodes` copied from the first column only; `intra_l[y]` set to 0; last chroma bit inverted; the
row always at macroblock 0; the row's result negated.

## 8. `vp8_get_headers` (vp8_dec.rt), the composition against `decode_headers`

### Contract (exact text)

    pub fn vp8_get_headers<'a>(dec: &mut VP8Decoder<'a>, io: &mut VP8Io, data: &'a [u8]) -> bool
        ensures { specs.GetsHeaders dec.old data.now dec.new result }

specs/Headers.antt:

    GetsHeaders dec0 dat dec result =
        (H : Headers) → decode_headers spec_prims dat ≡ Some H → FreshDeltas dec0.filter_hdr → 2 ≤ H.hdr.part0_sz
        → dec.br.eof ≡ false
        → (spec_byte dat 10 ≢ 255 → NoFirstFF dat H.parts → LastNotEmpty H.parts → result ≡ true)
          × (result ≡ true → SameHeaders dat H dec)

    SameHeaders dat H dec: width, height, mb_w, mb_h; Rel dec.br H.bool; SegVals; FilterVals;
      length H.parts ≡ num_parts_minus_one + 1; SameParts dat H.parts dec.parts; Dequants; AllProbs;
      use_skip_proba, skip_p; ready

`headers_modes` and `headers_seg_q` give step 7's `SameModeHdr` and (under `HasData`) step 3's `SameSegQ` from
`SameHeaders`.

### Hypotheses

- The specification accepts the frame. Nothing is claimed of a frame that it rejects (FINDINGS 5 is such a one).
- `FreshDeltas dec0.filter_hdr`: a new decoder (section 5).
- `2 ≤ part0_sz`: the specification reads a one-byte first partition as zeros, libwebp reads the byte (as in
  section 6). Probably implied by `br.eof ≡ false` (the header takes at least thirty bits at probability
  128, a single byte has eight), but that is an argument, not a proof.
- `dec.br.eof ≡ false` (FINDINGS 2).
- Only for `result ≡ true`: the first partition does not start with 0xff, `NoFirstFF` (3), `LastNotEmpty` (4).

### Contracts added to helpers

    set_ok:               dec.new ≡ record dec.old { status; error_msg }
    vp8_set_error:        result ≡ false;  kept: dec.new ≡ record dec.old { status; error_msg; ready }
    reset_segment_header: hdr.new ≡ specs.reset_segment
    vp8_reset_proba:      proba.new ≡ record proba.old { segments = specs.reset_segments }
    vp8_parse_quant:      rest: dec.new ≡ record dec.old { br; dqm }   (its two earlier clauses are unchanged)
    vp8_parse_proba:      kept: dec.new ≡ record dec.old { br; use_skip_proba; skip_p; proba.bands; proba.bands_ptr }

(Fields without a value stand for `field = dec.new.field`.)

### Lemmas

specs/Headers.antt: `accepted` (takes `decode_headers` apart), `part0_is`, `head_facts` (the ten bytes), `first_part`,
`rest_part` (the two buffers), `opens`, `signed`, `to_filter`, `to_parts`, `to_end` (the chain of readers),
`refused` (an early return with false contradicts a hypothesis). proofs/Headers.antt: 12 goals, one for each
return and the two resets; the returns after `parse_segment_header` and `parse_filter_header` go to the default
tactic.

### Planted bugs (20, each refused)

On a value in a proof: third tag byte shifted by 15; `show` negated; `partition_length = bits >> 6`; `&buf[2..]`;
width masked with 0x1fff; height bytes exchanged; `mb_h` from + 16; token partitions read from `&buf[0..]`; `true`
returned as `false`; `ready = false`; `status_is_ok` true for everything; `absolute_delta = false` and probabilities
254 in the resets. Rejecting too much (`len < 40`, `profile > 2`, `partition_length + 20 > len`): the goal's name has
the literal in it, so these were built again with the proof renamed to match (`runs_tmp/P8b/plants8b.py`);
`omega` then gives a counterexample.
Refused only because the proof names the result of the call that was taken out: no `reset_segment_header`, no
`vp8_reset_proba`, `clamp_type` not read, `update_proba` not read.

## Finding A: libwebp's `skip` is not the specification's `eob_mask == 0`

Worked out from the code and the specification, NOT executed on a concrete stream. The two differ where
tokens were read and every stored coefficient is zero:

1. a 16x16 macroblock whose Y2 block is sixteen DCT_0 tokens without an EOB first, and all other blocks empty;
2. a coefficient whose dequantized value is a multiple of 65536 (stored in 16 bits), alone in its macroblock.

There the specification filters the inner edges (`eob_mask != 0`) and libwebp does not (`f_inner |= !skip`).
Not stated as an equality anywhere: `skip_reads` has the named hypothesis `Loud`.

## Reshapings of the code

One: `status != VP8StatusCode::Ok` in `vp8_get_headers` is now `!status_is_ok(status)`, a `match` with an
`ensures`, because the derived `PartialEq` has no contract (as `status_is_ok` in dec_webp). Everything else that
differs from `dec_vp8/src` is contracts and loop labels.

## Existing lines changed (against the merged `dec_vp8`)

Compared declaration by declaration (`runs_tmp/P8b/cmpdecl8.py`): no declaration is gone. Tokens, TokenLaws, MbLaws,
DcOnly, Coeffs and Large are unchanged. specs/Residuals.antt: 31 of 140 changed, 12 new. The `P` predicates
take the specification's `eob_mask`, the loop invariants carry the codes, `ReadsMb` takes `Q` and has one more
conjunct, `ParsesResiduals` takes `result` and has more conjuncts under the same six premises; `Hyps` and `With`
are unchanged. proofs/Residuals.antt (10) and `vp8_dec-parse_residuals` in proofs/Invariants.antt pass the new
arguments. Nothing proved before got weaker, nothing was restored.

## OPEN

- Frames that the specification rejects: `vp8_get_headers` has no clause for them.
- `vp8_get_headers`: what it writes to `io`, and which fields of `dec` it keeps, are not stated.
- `2 ≤ part0_sz` is a hypothesis; see section 8.
- Partitions of one byte are left out of `SameParts`.
- Finding A has not been run on a stream.
- The hypotheses above are not discharged by a caller: composing the frame's rows is outside this brief.

## Files (lines)

New against `dec_vp8`: specs/Codes.antt 587, specs/Filter.antt 245, specs/Headers.antt 333, specs/Info.antt 224, specs/Modes.antt 1313, specs/Partitions.antt 597, specs/Proba.antt 589, specs/Quant.antt 592, specs/Reading.antt 173, specs/Segment.antt 324, specs/Wrote.antt 214, proofs/Filter.antt 141, proofs/Headers.antt 425, proofs/Info.antt 187, proofs/Modes.antt 482, proofs/Partitions.antt 193, proofs/Proba.antt 145, proofs/Quant.antt 153, proofs/Segment.antt 171.
Changed: src/quant_dec.rt 78, src/tree_dec.rt 184, src/vp8_dec.rt 887, specs/Lib.antt 33, specs/Residuals.antt 1910, proofs/Invariants.antt 136, proofs/Lib.antt 17, proofs/Residuals.antt 320.
