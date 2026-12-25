
def U := "predict_computes"

def main : IO Unit := do
  test "BORDER_PIXELS_is" "BORDER_PIXELS" (a BORDER_PIXELS)
  for n in [0, 1, 5] do
    test s!"zeros_{n}" (app "zeros" [a n]) (a (zeros n)) U
  for c in [0, 1, 2, 5] do
    test s!"geom_of_mbs_{c}" (app "geom_of_mbs" [a c]) (a (Geom.ofMbs c)) U
  for (c, r) in [(1, 1), (2, 1), (1, 3)] do
    let i := Img.alloc c r
    if !(allZero i.y && allZero i.u && allZero i.v) then throw (IO.userError "alloc")
    test s!"img_alloc_{c}_{r}" (app "img_alloc" [a c, a r])
      s!"record \{ y = replicate {i.y.size} 0; u = replicate {i.u.size} 0; v = replicate {i.v.size} 0 }" U
  -- the n×n predictors on a plane of (n + 4) × (n + 4) arbitrary bytes, the block at (2, 2);
  -- n = 3 takes the last branch of the DC predictor (no shift)
  for n in [3, 4, 8, 16] do
    let s := n + 4
    let pl := rnd (600 + n) (s * s)
    let PL := s!"plane_{n}"
    defBuf PL pl
    let p := 2 * s + 2
    test s!"predict_h_{n}" (app "predict_h_nxn" [PL, a p, a s, a n]) (a (predictHNxn pl p s n)) U
    test s!"predict_v_{n}" (app "predict_v_nxn" [PL, a p, a s, a n]) (a (predictVNxn pl p s n)) U
    test s!"predict_tm_{n}" (app "predict_tm_nxn" [PL, a p, a s, a n]) (a (predictTmNxn pl p s n)) U
    test s!"predict_dc_{n}" (app "predict_dc_nxn" [PL, a p, a s, a n]) (a (predictDcNxn pl p s n)) U
  -- at the top-left corner of the plane, where the neighbours are out of it (read as 0, or at
  -- index 0 by the subtraction that stops at 0)
  let pl8 := rnd 604 64
  for p in [0, 1, 9] do
    test s!"predict_h_corner_{p}" (app "predict_h_nxn" ["plane_4", a p, "8", "4"]) (a (predictHNxn pl8 p 8 4)) U
    test s!"predict_v_corner_{p}" (app "predict_v_nxn" ["plane_4", a p, "8", "4"]) (a (predictVNxn pl8 p 8 4)) U
    test s!"predict_tm_corner_{p}" (app "predict_tm_nxn" ["plane_4", a p, "8", "4"]) (a (predictTmNxn pl8 p 8 4)) U
    test s!"predict_dc_corner_{p}" (app "predict_dc_nxn" ["plane_4", a p, "8", "4"]) (a (predictDcNxn pl8 p 8 4)) U
  -- the 4×4 sub-block predictors: the edges, the values of each mode (0, 1 and 10 fall to the
  -- last case, as in Lean), the block written
  let pl := rnd 620 (16 * 8)
  defBuf "plane_sub" pl
  let p := 2 * 16 + 3
  let e := edges4x4 pl p 16
  test "edges4x4_sub" (app "edges4x4" ["plane_sub", a p, "16"]) (a e) U
  test "edges4x4_corner" (app "edges4x4" ["plane_sub", "0", "16"]) (a (edges4x4 pl 0 16)) U
  let vals : Array Int := (Array.range 16).map fun (i : Nat) => ((i * 17 : Nat) : Int)
  test "put4x4_sub" (app "put4x4" ["plane_sub", a p, "16", a vals]) (a (put4x4 pl p 16 vals)) U
  test "put4x4_short" (app "put4x4" ["plane_sub", a p, "16", a (vals.extract 0 7)]) (a (put4x4 pl p 16 (vals.extract 0 7))) U
  let e2 : Array Int := #[255, 0, 255, 1, 254, 3, 0, 0, 255, 255, 255, 0, 1]
  for mode in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10] do
    test s!"predict4x4_vals_{mode}" (app "predict4x4_vals" [a e, a mode]) (a (predict4x4Vals e mode)) U
    test s!"predict4x4_vals_b_{mode}" (app "predict4x4_vals" [a e2, a mode]) (a (predict4x4Vals e2 mode)) U
    test s!"predict4x4_{mode}" (app "predict4x4" ["plane_sub", a p, "16", a mode]) (a (predict4x4 pl p 16 mode)) U
  -- a macroblock in a plane of 24 × 20, at (2, 2): copy_down, b_pred with every sub-block mode,
  -- fixup_dc_coeffs, predict_intra_luma with each mode (5 is none: only the residue is added)
  let plm := rnd 630 (24 * 20)
  defBuf "plane_mb" plm
  let pm := 2 * 24 + 2
  test "copy_down_mb" (app "copy_down" ["plane_mb", a pm, "24"]) (a (copyDown plm pm 24)) U
  let coeffs := shorts 631 400 96
  defConst "coeffs_mb" "List ℤ" (a coeffs)
  let coeffsBig := shorts 632 400 1
  defConst "coeffs_big" "List ℤ" (a coeffsBig)
  let modes : Array Nat := #[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 2, 0, 1, 9, 4, 6]
  test "b_pred_mb" (app "b_pred" ["plane_mb", a pm, "24", a modes, "coeffs_mb"]) (a (bPred plm pm 24 modes coeffs)) U
  test "fixup_dc_coeffs_mb" (app "fixup_dc_coeffs" ["coeffs_mb"]) (a (fixupDcCoeffs coeffs)) U
  test "fixup_dc_coeffs_big" (app "fixup_dc_coeffs" ["coeffs_big"]) (a (fixupDcCoeffs coeffsBig)) U
  for ym in [0, 1, 2, 3, 4, 5] do
    let m : MbInfo := { MbInfo.zero with yMode := ym, modes }
    test s!"predict_intra_luma_{ym}" (app "predict_intra_luma" ["plane_mb", a pm, "24", a m, "coeffs_mb"]) (a (predictIntraLuma plm pm 24 m coeffs)) U
  test "predict_intra_luma_big" (app "predict_intra_luma" ["plane_mb", a pm, "24", a { MbInfo.zero with yMode := 3 }, "coeffs_big"])
    (a (predictIntraLuma plm pm 24 { MbInfo.zero with yMode := 3 } coeffsBig)) U
  -- a chroma block in the plane of 12 × 12
  let plc := rnd 608 144
  for uvm in [0, 1, 2, 3, 4] do
    for first in [16, 20] do
      test s!"predict_intra_chroma_{uvm}_{first}" (app "predict_intra_chroma_plane" ["plane_8", "26", "12", a uvm, "coeffs_mb", a first])
        (a (predictIntraChromaPlane plc 26 12 uvm coeffs first)) U
  -- fixup_left, fixup_above: both branches, at the first row or column and after it
  for (row, mode) in [(0, 0), (1, 0), (0, 1), (1, 1), (2, 4)] do
    test s!"fixup_left_{row}_{mode}" (app "fixup_left" ["plane_8", "26", "8", "12", a row, a mode]) (a (fixupLeft plc 26 8 12 row mode)) U
    test s!"fixup_above_{row}_{mode}" (app "fixup_above" ["plane_8", "26", "4", "12", a row, a mode]) (a (fixupAbove plc 26 4 12 row mode)) U
  -- predict_process_row: a frame of 1 × 2 macroblocks, both rows, from arbitrary modes and
  -- coefficients; the second row starts from the planes that the first left
  let g := Geom.ofMbs 1
  let i0 := Img.alloc 1 2
  let mbis : List (Array MbInfo) := [#[{ MbInfo.zero with yMode := 4, uvMode := 3, modes }], #[{ MbInfo.zero with yMode := 0, uvMode := 0 }]]
  let cs : List (Array (Array Int)) := [#[coeffs], #[shorts 633 400 200]]
  defConst "coeffs_row1" "List ℤ" (a (shorts 633 400 200))
  let r0 := predictProcessRow g i0.y i0.u i0.v 0 mbis[0]! cs[0]!
  defConst "row0" "Img" (a r0)
  test "predict_process_row_0" (app "predict_process_row" [a g, s!"replicate {i0.y.size} 0", s!"replicate {i0.u.size} 0", s!"replicate {i0.v.size} 0", "0", a mbis[0]!, "[ coeffs_mb ]"])
    "row0" U
  let r1 := predictProcessRow g r0.y r0.u r0.v 1 mbis[1]! cs[1]!
  test "predict_process_row_1" (app "predict_process_row" [a g, "row0.y", "row0.u", "row0.v", "1", a mbis[1]!, "[ coeffs_row1 ]"]) (a r1) U
  -- two macroblocks side by side (the second is not in the first column), modes V and TM
  let g2 := Geom.ofMbs 2
  let j0 := Img.alloc 2 1
  let mbi2 : Array MbInfo := #[{ MbInfo.zero with yMode := 1, uvMode := 2 }, { MbInfo.zero with yMode := 0, uvMode := 0 }]
  let r2 := predictProcessRow g2 j0.y j0.u j0.v 0 mbi2 #[shorts 633 400 200, coeffs]
  test "predict_process_row_wide" (app "predict_process_row" [a g2, s!"replicate {j0.y.size} 0", s!"replicate {j0.u.size} 0", s!"replicate {j0.v.size} 0", "0", a mbi2, "[ coeffs_row1, coeffs_mb ]"])
    (a r2) U
