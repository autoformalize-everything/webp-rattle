
def U := "modemv_computes"
def P := specPrims

def mb (yMode : Nat) (modes : List Nat) : MbInfo :=
  { MbInfo.zero with yMode, modes := modes.toArray }

def main : IO Unit := do
  test "mb_info_zero_is" "mb_info_zero" (a MbInfo.zero) U
  let consts : List (String × Nat) := [("DC_PRED", DC_PRED), ("V_PRED", V_PRED), ("H_PRED", H_PRED), ("TM_PRED", TM_PRED),
    ("B_PRED", B_PRED), ("B_DC_PRED", B_DC_PRED), ("B_TM_PRED", B_TM_PRED), ("B_VE_PRED", B_VE_PRED),
    ("B_HE_PRED", B_HE_PRED), ("B_LD_PRED", B_LD_PRED), ("B_RD_PRED", B_RD_PRED), ("B_VR_PRED", B_VR_PRED),
    ("B_VL_PRED", B_VL_PRED), ("B_HD_PRED", B_HD_PRED), ("B_HU_PRED", B_HU_PRED)]
  for (name, v) in consts do
    test s!"{name}_is" name (a v)
  -- aboveBlockMode, leftBlockMode: each mode of the neighbour (and one that is none), blocks on
  -- the edge and inside
  let this := (List.range 16).map (· % 10)
  let nb := (List.range 16).map (fun i => (i * 7 + 3) % 10)
  for ym in [0, 1, 2, 3, 4, 5] do
    for b in [0, 3, 4, 7, 8, 12, 15] do
      test s!"above_block_mode_{ym}_{b}" (app "above_block_mode" [a this, a (mb ym nb), a b]) (a (aboveBlockMode this.toArray (mb ym nb) b)) U
      test s!"left_block_mode_{ym}_{b}" (app "left_block_mode" [a this, a (mb ym nb), a b]) (a (leftBlockMode this.toArray (mb ym nb) b)) U
  -- readSegmentId, decodeKfMbMode on arbitrary bytes
  let seg : SegmentHdr := { enabled := true, updateData := false, updateMap := true, abs := false, treeProbs := #[134, 200, 10], lfLevel := #[0, 0, 0, 0], quantIdx := #[0, 0, 0, 0] }
  for seed in [11, 12, 13, 14, 15, 16, 17, 18] do
    let b := rnd seed 20
    let B := s!"rnd_{seed}"
    defBuf B b
    let d0 := initBoolDecoder b 0 20
    test s!"read_segment_id_{seed}" (app "read_segment_id" ["spec_prims", a seg, aDec B d0]) (aRes B (runB (readSegmentId P seg) d0)) U
    let prev := if seed % 2 == 0 then MbInfo.zero else { mb 0 nb with segmentId := 3, skipCoeff := true }
    let left := mb (seed % 5) nb
    let above := mb ((seed / 2) % 5) this
    test s!"decode_kf_mb_mode_{seed}" (app "decode_kf_mb_mode" ["spec_prims", a prev, a left, a above, aDec B d0])
      (aRes B (runB (decodeKfMbMode P prev left above) d0)) U
  -- modemvProcessRow: the first two macroblock rows of real frames, from the decoder state that
  -- the headers leave. (Of the entropy header only the skip flag and probability are read.)
  for (name, f) in [("small_1x1", "corpus-src/libwebp-test-data/small_1x1.webp"),
                    ("small_31x13", "corpus-src/libwebp-test-data/small_31x13.webp"),
                    ("very_short", "corpus-src/libwebp-test-data/very_short.webp"),
                    ("enc_e114", "build/dixie/examples/lf_level_clamp_order/enc_e114_partitions0_syn_text_64x64__hdr_b15_bit5.vp8"),
                    ("lf_clamp_1", "build/dixie/examples/lf_level_clamp_order/lf_clamp_1.vp8")] do
    let (_, part, H) ← headersOf f
    let B := s!"buf_{name}"
    defBuf B part
    let ent := { H.ent with coeffProbs := #[] }
    let mbCols := (H.hdr.w + 15) / 16
    let above0 : Array MbInfo := Array.replicate mbCols MbInfo.zero
    let r1 := runB (modemvProcessRow P H.seg ent above0 mbCols) H.bool
    test s!"modemv_row0_{name}" (app "modemv_process_row" ["spec_prims", a H.seg, a ent, a above0, a mbCols, aDec B H.bool]) (aRes B r1) U
    if H.hdr.h > 16 then
      let r2 := runB (modemvProcessRow P H.seg ent r1.1 mbCols) r1.2
      test s!"modemv_row1_{name}" (app "modemv_process_row" ["spec_prims", a H.seg, a ent, a r1.1, a mbCols, aDec B r1.2]) (aRes B r2) U
