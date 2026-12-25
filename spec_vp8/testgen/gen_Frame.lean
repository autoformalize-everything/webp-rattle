
def main : IO Unit := do
  -- the record and its fields, in the order of the Lean structure
  let f : WebP.VP8.Frame := { width := 3, height := 2, y := bytes [1, 2, 3, 4, 5, 6], u := bytes [7, 8], v := bytes [9, 10] }
  defConst "frame" "Frame" (a f)
  test "frame_width" "frame.width" (a f.width)
  test "frame_height" "frame.height" (a f.height)
  test "frame_y" "frame.y" (a f.y)
  test "frame_u" "frame.u" (a f.u)
  test "frame_v" "frame.v" (a f.v)
