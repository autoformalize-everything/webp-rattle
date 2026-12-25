
def U := "idct_add_computes"

def main : IO Unit := do
  let plane := rnd 500 64
  defBuf "plane" plane
  -- px, setPx (in and out of the plane; values out of [0, 255]), clamp255
  for i in [0, 17, 63, 64, 1000] do
    test s!"px_{i}" (app "px" ["plane", a i]) (a (px plane i))
  let mut n := 0
  for (i, v) in [(0, (7 : Int)), (17, 255), (63, 0), (64, 9), (5, -3), (5, 256), (5, 1000)] do
    test s!"set_px_{n}" (app "set_px" ["plane", a i, a v]) (a (setPx plane i v))
    n := n + 1
  for (name, v) in [("m1", (-1 : Int)), ("0", 0), ("1", 1), ("255", 255), ("256", 256), ("m999", -999), ("999", 999)] do
    test s!"clamp255_{name}" (app "clamp255" [a v]) (a (clamp255 v)) U
  test "cospi8sqrt2minus1_is" "cospi8sqrt2minus1" (a cospi8sqrt2minus1)
  test "sinpi8sqrt2_is" "sinpi8sqrt2" (a sinpi8sqrt2)
  -- blocks: small, full range (the sums overflow a `short`), all at the extremes, DC only
  let blocks : List (String × Array Int) := [
    ("zero", Array.replicate 20 0),
    ("dc", #[0, 0] ++ #[800] ++ Array.replicate 17 0),
    ("small", shorts 501 20 256),
    ("mid", shorts 502 20 16),
    ("full", shorts 503 20 1),
    ("full2", shorts 504 20 1),
    ("max", Array.replicate 20 32767),
    ("min", Array.replicate 20 (-32768)),
    ("alt", (Array.range 20).map fun i => if i % 2 == 0 then 32767 else -32768),
    ("alt2", (Array.range 20).map fun i => if (i / 4 + i) % 2 == 0 then 32767 else -32768),
    ("short", #[5, -6, 7])]
  for (name, c) in blocks do
    defConst s!"block_{name}" "List ℤ" (a c)
    for off in [0, 2] do
      test s!"walsh_{name}_{off}" (app "walsh" [s!"block_{name}", a off]) (a (walsh c off)) U
      test s!"idct_columns_{name}_{off}" (app "idct_columns" [s!"block_{name}", a off]) (a (idctColumns c off)) U
      -- at (2, 2) of the 8×8 plane; and at its last row, where three rows fall outside
      test s!"idct_add_{name}_{off}" (app "idct_add" ["plane", "18", "8", s!"block_{name}", a off]) (a (idctAdd plane 18 8 c off)) U
    test s!"idct_add_{name}_edge" (app "idct_add" ["plane", "58", "8", s!"block_{name}", "0"]) (a (idctAdd plane 58 8 c 0)) U
