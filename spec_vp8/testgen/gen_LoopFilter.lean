
def U := "loop_filter_computes"

def seg0 : SegmentHdr := { enabled := false, updateData := false, updateMap := false, abs := false, treeProbs := #[0, 0, 0], lfLevel := #[0, 0, 0, 0], quantIdx := #[0, 0, 0, 0] }
def lf0 : LoopFilterHdr := { useSimple := false, level := 0, sharpness := 0, deltaEnabled := false, refDelta := #[0, 0, 0, 0], modeDelta := #[0, 0, 0, 0] }

def main : IO Unit := do
  for (name, v) in [("m300", (-300 : Int)), ("m129", -129), ("m128", -128), ("m1", -1), ("0", 0), ("127", 127), ("128", 128), ("255", 255), ("256", 256), ("300", 300)] do
    test s!"iabs_{name}" (app "iabs" [a v]) (a (iabs v)) U
    test s!"saturate_int8_{name}" (app "saturate_int8" [a v]) (a (saturateInt8 v)) U
    test s!"saturate_uint8_{name}" (app "saturate_uint8" [a v]) (a (saturateUint8 v)) U
  -- a plane of 16 × 16 with block edges; the edge at column 8 (step 1) and at row 8 (step 16)
  let pl := smooth 700 16 16
  defBuf "plane" pl
  for (s, step) in [(72, 1), (130, 16), (2, 1), (20, 16)] do
    test s!"p3_{s}_{step}" (app "p3" ["plane", a s, a step]) (a (p3 pl s step))
    test s!"p2_{s}_{step}" (app "p2" ["plane", a s, a step]) (a (p2 pl s step))
    test s!"p1_{s}_{step}" (app "p1" ["plane", a s, a step]) (a (p1 pl s step))
    test s!"p0_{s}_{step}" (app "p0" ["plane", a s, a step]) (a (p0 pl s step))
    test s!"q0_{s}_{step}" (app "q0" ["plane", a s, a step]) (a (q0 pl s step))
    test s!"q1_{s}_{step}" (app "q1" ["plane", a s, a step]) (a (q1 pl s step))
    test s!"q2_{s}_{step}" (app "q2" ["plane", a s, a step]) (a (q2 pl s step))
    test s!"q3_{s}_{step}" (app "q3" ["plane", a s, a step]) (a (q3 pl s step))
  -- the thresholds at each limit around the pixels' differences, both answers
  let mut cnt : Nat := 0
  let mut yes : Nat := 0
  for (s, step) in [(72, 1), (88, 1), (104, 1), (130, 16), (133, 16), (139, 16), (69, 1), (5, 1)] do
    for t in [(0 : Int), 1, 2, 3, 5, 9, 14, 40] do
      test s!"hev_{s}_{step}_{t}" (app "high_edge_variance" ["plane", a s, a step, a t]) (a (highEdgeVariance pl s step t)) U
      test s!"simple_{s}_{step}_{t}" (app "simple_threshold" ["plane", a s, a step, a (3 * t)]) (a (simpleThreshold pl s step (3 * t))) U
      for i in [(1 : Int), 3, 6, 12] do
        let r := normalThreshold pl s step t i
        cnt := cnt + 1
        if r then yes := yes + 1
        test s!"normal_{s}_{step}_{t}_{i}" (app "normal_threshold" ["plane", a s, a step, a t, a i]) (a r) U
  IO.eprintln s!"normal_threshold: {yes} of {cnt} hold"
  if yes < 16 || cnt - yes < 16 then throw (IO.userError "normal_threshold")
  -- the filters, across a vertical and a horizontal edge, and made planes with large steps
  -- (where the saturations work)
  let hard := bytes ((List.range 256).map fun i => if i % 16 < 8 then (if i % 3 == 0 then 250 else 3) else (if i % 5 == 0 then 0 else 255))
  defBuf "hard" hard
  for (s, step) in [(72, 1), (88, 1), (130, 16), (133, 16), (69, 1)] do
    for outer in [true, false] do
      test s!"filter_common_{s}_{step}_{outer}" (app "filter_common" ["plane", a s, a step, a outer]) (a (filterCommon pl s step outer)) U
      test s!"filter_common_hard_{s}_{step}_{outer}" (app "filter_common" ["hard", a s, a step, a outer]) (a (filterCommon hard s step outer)) U
    test s!"filter_mb_edge_{s}_{step}" (app "filter_mb_edge" ["plane", a s, a step]) (a (filterMbEdge pl s step)) U
    test s!"filter_mb_edge_hard_{s}_{step}" (app "filter_mb_edge" ["hard", a s, a step]) (a (filterMbEdge hard s step)) U
  -- the edge loops: a vertical edge (across 1, along the stride) and a horizontal one
  let mut n := 0
  for (src, across, along) in [(8, 1, 16), (128, 16, 1), (4, 1, 16), (64, 16, 1)] do
    for (e, i, h) in [((20 : Int), (6 : Int), (1 : Int)), (40, 12, 2), (9, 3, 0), (63, 1, 0)] do
      for size in [1, 2] do
        test s!"mb_edge_loop_{n}_{size}" (app "filter_mb_edge_loop" ["plane", a src, a across, a along, a (e + 2), a i, a h, a size])
          (a (filterMbEdgeLoop pl src across along (e + 2) i h size)) U
        IO.eprintln s!"loop {n} size {size}: mb changes {diffCount pl (filterMbEdgeLoop pl src across along (e + 2) i h size)}, subblock {diffCount pl (filterSubblockEdgeLoop pl src across along e i h size)}, simple {diffCount pl (filterSimpleEdgeLoop pl src across along (e * 2 + i))}"
        test s!"subblock_edge_loop_{n}_{size}" (app "filter_subblock_edge_loop" ["plane", a src, a across, a along, a e, a i, a h, a size])
          (a (filterSubblockEdgeLoop pl src across along e i h size)) U
      test s!"simple_edge_loop_{n}" (app "filter_simple_edge_loop" ["plane", a src, a across, a along, a (e * 2 + i)])
        (a (filterSimpleEdgeLoop pl src across along (e * 2 + i))) U
      n := n + 1
  -- calculateFilterParameters: segments (deltas and absolute levels), both clamps, the
  -- reference and mode deltas, each range of the sharpness, the thresholds of `hev_threshold`
  let segs : List SegmentHdr := [seg0, { seg0 with enabled := true, lfLevel := #[-30, 50, 9, -63] },
    { seg0 with enabled := true, abs := true, lfLevel := #[14, 63, -5, 40] }]
  let lfs : List LoopFilterHdr := [lf0, { lf0 with level := 20 }, { lf0 with level := 63, sharpness := 3 },
    { lf0 with level := 39, sharpness := 5, deltaEnabled := true, refDelta := #[1, 9, 9, 9], modeDelta := #[-30, 9, 9, 9] },
    { lf0 with level := 10, sharpness := 7, deltaEnabled := true, refDelta := #[-12, 0, 0, 0], modeDelta := #[60, 0, 0, 0] },
    { lf0 with level := 15, sharpness := 4, deltaEnabled := true, refDelta := #[], modeDelta := #[] }]
  let mbs : List MbInfo := [MbInfo.zero, { MbInfo.zero with yMode := 4, segmentId := 1 }, { MbInfo.zero with yMode := 2, segmentId := 3 }]
  n := 0
  for s in segs do
    for l in lfs do
      for m in mbs do
        test s!"filter_parameters_{n}" (app "calculate_filter_parameters" [a s, a l, a m]) (a (calculateFilterParameters s l m)) U
        n := n + 1
  -- the rows of a frame of 2 × 2 macroblocks (planes of 64 × 64 and 32 × 32, with the border)
  let g := Geom.ofMbs 2
  let y := smooth 710 64 64
  let u := smooth 711 32 32
  let v := smooth 712 32 32
  defBuf "frame_y" y
  defBuf "frame_u" u
  defBuf "frame_v" v
  let rows : List (Array MbInfo) := [
    #[{ MbInfo.zero with eobMask := 7 }, { MbInfo.zero with yMode := 4 }],
    #[{ MbInfo.zero with yMode := 1 }, { MbInfo.zero with eobMask := 2147483648, segmentId := 1 }]]
  let seg1 : SegmentHdr := { seg0 with enabled := true, lfLevel := #[0, -8, 0, 0] }
  n := 0
  for (seg, lf) in [(seg0, { lf0 with level := 24 }), (seg1, { lf0 with level := 40, sharpness := 2 }),
                    (seg0, { lf0 with level := 30, useSimple := true }), (seg0, lf0)] do
    for row in [0, 1] do
      let mbi := rows[row]!
      IO.eprintln s!"row {n} {row}: normal changes {diffCount y (filterRowNormal g y u v seg lf row mbi).y} {diffCount u (filterRowNormal g y u v seg lf row mbi).u}, simple {diffCount y (filterRowSimple g y seg lf row mbi)}"
      test s!"filter_row_normal_{n}_{row}" (app "filter_row_normal" [a g, "frame_y", "frame_u", "frame_v", a seg, a lf, a row, a mbi])
        (a (filterRowNormal g y u v seg lf row mbi)) U
      test s!"filter_row_simple_{n}_{row}" (app "filter_row_simple" [a g, "frame_y", a seg, a lf, a row, a mbi])
        (a (filterRowSimple g y seg lf row mbi)) U
      test s!"loopfilter_process_row_{n}_{row}" (app "loopfilter_process_row" [a g, "frame_y", "frame_u", "frame_v", a seg, a lf, a row, a mbi])
        (a (loopfilterProcessRow g y u v seg lf row mbi)) U
    n := n + 1
