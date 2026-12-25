
def U := "lossy_computes"

instance : A WebP.RGBAImage := ⟨fun i => s!"record \{ width = {i.width}; height = {i.height}; rgba = {a i.data} }"⟩

def main : IO Unit := do
  -- the whole lossy semantics of a 'VP8 ' payload, end to end: the frames of proofs/Dixie.antt
  for (name, f) in frames do
    let b ← readFrame f
    let r := WebP.Spec.lossy b
    let .ok _ := r | throw (IO.userError s!"lossy of {f}")
    test s!"lossy_{name}" (app "lossy" [a b]) (a r) U
  -- rejected frames: empty, and not a key frame
  let b ← readFrame "webp-rattle/spec_vp8/testgen/img/g16_q50.webp"
  test "lossy_empty" (app "lossy" ["[]"]) (a (WebP.Spec.lossy ByteArray.empty)) U
  let x := b.set! 0 (b.get! 0 ||| 1)
  test "lossy_inter" (app "lossy" [a x]) (a (WebP.Spec.lossy x)) U
