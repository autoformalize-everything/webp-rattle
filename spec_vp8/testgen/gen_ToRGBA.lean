
def U := "to_rgba_computes"
open WebP.VP8

def mkFrame (seed w h : Nat) : Frame :=
  let uvw := (w + 1) / 2
  let uvh := (h + 1) / 2
  { width := w, height := h, y := rnd seed (w * h), u := rnd (seed + 1) (uvw * uvh), v := rnd (seed + 2) (uvw * uvh) }

def main : IO Unit := do
  let pl := bytes [7, 200, 31, 255]
  for i in [0, 3, 4, 100] do
    test s!"rd_plane_{i}" (app "rd_plane" [a pl, a i]) (a (rdPlane pl i))
    for v in [0, 255, 256, 1000] do
      test s!"wr_plane_{i}_{v}" (app "wr_plane" [a pl, a i, a v]) (a (wrPlane pl i v)) U
  for (v, c) in [(0, 19077), (255, 19077), (255, 33050), (128, 6419), (1, 255), (200, 13320)] do
    test s!"mul_hi_{v}_{c}" (app "mul_hi" [a v, a c]) (a (mulHi v c))
  -- clip8: below zero, zero, the last value before 255 (16383), the first clipped (16384)
  for (p, n) in [(0, 0), (5, 6), (6, 5), (70, 6), (16383, 0), (16384, 0), (16385, 1), (16384, 1), (40000, 14234), (14234, 14234), (14297, 14234), (14298, 14234), (30617, 14234), (30618, 14234)] do
    test s!"clip8_{p}_{n}" (app "clip8" [a p, a n]) (a (clip8 p n)) U
  -- the three channels on the corners and inside of the range of (y, u, v)
  for y in [0, 16, 100, 235, 255] do
    for c in [0, 16, 90, 128, 240, 255] do
      test s!"yuv_to_r_{y}_{c}" (app "yuv_to_r" [a y, a c]) (a (yuvToR y c)) U
      test s!"yuv_to_b_{y}_{c}" (app "yuv_to_b" [a y, a c]) (a (yuvToB y c)) U
      for v in [0, 128, 255] do
        test s!"yuv_to_g_{y}_{c}_{v}" (app "yuv_to_g" [a y, a c, a v]) (a (yuvToG y c v)) U
  -- putRGBA: in the buffer, at its end (the last bytes are not written), past it
  let out := bytes (List.replicate 14 9)
  for i in [0, 2, 3, 7] do
    test s!"put_rgba_{i}" (app "put_rgba" [a out, a i, "81", "90", "240"]) (a (putRGBA out i 81 90 240)) U
  -- upsampleLinePair: one line and two lines, widths 1 to 6
  for w in [1, 2, 3, 4, 5, 6] do
    let f := mkFrame (900 + w) w 4
    let F := s!"frame_w{w}"
    defConst F "Frame" (a f)
    let out := ByteArray.mk (Array.replicate (4 * w * 4) 0)
    let O := s!"replicate {4 * w * 4} 0"
    test s!"upsample_one_{w}" (app "upsample_line_pair" [F, O, "0", "None", "0", "0"]) (a (upsampleLinePair f out 0 none 0 0)) U
    test s!"upsample_pair_{w}" (app "upsample_line_pair" [F, O, "1", "Some 2", "0", "1"]) (a (upsampleLinePair f out 1 (some 2) 0 1)) U
    test s!"upsample_last_{w}" (app "upsample_line_pair" [F, O, "3", "None", "1", "1"]) (a (upsampleLinePair f out 3 none 1 1)) U
    test s!"frame_to_rgba_{w}x4" (app "frame_to_rgba" [F]) (a f.toRGBA) U
  -- Frame.toRGBA: frames of 2 × 2 and 3 × 3, a pixel, a row, a column, odd and even sizes,
  -- an empty frame, and a frame whose planes are shorter than its size says (read as 0)
  for (w, h) in [(1, 1), (2, 2), (3, 3), (1, 5), (7, 1), (8, 2), (5, 5), (6, 3), (0, 3), (3, 0)] do
    let f := mkFrame (950 + 10 * w + h) w h
    test s!"frame_to_rgba_{w}x{h}" (app "frame_to_rgba" [a f]) (a f.toRGBA) U
  let f := mkFrame 990 4 4
  let short : WebP.VP8.Frame := { f with y := f.y.extract 0 9, u := f.u.extract 0 3, v := ByteArray.empty }
  test "frame_to_rgba_short_planes" (app "frame_to_rgba" [a short]) (a short.toRGBA) U
  -- extreme planes: all 0, all 255
  for (name, y, c) in [("black", 0, 0), ("white", 255, 255), ("y255_c0", 255, 0), ("y0_c255", 0, 255)] do
    let f : WebP.VP8.Frame := { width := 3, height := 2, y := bytes (List.replicate 6 y), u := bytes (List.replicate 2 c), v := bytes (List.replicate 2 c) }
    test s!"frame_to_rgba_{name}" (app "frame_to_rgba" [a f]) (a f.toRGBA) U
