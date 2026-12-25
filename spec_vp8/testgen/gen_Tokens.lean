
def U := "tokens_computes"
def P := specPrims

/-- Which of the ten outcomes of `tokenValue` a value is. -/
def cls (v : Int) : Nat :=
  if v ≤ 4 then v.toNat else if v ≤ 6 then 5 else if v ≤ 10 then 6 else if v ≤ 18 then 7
  else if v ≤ 34 then 8 else if v ≤ 66 then 9 else 10

def main : IO Unit := do
  -- toShort
  let mut n := 0
  for v in [(0 : Int), 1, -1, 32767, 32768, 32769, -32768, -32769, 65535, 65536, -65536, 70000, -70000, 157 * 2 * 2048, -(284 * 155 / 100 * 2114), 1000000007, -1000000007] do
    test s!"to_short_{n}" (app "to_short" [a v]) (a (toShort v)) U
    n := n + 1
  for (name, v) in [("EOB_CONTEXT_NODE", EOB_CONTEXT_NODE), ("ZERO_CONTEXT_NODE", ZERO_CONTEXT_NODE), ("ONE_CONTEXT_NODE", ONE_CONTEXT_NODE),
      ("LOW_VAL_CONTEXT_NODE", LOW_VAL_CONTEXT_NODE), ("TWO_CONTEXT_NODE", TWO_CONTEXT_NODE), ("THREE_CONTEXT_NODE", THREE_CONTEXT_NODE),
      ("HIGH_LOW_CONTEXT_NODE", HIGH_LOW_CONTEXT_NODE), ("CAT_ONE_CONTEXT_NODE", CAT_ONE_CONTEXT_NODE),
      ("CAT_THREEFOUR_CONTEXT_NODE", CAT_THREEFOUR_CONTEXT_NODE), ("CAT_THREE_CONTEXT_NODE", CAT_THREE_CONTEXT_NODE),
      ("CAT_FIVE_CONTEXT_NODE", CAT_FIVE_CONTEXT_NODE), ("ENTROPY_NODES", ENTROPY_NODES),
      ("DCT_VAL_CATEGORY1", DCT_VAL_CATEGORY1), ("DCT_VAL_CATEGORY6", DCT_VAL_CATEGORY6)] do
    test s!"{name}_is" name (a v)
  test "blocks_with_y2_is" "blocks_with_y2" (a blocksWithY2) U
  test "blocks_no_y2_is" "blocks_no_y2" (a blocksNoY2) U
  -- extraBits: every category, and the entries of `extrabits` that have no extra bits
  -- (length -1, which `toNat` makes 0: one bit is still read)
  let b1 := rnd 21 16
  defBuf "rnd_21" b1
  let d1 := initBoolDecoder b1 0 16
  let b2 := bytes [0xff, 0xff, 0xff, 0xff, 0xff, 0xff]
  defBuf "ones" b2
  let d2 := initBoolDecoder b2 0 6
  for t in [0, 1, 4, 5, 6, 7, 8, 9, 10, 11, 12] do
    test s!"extra_bits_{t}" (app "extra_bits" ["spec_prims", a t, aDec "rnd_21" d1]) (aRes "rnd_21" (runB (extraBits P t) d1)) U
    test s!"extra_bits_ones_{t}" (app "extra_bits" ["spec_prims", a t, aDec "ones" d2]) (aRes "ones" (runB (extraBits P t) d2)) U
  -- tokenValue: the first seed that gives each of the ten outcomes (1, 2, 3, 4, categories 1 to 6)
  let probs : Array Nat := #[7, 9, 128, 120, 135, 128, 140, 128, 110, 128, 150, 99, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128]
  defConst "tv_probs" "List ℕ" (a probs)
  let mut seen : List Nat := []
  for seed in [0:4000] do
    let b := rnd (100 + seed) 12
    let d := initBoolDecoder b 0 12
    let off := seed % 2 * 12
    let r := runB (tokenValue P probs off) d
    let c := cls r.1.1
    if !seen.contains c then
      seen := c :: seen
      let B := s!"tv_{c}"
      defBuf B b
      test s!"token_value_{c}" (app "token_value" ["spec_prims", "tv_probs", a off, aDec B d]) (aRes B r) U
  if seen.length ≠ 10 then throw (IO.userError s!"token_value outcomes: {seen}")
  -- blockTokens: each block type, both entry points, from the default probabilities; real and
  -- very large dequantization factors (the product is cut to a `short`); the fuel running out
  let probsD := Tables.kDefaultCoeffProbs
  let tokens0 : Array Int := Array.replicate 48 0
  n := 0
  for seed in [200, 201, 202, 203, 204, 205, 206, 207, 208, 209, 210, 211] do
    let b := rnd seed 40
    let B := s!"bt_{seed}"
    defBuf B b
    let d := initBoolDecoder b 0 40
    let type := seed % 4
    let t := seed / 4 % 3
    let typeProbs := type * (8 * 3 * ENTROPY_NODES)
    let c0 := if type = 0 then 1 else 0
    let prob := typeProbs + t * ENTROPY_NODES + Tables.bandsX.getD c0 0
    let dqf : Int × Int := if seed % 3 == 0 then (30000, 2500) else if seed % 3 == 1 then (157, 440) else (8, 8)
    let at0 := seed % 5 == 0
    for fuel in (if seed == 200 then [17, 3, 1, 0] else [17]) do
      test s!"block_tokens_{seed}_{fuel}" (app "block_tokens" ["spec_prims", "k_default_coeff_probs", a typeProbs, a dqf, "16", a fuel, a c0, a prob, a at0, a tokens0, aDec B d])
        (aRes B (runB (blockTokens P probsD typeProbs dqf 16 fuel c0 prob at0 tokens0) d)) U
  -- probabilities that make long blocks: every token is non-zero, to `c = 15`
  let probsL : Array Nat := Array.replicate 1056 1
  let bl := bytes [0xff, 0xa7, 0x3c, 0xff, 0x91, 0xff, 0xff, 0x5e, 0xff, 0xff, 0x13, 0xff, 0xff, 0xc8, 0xff, 0x77, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff, 0xff]
  defBuf "bt_long" bl
  defConst "probs_ones" "List ℕ" "replicate 1056 1"
  let dl := initBoolDecoder bl 0 32
  for c0 in [0, 1] do
    test s!"block_tokens_long_{c0}" (app "block_tokens" ["spec_prims", "probs_ones", "264", a ((3, -5) : Int × Int), "16", "17", a c0, "264", "false", a tokens0, aDec "bt_long" dl])
      (aRes "bt_long" (runB (blockTokens P probsL 264 (3, -5) 16 17 c0 264 false tokens0) dl)) U
  -- decodeMbTokens: with and without a Y2 block, contexts set and clear
  let factor : Array Int := #[20, 21, 22, 23, 40, 32]
  let left : TokenCtx := #[1, 0, 1, 0, 0, 1, 0, 0, 1]
  let above : TokenCtx := #[0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 1, 0, 0, 1, 0]
  for seed in [300, 301, 302, 303] do
    let b := rnd seed 60
    let B := s!"mb_{seed}"
    defBuf B b
    let d := initBoolDecoder b 0 60
    let mode := if seed % 2 == 0 then 0 else 4
    test s!"decode_mb_tokens_{seed}" (app "decode_mb_tokens" ["spec_prims", a left, a above, "9", a mode, "k_default_coeff_probs", a factor, aDec B d])
      (aRes B (runB (decodeMbTokens P left above 9 mode probsD factor) d)) U
  -- resetMbContext
  let ones9 : TokenCtx := Array.replicate 9 1
  let ones27 : TokenCtx := Array.replicate 27 1
  for mode in [0, 1, 4] do
    test s!"reset_mb_context_{mode}" (app "reset_mb_context" [a ones9, a ones27, "9", a mode]) (a (resetMbContext ones9 ones27 9 mode)) U
  -- tokensProcessRow on arbitrary bytes: skipped macroblocks (with and without Y2), segments
  let dqfs : Array DequantFactors := #[⟨3, #[20, 21, 22, 23, 40, 32]⟩, ⟨7, #[4, 4, 4, 4, 8, 8]⟩]
  let mbi : Array MbInfo := #[{ MbInfo.zero with skipCoeff := true }, { MbInfo.zero with yMode := 1, segmentId := 1 },
    { MbInfo.zero with yMode := 4, skipCoeff := true, eobMask := 5 }, { MbInfo.zero with yMode := 4, segmentId := 2 }]
  let br := rnd 400 80
  defBuf "row_400" br
  let dr := initBoolDecoder br 0 80
  let above36 : TokenCtx := (Array.range 36).map (fun i => (i / 3) % 2)
  test "tokens_process_row_400" (app "tokens_process_row" ["spec_prims", "k_default_coeff_probs", a dqfs, a mbi, a above36, aDec "row_400" dr])
    (aRes "row_400" (runB (tokensProcessRow P probsD dqfs mbi above36) dr)) U
  -- tokensProcessRow on the first macroblock row of real frames (whole files)
  for (name, f) in [("small_1x1", "corpus-src/libwebp-test-data/small_1x1.webp"),
                    ("small_31x13", "corpus-src/libwebp-test-data/small_31x13.webp"),
                    ("very_short", "corpus-src/libwebp-test-data/very_short.webp")] do
    let b ← readFrame f
    let .ok H := decodeHeaders P b | throw (IO.userError "headers")
    let B := s!"frame_{name}"
    defBuf B b
    defConst s!"probs_{name}" "List ℕ" (a H.ent.coeffProbs)
    let mbCols := (H.hdr.w + 15) / 16
    let mbi := (runB (modemvProcessRow P H.seg H.ent (Array.replicate mbCols MbInfo.zero) mbCols) H.bool).1
    let dqf := dequantInit H.seg H.quant
    let (o, s) := H.parts.getD 0 (0, 0)
    let d := initBoolDecoder b o s
    let above0 : TokenCtx := Array.replicate (9 * mbCols) 0
    test s!"tokens_process_row_{name}" (app "tokens_process_row" ["spec_prims", s!"probs_{name}", a dqf, a mbi, a above0, aDec B d])
      (aRes B (runB (tokensProcessRow P H.ent.coeffProbs dqf mbi above0) d)) U
