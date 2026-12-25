
def U := "dixie_computes"

def main : IO Unit := do
  -- runB
  let d0 := initBoolDecoder (bytes [0x5a, 0x3c, 0x91]) 0 3
  defBuf "three" (bytes [0x5a, 0x3c, 0x91])
  test "run_b_get_uint" (app "run_b" [app "get_uint" ["spec_prims", "5"], aDec "three" d0]) (aRes "three" (runB (getUint specPrims 5) d0)) U
  -- cropPlane: inside the plane, a single row, no row, no column, and past the end of the
  -- plane (the rows that are there are cut short)
  let pl := rnd 800 60
  defBuf "plane" pl
  for (o, s, n, r) in [(11, 10, 4, 3), (0, 10, 10, 6), (25, 10, 3, 1), (11, 10, 4, 0), (11, 10, 0, 3), (36, 10, 8, 4), (70, 10, 2, 2)] do
    test s!"crop_plane_{o}_{s}_{n}_{r}" (app "crop_plane" ["plane", a o, a s, a n, a r]) (a (cropPlane pl o s n r)) U
  -- real frames: the headers, the rows (from the headers), the whole frame
  for (name, f) in frames do
    let b ← readFrame f
    let B := s!"frame_{name}"
    defBuf B b
    let .ok H := decodeHeaders specPrims b | throw (IO.userError s!"headers of {f}")
    defConst s!"headers_{name}" "Headers" (aHeaders B H)
    test s!"decode_headers_{name}" (app "decode_headers" ["spec_prims", B]) s!"Some headers_{name}" U
    let c := (H.hdr.w + 15) / 16
    let r := (H.hdr.h + 15) / 16
    let img := decodeRows specPrims b H c r
    IO.eprintln s!"{name}: {b.size} bytes, {H.hdr.w}x{H.hdr.h}, {c}x{r} macroblocks, filter level {H.lf.level} simple {H.lf.useSimple}, segments {H.seg.enabled}, {H.parts.size} partitions"
    test s!"decode_rows_{name}" (app "decode_rows" ["spec_prims", B, s!"headers_{name}", a c, a r]) (a img) U
    let fr := decode b
    let .ok _ := fr | throw (IO.userError s!"decode of {f}")
    defConst s!"decoded_{name}" "Option Frame" (a fr)
    test s!"decode_{name}" (app "decode" [B]) s!"decoded_{name}" U
    if name == "small_1x1" || name == "g16_q50" then
      test s!"decode_with_{name}" (app "decode_with" ["spec_prims", B]) s!"decoded_{name}" U
  -- frames that are rejected, made from a real one: experimental (version 4), not a key frame,
  -- not shown, colour space bit set, clamping type bit set, cut inside the first partition
  -- (the frame header rejects it), cut before the end of the last token partition
  -- (accepted: the last partition takes what is left), cut inside the partition sizes of a
  -- frame with four partitions
  let b ← readFrame "webp-rattle/spec_vp8/testgen/img/g16_q50.webp"
  let b4 ← readFrame "corpus-src/libwebp-test-data/small_31x13.webp"
  let .ok H4 := decodeHeaders specPrims b4 | throw (IO.userError "headers")
  let cases : List (String × ByteArray × Bool) := [
    ("experimental", b.set! 0 (b.get! 0 ||| 8), false),
    ("inter", b.set! 0 (b.get! 0 ||| 1), false),
    ("hidden", b.set! 0 (b.get! 0 &&& 0xef), false),
    ("color_space", b.set! 10 (b.get! 10 ||| 0x80), false),
    ("clamping", b.set! 10 0x7f, false),
    ("cut_part0", b.extract 0 20, false),
    ("cut_tokens", b.extract 0 40, true),
    ("empty", ByteArray.empty, false),
    ("cut_sizes", b4.extract 0 (10 + H4.hdr.part0Sz + 8), false),
    ("cut_partition", b4.extract 0 (b4.size - 60), false)]
  for (name, x, ok) in cases do
    let r := decodeHeaders specPrims x
    if r.toOption.isSome != ok then throw (IO.userError s!"case {name}: {r.toOption.isSome}")
    defBuf s!"bad_{name}" x
    match r with
    | .ok H => test s!"decode_headers_{name}" (app "decode_headers" ["spec_prims", s!"bad_{name}"]) s!"Some {arg (aHeaders s!"bad_{name}" H)}" U
    | .error e =>
      IO.eprintln s!"{name}: {e}"
      test s!"decode_headers_{name}" (app "decode_headers" ["spec_prims", s!"bad_{name}"]) "None" U
    test s!"decode_{name}" (app "decode" [s!"bad_{name}"]) (a (decode x)) U
