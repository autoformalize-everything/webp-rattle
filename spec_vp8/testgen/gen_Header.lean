
def U := "header_computes"
def P := specPrims

def files : List (String × String) := [
  ("small_1x1", "corpus-src/libwebp-test-data/small_1x1.webp"),
  ("small_31x13", "corpus-src/libwebp-test-data/small_31x13.webp"),
  ("very_short", "corpus-src/libwebp-test-data/very_short.webp"),
  ("enc_e114", "build/dixie/examples/lf_level_clamp_order/enc_e114_partitions0_syn_text_64x64__hdr_b15_bit5.vp8"),
  ("lf_clamp_1", "build/dixie/examples/lf_level_clamp_order/lf_clamp_1.vp8"),
  ("dq_minus1_segmap", "build/dixie/examples/dequant_qidx_minus1/dq_minus1_segmap.vp8"),
  ("cwebp_c248", "build/dixie/examples/seg_update_data0/cwebp_c248_syn_gradient_128x128__hdr_b10_bit3.vp8")]

def seg0 : SegmentHdr := { enabled := false, updateData := false, updateMap := false, abs := false, treeProbs := #[0, 0, 0], lfLevel := #[0, 0, 0, 0], quantIdx := #[0, 0, 0, 0] }
def quant0 : QuantHdr := { qIndex := 0, deltaUpdate := false, y1DcDeltaQ := 0, y2DcDeltaQ := 0, y2AcDeltaQ := 0, uvDcDeltaQ := 0, uvAcDeltaQ := 0 }

def main : IO Unit := do
  -- parseFrameHeader: real frame tags (the first 10 bytes, with the frame's size)
  for (name, f) in files do
    let b ← readFrame f
    test s!"parse_{name}" (app "parse_frame_header" [a (b.extract 0 10), a b.size]) (a (parseFrameHeader (b.extract 0 10) b.size)) U
  -- and made ones: too short; the first partition does not fit (key frame: sz ≤ part0 + 10,
  -- other frame: sz ≤ part0 + 3); bad start code, byte by byte; zero width; zero height;
  -- a frame that is no key frame; scale bits, `data[9] ≥ 128`; version, experimental, hidden
  let hd (tag : Nat) (rest : List Nat) : ByteArray := bytes ([tag % 256, tag / 256 % 256, tag / 65536] ++ rest)
  let k := [0x9d, 0x01, 0x2a]
  let cases : List (String × ByteArray × Nat) := [
    ("short", hd (16 + 32 * 5) (k ++ [16, 0, 16, 0]), 9),
    ("fits_not", hd (16 + 32 * 5) (k ++ [16, 0, 16, 0]), 15),
    ("fits", hd (16 + 32 * 5) (k ++ [16, 0, 16, 0]), 16),
    ("inter_fits_not", hd (1 + 16 + 32 * 5) (k ++ [16, 0, 16, 0]), 10),
    ("inter", hd (1 + 16 + 32 * 7) (k ++ [16, 0, 16, 0]), 11),
    ("start0", hd (16 + 32 * 5) ([0x9c, 0x01, 0x2a] ++ [16, 0, 16, 0]), 100),
    ("start1", hd (16 + 32 * 5) ([0x9d, 0x00, 0x2a] ++ [16, 0, 16, 0]), 100),
    ("start2", hd (16 + 32 * 5) ([0x9d, 0x01, 0x2b] ++ [16, 0, 16, 0]), 100),
    ("width0", hd (16 + 32 * 5) (k ++ [0, 0xc0, 16, 0]), 100),
    ("height0", hd (16 + 32 * 5) (k ++ [16, 0, 0, 0x40]), 100),
    ("scales", hd (2 * 3 + 8 + 16 + 32 * 0x7ffff) (k ++ [0xff, 0x7f, 0x01, 0xc0]), 600000),
    ("scale_h2", hd (2 * 2 + 16 + 32 * 300) (k ++ [0x34, 0x92, 0xff, 0xbf]), 1000),
    ("hidden", hd (2 * 1 + 32 * 1) (k ++ [1, 0, 1, 0]), 12)]
  for (name, b, sz) in cases do
    test s!"parse_{name}" (app "parse_frame_header" [a b, a sz]) (a (parseFrameHeader b sz)) U
  -- the header of the first partition, step by step as `decode_frame` reads it
  for (name, f) in files do
    let b ← readFrame f
    let .ok hdr := parseFrameHeader b b.size | throw (IO.userError "parse")
    let np0 := (runB (do let _ ← getUint P 2; let _ ← decodeSegmentationHeader P; let _ ← decodeLoopfilterHeader P; getUint P 2)
      (initBoolDecoder b 10 hdr.part0Sz)).1
    -- the first partition and the partition sizes are all that these steps read
    let part := b.extract 0 (10 + hdr.part0Sz + 3 * ((1 <<< np0) - 1))
    let B := s!"buf_{name}"
    defBuf B part
    let d0 := initBoolDecoder part 10 hdr.part0Sz
    test s!"init_{name}" (app "init_bool_decoder" [B, "10", a hdr.part0Sz]) (aDec B d0) U
    let r1 := runB (getUint P 2) d0
    test s!"reserved_{name}" (app "get_uint" ["spec_prims", "2", aDec B d0]) (aRes B r1) U
    let r2 := runB (decodeSegmentationHeader P) r1.2
    test s!"segmentation_{name}" (app "decode_segmentation_header" ["spec_prims", aDec B r1.2]) (aRes B r2) U
    let r3 := runB (decodeLoopfilterHeader P) r2.2
    test s!"loopfilter_{name}" (app "decode_loopfilter_header" ["spec_prims", aDec B r2.2]) (aRes B r3) U
    let r4 := runB (getUint P 2) r3.2
    test s!"partitions_bits_{name}" (app "get_uint" ["spec_prims", "2", aDec B r3.2]) (aRes B r4) U
    test s!"token_partitions_{name}" (app "token_partitions" [B, a (1 <<< r4.1), a (10 + hdr.part0Sz), a (b.size - 10 - hdr.part0Sz)])
      (a (tokenPartitions part (1 <<< r4.1) (10 + hdr.part0Sz) (b.size - 10 - hdr.part0Sz))) U
    let r5 := runB (decodeQuantizerHeader P) r4.2
    test s!"quantizer_{name}" (app "decode_quantizer_header" ["spec_prims", aDec B r4.2]) (aRes B r5) U
    let r6 := runB (decodeReferenceHeader P) r5.2
    test s!"reference_{name}" (app "decode_reference_header" ["spec_prims", aDec B r5.2]) (aRes B r6) U
    let r7 := runB (decodeEntropyHeader P) r6.2
    test s!"entropy_{name}" (app "decode_entropy_header" ["spec_prims", aDec B r6.2]) (aRes B r7) U
    test s!"dequant_{name}" (app "dequant_init" [a r2.1, a r5.1]) (a (dequantInit r2.1 r5.1)) U
  -- the same headers on arbitrary bytes, which take the other branches
  for seed in [1, 2, 3, 4, 5, 6, 7, 8] do
    let b := rnd seed 24
    let B := s!"rnd_{seed}"
    defBuf B b
    let d0 := initBoolDecoder b 0 24
    test s!"segmentation_rnd_{seed}" (app "decode_segmentation_header" ["spec_prims", aDec B d0]) (aRes B (runB (decodeSegmentationHeader P) d0)) U
    test s!"loopfilter_rnd_{seed}" (app "decode_loopfilter_header" ["spec_prims", aDec B d0]) (aRes B (runB (decodeLoopfilterHeader P) d0)) U
    test s!"quantizer_rnd_{seed}" (app "decode_quantizer_header" ["spec_prims", aDec B d0]) (aRes B (runB (decodeQuantizerHeader P) d0)) U
  -- tokenPartitions: sizes that are truncated, a partition that is truncated, the last partition
  -- takes the rest
  let pb := bytes [9, 9, 9, 9, 3, 0, 0, 4, 0, 0, 0, 1, 0, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7]
  defBuf "parts_buf" pb
  let mut n := 0
  for (np, off, sz) in [(1, 4, 0), (1, 4, 24), (2, 4, 2), (2, 4, 3), (2, 4, 5), (2, 4, 6), (4, 4, 8), (4, 4, 16),
                        (4, 4, 272), (4, 4, 273), (4, 4, 400), (8, 4, 24), (8, 4, 20), (2, 26, 10), (0, 4, 5)] do
    test s!"token_partitions_{n}" (app "token_partitions" ["parts_buf", a np, a off, a sz]) (a (tokenPartitions pb np off sz)) U
    n := n + 1
  -- clampQ, dcQ, acQ, cdiv
  for (name, q) in [("m5", (-5 : Int)), ("m1", -1), ("0", 0), ("60", 60), ("127", 127), ("128", 128), ("200", 200)] do
    test s!"clamp_q_{name}" (app "clamp_q" [a q]) (a (clampQ q)) U
    test s!"dc_q_{name}" (app "dc_q" [a q]) (a (dcQ q)) U
    test s!"ac_q_{name}" (app "ac_q" [a q]) (a (acQ q)) U
  n := 0
  for (x, y) in [((7 : Int), (2 : Int)), (-7, 2), (7, -2), (-7, -2), (620, 100), (-620, 100), (5, 0), (0, 3)] do
    test s!"cdiv_{n}" (app "cdiv" [a x, a y]) (a (cdiv x y))
    n := n + 1
  -- dequantInit: no segments; `q = -1` keeps the zero factors unless `delta_update`; deltas and
  -- absolute values; the clamps of `uvdc` (132) and `y2ac` (8); indices out of the table
  let segs : List SegmentHdr := [seg0,
    { seg0 with enabled := true, quantIdx := #[-1, -2, 5, 200] },
    { seg0 with enabled := true, abs := true, quantIdx := #[-1, 127, 0, 130] },
    { seg0 with enabled := true, abs := true, quantIdx := #[3, -9] }]
  let quants : List QuantHdr := [quant0,
    { quant0 with qIndex := 0, deltaUpdate := true },
    { quant0 with qIndex := 127, deltaUpdate := true, y1DcDeltaQ := -15, y2DcDeltaQ := 15, y2AcDeltaQ := -7, uvDcDeltaQ := 3, uvAcDeltaQ := -128 },
    { quant0 with qIndex := 1, deltaUpdate := false, y2AcDeltaQ := -4, uvDcDeltaQ := 120 }]
  n := 0
  for s in segs do
    for q in quants do
      test s!"dequant_init_{n}" (app "dequant_init" [a s, a q]) (a (dequantInit s q)) U
      n := n + 1
