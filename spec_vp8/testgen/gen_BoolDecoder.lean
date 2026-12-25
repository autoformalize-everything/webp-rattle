
def U := "bool_decoder_computes"

def mkD (input : List Nat) (pos inputLen range value bitCount : Nat) : BoolDecoder :=
  { input := bytes input, pos, inputLen, range := range.toUInt32, value := value.toUInt32, bitCount }

def main : IO Unit := do
  let buf := bytes [0x9d, 0x01, 0x2a, 0xff, 0x00, 0x80, 0x7f, 0x33]
  let sb := a buf
  -- byteAt
  test "byte_at_in" (app "byte_at" [sb, "2"]) (a (byteAt buf 2).toNat)
  test "byte_at_out" (app "byte_at" [sb, "8"]) (a (byteAt buf 8).toNat)
  -- initBoolDecoder
  let mut n := 0
  for (start, sz) in [(0, 8), (3, 5), (6, 2), (7, 1), (7, 0), (7, 2), (9, 4)] do
    test s!"init_{n}" (app "init_bool_decoder" [sb, a start, a sz]) (a (initBoolDecoder buf start sz)) U
    n := n + 1
  -- shiftOnce: bit_count below 8, at 8 with and without input, wrap of value and range, past the end
  let ds := [mkD [1, 2, 3] 1 2 100 0x1234 3,
             mkD [1, 2, 3] 1 2 100 0x1234 7,
             mkD [1, 2, 3] 3 0 100 0x1234 7,
             mkD [1, 2, 0xab] 2 1 0x80000001 0xffffffff 7,
             mkD [1, 2, 0xab] 5 1 0xc0000000 0x80000000 7,
             mkD [] 0 0 127 0 0]
  n := 0
  for d in ds do
    test s!"shift_once_{n}" (app "shift_once" [a d]) (a (shiftOnce d)) U
    n := n + 1
  -- normalize
  n := 0
  for (fuel, d) in [(8, mkD [1, 2, 3] 0 3 1 0x100 0), (8, mkD [1, 2, 3] 0 3 128 0x7fff 5),
                    (8, mkD [0xff, 0xee] 0 2 3 0x7fff 5), (3, mkD [0xff] 0 1 1 5 6), (0, mkD [] 0 0 1 5 6),
                    (8, mkD [7] 0 1 0 5 6)] do
    test s!"normalize_{n}" (app "normalize" [a fuel, a d]) (a (normalize fuel d)) U
    n := n + 1
  -- boolGet: both decisions, probabilities 0, 1, 128, 255, 256 and beyond, range 0 and 1 (the
  -- `range - 1` wrap-around), values at and next to the split, SPLIT wrapping
  n := 0
  for (d, p) in [(mkD [0x12, 0x34, 0x56] 0 3 255 0x1234 0, 128),
                 (mkD [0x12, 0x34, 0x56] 0 3 255 0xf234 0, 128),
                 (mkD [0x12, 0x34, 0x56] 0 3 255 0x8000 0, 128),
                 (mkD [0x12, 0x34, 0x56] 0 3 255 0x7fff 0, 128),
                 (mkD [0x12, 0x34, 0x56] 1 2 200 0x0100 6, 0),
                 (mkD [0x12, 0x34, 0x56] 1 2 200 0x00ff 6, 0),
                 (mkD [0x12, 0x34, 0x56] 1 2 200 0xc700 7, 255),
                 (mkD [0x12, 0x34, 0x56] 1 2 200 0xc6ff 7, 255),
                 (mkD [0x12, 0x34, 0x56] 1 2 129 0x1234 7, 1),
                 (mkD [0xaa, 0xbb] 0 2 0 0x12345678 3, 128),
                 (mkD [0xaa, 0xbb] 0 2 0 0xff345678 3, 200),
                 (mkD [0xaa, 0xbb] 0 2 1 0x00000100 3, 77),
                 (mkD [0xaa, 0xbb] 0 2 1 0x000000ff 3, 77),
                 (mkD [0xaa, 0xbb] 0 2 255 0x9000 3, 256),
                 (mkD [0xaa, 0xbb] 0 2 255 0x9000 3, 4294967296 + 128),
                 (mkD [0xaa, 0xbb] 0 2 0x80000000 0x90000000 3, 255),
                 (mkD [0xaa, 0xbb] 0 2 0xffffffff 0xfffffffe 3, 255),
                 (mkD [0xaa, 0xbb] 5 0 2 0x100 7, 128)] do
    test s!"bool_get_{n}" (app "bool_get" [a d, a p]) (a (boolGet d p)) U
    n := n + 1
  -- the actions over the reference primitives
  let P := specPrims
  let d0 := initBoolDecoder buf 0 8
  let d1 := initBoolDecoder (bytes [0xff, 0xff, 0xff, 0xff, 0x00, 0x13]) 0 6
  let d2 := initBoolDecoder (bytes [0x00, 0x00, 0x91, 0x5a]) 0 4
  n := 0
  for d in [d0, d1, d2] do
    test s!"get_{n}" (app "get" ["spec_prims", "77", a d]) (a (get P 77 d)) U
    test s!"get_bit_{n}" (app "get_bit" ["spec_prims", a d]) (a (getBit P d)) U
    for bits in [0, 1, 7, 16] do
      test s!"get_uint_{n}_{bits}" (app "get_uint" ["spec_prims", a bits, a d]) (a (getUint P bits d)) U
    for bits in [0, 4, 7] do
      test s!"get_int_{n}_{bits}" (app "get_int" ["spec_prims", a bits, a d]) (a (getInt P bits d)) U
      test s!"maybe_get_int_{n}_{bits}" (app "maybe_get_int" ["spec_prims", a bits, a d]) (a (maybeGetInt P bits d)) U
    n := n + 1
  -- readTree on the RFC's three key-frame trees, written out here, with their probabilities
  let yT : Array Int := Tables.kfYModeTree
  let yP : Array Nat := Tables.kfYModeProbs
  let bT : Array Int := Tables.bModeTree
  let bP : Array Nat := (Tables.kfBModeProbs.extract 0 18)
  n := 0
  for d in [d0, d1, d2, initBoolDecoder (bytes [0x6b, 0x21, 0x99, 0x1f, 0xc4]) 0 5,
            initBoolDecoder (bytes [0xd0, 0x4e, 0x77]) 0 3] do
    test s!"read_tree_y_{n}" (app "read_tree" ["spec_prims", a yT, a yP, "0", a d]) (a (readTree P yT yP 0 d)) U
    test s!"read_tree_b_{n}" (app "read_tree" ["spec_prims", a bT, a bP, "0", a d]) (a (readTree P bT bP 0 d)) U
    test s!"read_tree_b9_{n}" (app "read_tree" ["spec_prims", a bT, a bP, "9", a d]) (a (readTree P bT bP 9 d)) U
    n := n + 1
  -- fuel: a tree that loops gives 0 when the fuel runs out
  test "read_tree_loop" (app "read_tree" ["spec_prims", a (#[2, 2, 0, 0] : Array Int), a (#[128, 128] : Array Nat), "0", a d0])
    (a (readTree P #[2, 2, 0, 0] #[128, 128] 0 d0)) U
  test "read_tree_go_fuel" (app "read_tree_go" ["spec_prims", a yT, a yP, "0", "1", "0", a d1])
    (a (readTree.go P yT yP 0 1 0 d1)) U
