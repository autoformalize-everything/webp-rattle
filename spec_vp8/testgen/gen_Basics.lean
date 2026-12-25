
def U := "basics_computes"

def main : IO Unit := do
  test "if_true" "(let x : ℕ = if true then 1 else 2 in x)" (a (if true then 1 else 2 : Nat))
  test "if_false" "(let x : ℕ = if false then 1 else 2 in x)" (a (if false then 1 else 2 : Nat))
  test "bool_to_nat_true" "bool_to_nat true" (a true.toNat)
  test "bool_to_nat_false" "bool_to_nat false" (a false.toNat)
  -- `>>>` on `Int` rounds down; `%` on `Int` is never negative; `Int.toNat` of a negative is 0
  for (name, v) in [("m35469", (-35469 : Int)), ("m9", -9), ("m8", -8), ("m7", -7), ("m1", -1), ("0", 0), ("1", 1), ("7", 7), ("8", 8), ("20091", 20091)] do
    for k in [0, 1, 3, 16] do
      test s!"asr_{name}_{k}" (app "asr" [a v, a k]) (a (v >>> k))
    for n in [(1 : Nat), 8, 256, 65536] do
      test s!"emod_{name}_{n}" (app "emod" [a v, a n]) (a (v % (n : Int)))
    test s!"to_nat_{name}" (app "to_nat" [a v]) (a v.toNat)
  -- `ByteArray.extract`: inside, to the end, past the end, from past the end, stop before start
  let b := bytes [10, 11, 12, 13, 14, 15]
  for (s, e) in [(0, 6), (1, 4), (2, 2), (4, 9), (6, 8), (9, 12), (4, 2), (0, 0)] do
    test s!"extract_{s}_{e}" (app "extract" [a b, a s, a e]) (a (b.extract s e))
  for (s, n) in [(0, 0), (0, 4), (16, 8), (7, 1)] do
    test s!"range_from_{s}_{n}" (app "range_from" [a s, a n]) (a (Array.range' s n)) U
  -- the loops: the order of the turns shows in the result
  for (x, y) in [(0, 5), (3, 7), (4, 4), (6, 2)] do
    let r : Nat := Id.run do
      let mut s := 1
      for i in [x:y] do
        s := s * 10 + i
      return s
    test s!"for_range_{x}_{y}" (app "for_range" [a x, a y, "1", "λ i s. s * 10 + i"]) (a r) U
    let ro : Except String Nat := do
      let mut s := 1
      for i in [x:y] do
        if i == 5 then throw "five"
        s := s * 10 + i
      return s
    test s!"for_range_opt_{x}_{y}" (app "for_range_opt" [a x, a y, "1", "λ i s. if eqb i 5 then None else Some (s * 10 + i)"]) (a ro) U
  let xs : List Nat := [4, 0, 9, 2]
  let r : Nat := Id.run do
    let mut s := 1
    for x in xs do
      s := s * 10 + x
    return s
  test "for_each_list" (app "for_each" [a xs, "1", "λ x s. s * 10 + x"]) (a r) U
  test "for_each_empty" "for_each {A = ℕ} [] 1 (λ x s. s * 10 + x)" "1" U
  let f (x : Nat) : Except String Nat := if x < 3 then pure (x + 1) else throw "big"
  for (name, v) in [("ok", (pure 2 : Except String Nat)), ("fails", pure 3), ("none", throw "e")] do
    test s!"and_then_{name}" (app "and_then" [a v, "λ x. if ltb x 3 then Some (x + 1) else None"]) (a (v >>= f))
    test s!"map_opt_{name}" (app "map_opt" ["λ x. x + 1", a v]) (a (v.map (· + 1)))
