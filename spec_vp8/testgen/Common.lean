import WebP.Spec.VP8
import WebP.Spec.Decode
/-! Printers of Lean values as AnTT terms, and of `refl` tests. Shared by the generators. -/
open WebP.Spec.VP8

class A (α : Type) where
  a : α → String
export A (a)

instance : A Nat := ⟨fun n => toString n⟩
instance : A Bool := ⟨fun b => if b then "true" else "false"⟩
instance : A Int := ⟨fun i => if i ≥ 0 then s!"pos {i.toNat}" else s!"negsuc {(-i - 1).toNat}"⟩

/-- An argument: parenthesized unless atomic. -/
def arg (s : String) : String :=
  if s.any (· == ' ') && !(s.startsWith "(" && s.endsWith ")" && !(s.drop 1).any (· == '(')) && !(s.startsWith "[")
  then s!"({s})" else s

def listA {α} [A α] (l : List α) : String :=
  if l.isEmpty then "[]" else "[ " ++ ", ".intercalate (l.map a) ++ " ]"

instance {α} [A α] : A (List α) := ⟨listA⟩
instance {α} [A α] : A (Array α) := ⟨fun x => listA x.toList⟩
instance : A ByteArray := ⟨fun b => listA (b.toList.map (·.toNat))⟩
/-- Lean's `α × β × γ` is AnTT's flat triple: the components of a right-nested pair, with no brackets. -/
class Flat (β : Type) where
  flat : β → String
instance (priority := low) {β} [A β] : Flat β := ⟨a⟩
instance {α β} [A α] [Flat β] : Flat (α × β) := ⟨fun (x, y) => s!"{a x}, {Flat.flat y}"⟩
instance {α β} [A α] [Flat β] : A (α × β) := ⟨fun (x, y) => s!"({a x}, {Flat.flat y})"⟩
instance {α} [A α] : A (Id α) := ⟨fun x => a (α := α) x⟩
instance {α} [A α] : A (Option α) := ⟨fun | none => "None" | some x => s!"Some {arg (a x)}"⟩
instance {α} [A α] : A (Except String α) := ⟨fun | .error _ => "None" | .ok x => s!"Some {arg (a x)}"⟩

instance : A BoolDecoder := ⟨fun d =>
  s!"record \{ input = {a d.input}; pos = {d.pos}; input_len = {d.inputLen}; range = {d.range.toNat}; value = {d.value.toNat}; bit_count = {d.bitCount} }"⟩

/-- `f x y` -/
def app (f : String) (xs : List String) : String := " ".intercalate (f :: xs.map arg)

/-- One test: `pub name : lhs ≡ rhs`, by `refl` under `unfolding sets`. -/
def test (name lhs rhs : String) (unf : String := "") : IO Unit := do
  IO.println s!"pub {name} : {lhs} ≡ {rhs}"
  if unf ≠ "" then IO.println s!"unfolding {unf}"
  IO.println s!"{name} = refl\n"

def bytes (l : List Nat) : ByteArray := ⟨(l.map (·.toUInt8)).toArray⟩

/-- A named constant of the test file. -/
def defConst (name ty val : String) : IO Unit :=
  IO.println s!"abbrev {name} : {ty}\n{name} = {val}\n"

def defBuf (name : String) (b : ByteArray) : IO Unit := defConst name "List ℕ" (a b)

/-- A decoder whose input is the named buffer. -/
def aDec (input : String) (d : BoolDecoder) : String :=
  s!"record \{ input = {input}; pos = {d.pos}; input_len = {d.inputLen}; range = {d.range.toNat}; value = {d.value.toNat}; bit_count = {d.bitCount} }"

/-- The result of a `BoolM` action on a decoder over the named buffer. -/
def aRes {α} [A α] (input : String) (r : α × BoolDecoder) : String := s!"({a r.1}, {aDec input r.2})"

/-- The 'VP8 ' payload of a WebP file, or the file itself (a raw frame). -/
def payload (b : ByteArray) : ByteArray :=
  if b.size > 20 && b.extract 0 4 == "RIFF".toUTF8 then b.extract 20 (20 + ((b.get! 16).toNat + 256 * (b.get! 17).toNat + 65536 * (b.get! 18).toNat)) else b

def readFrame (f : String) : IO ByteArray := do
  return payload (← IO.FS.readBinFile s!"{(← IO.getEnv "WEBP_ROOT").getD ".."}/{f}")

/-- Pseudo-random bytes. -/
def rnd (seed n : Nat) : ByteArray := Id.run do
  let mut s := seed * 2654435761 + 12345
  let mut out := ByteArray.empty
  for _ in [0:n] do
    s := (s * 6364136223846793005 + 1442695040888963407) % 18446744073709551616
    out := out.push (s >>> 33).toUInt8
  return out

instance : A FrameHdr := ⟨fun h =>
  s!"record \{ is_keyframe = {a h.isKeyframe}; is_experimental = {a h.isExperimental}; version = {h.version}; is_shown = {a h.isShown}; part0_sz = {h.part0Sz}; w = {h.w}; h = {h.h}; scale_w = {h.scaleW}; scale_h = {h.scaleH} }"⟩
instance : A SegmentHdr := ⟨fun h =>
  s!"record \{ enabled = {a h.enabled}; update_data = {a h.updateData}; update_map = {a h.updateMap}; abs = {a h.abs}; tree_probs = {a h.treeProbs}; lf_level = {a h.lfLevel}; quant_idx = {a h.quantIdx} }"⟩
instance : A LoopFilterHdr := ⟨fun h =>
  s!"record \{ use_simple = {a h.useSimple}; level = {h.level}; sharpness = {h.sharpness}; delta_enabled = {a h.deltaEnabled}; ref_delta = {a h.refDelta}; mode_delta = {a h.modeDelta} }"⟩
instance : A QuantHdr := ⟨fun h =>
  s!"record \{ q_index = {h.qIndex}; delta_update = {a h.deltaUpdate}; y1_dc_delta_q = {a h.y1DcDeltaQ}; y2_dc_delta_q = {a h.y2DcDeltaQ}; y2_ac_delta_q = {a h.y2AcDeltaQ}; uv_dc_delta_q = {a h.uvDcDeltaQ}; uv_ac_delta_q = {a h.uvAcDeltaQ} }"⟩
instance : A EntropyHdr := ⟨fun h =>
  s!"record \{ coeff_probs = {a h.coeffProbs}; coeff_skip_enabled = {a h.coeffSkipEnabled}; coeff_skip_prob = {h.coeffSkipProb} }"⟩
instance : A DequantFactors := ⟨fun h => s!"record \{ quant_idx = {a h.quantIdx}; factor = {a h.factor} }"⟩

instance : A MbInfo := ⟨fun m =>
  s!"record \{ y_mode = {m.yMode}; uv_mode = {m.uvMode}; segment_id = {m.segmentId}; skip_coeff = {a m.skipCoeff}; modes = {a m.modes}; eob_mask = {m.eobMask} }"⟩

/-- The headers of a real frame, and the frame cut after the first partition and the partition sizes. -/
def headersOf (f : String) : IO (ByteArray × ByteArray × Headers) := do
  let b ← readFrame f
  let .ok H := decodeHeaders specPrims b | throw (IO.userError s!"headers of {f}")
  let part := b.extract 0 (10 + H.hdr.part0Sz + 3 * (H.parts.size - 1))
  let .ok H' := decodeHeaders specPrims (part ++ ⟨Array.replicate (b.size - part.size) 0⟩) | throw (IO.userError s!"headers of {f}, cut")
  -- the decoder after the headers reads the first partition only
  return (b, part, { H with bool := { H'.bool with input := part } })

/-- Pseudo-random `short`s, divided by `scale`. -/
def shorts (seed n : Nat) (scale : Nat) : Array Int :=
  let b := rnd seed (2 * n)
  (Array.range n).map fun i =>
    let v : Int := ((b.get! (2 * i)).toNat * 256 + (b.get! (2 * i + 1)).toNat : Nat)
    (v - 32768) / (scale : Int)

instance : A Geom := ⟨fun g => s!"record \{ stride = {g.stride}; uv_stride = {g.uvStride}; y_origin = {g.yOrigin}; uv_origin = {g.uvOrigin} }"⟩
instance : A Img := ⟨fun i => s!"record \{ y = {a i.y}; u = {a i.u}; v = {a i.v} }"⟩

def allZero (b : ByteArray) : Bool := b.toList.all (· == 0)

/-- A plane that looks like a decoded picture: steps at the 16- and 4-pixel block edges, and noise. -/
def smooth (seed w h : Nat) : ByteArray := Id.run do
  let noise := rnd seed (w * h)
  let mut out := ByteArray.empty
  for y in [0:h] do
    for x in [0:w] do
      let v := 60 + (x / 16) * 9 + (y / 16) * 7 + (x / 4 % 2) * 4 + (y / 4 % 3) * 3 + (noise.get! (y * w + x)).toNat % 5
        + (if (x + 3 * y) % 23 == 0 then 40 else 0)
      out := out.push v.toUInt8
  return out

instance : A FilterParams := ⟨fun f => s!"record \{ edge_limit = {a f.edgeLimit}; interior_limit = {a f.interiorLimit}; hev_threshold = {a f.hevThreshold} }"⟩

/-- In how many places two planes differ. -/
def diffCount (x y : ByteArray) : Nat := ((List.range x.size).filter fun i => x.get! i != y.get! i).length

instance : A WebP.VP8.Frame := ⟨fun f => s!"record \{ width = {f.width}; height = {f.height}; y = {a f.y}; u = {a f.u}; v = {a f.v} }"⟩

/-- The headers of a frame that is the named buffer. -/
def aHeaders (input : String) (H : Headers) : String :=
  s!"record \{ hdr = {a H.hdr}; seg = {a H.seg}; lf = {a H.lf}; parts = {a H.parts}; quant = {a H.quant}; ent = {a H.ent}; bool = {aDec input H.bool} }"

/-- The frames of the end-to-end tests: name, file, whether the whole decoding is tested. -/
def frames : List (String × String) := [
  ("small_1x1", "corpus-src/libwebp-test-data/small_1x1.webp"),
  ("g16_q50", "webp-rattle/spec_vp8/testgen/img/g16_q50.webp"),
  ("b16_simple", "webp-rattle/spec_vp8/testgen/img/b16_simple.webp"),
  ("b16_q90", "webp-rattle/spec_vp8/testgen/img/b16_q90.webp"),
  ("n16_q20_f80", "webp-rattle/spec_vp8/testgen/img/n16_q20_f80.webp"),
  ("n9x7_q75", "webp-rattle/spec_vp8/testgen/img/n9x7_q75.webp"),
  ("g20_q60", "webp-rattle/spec_vp8/testgen/img/g20_q60.webp"),
  ("b32x16_q40", "webp-rattle/spec_vp8/testgen/img/b32x16_q40.webp"),
  ("g16x32_q50", "webp-rattle/spec_vp8/testgen/img/g16x32_q50.webp"),
  ("g32_q50", "webp-rattle/spec_vp8/testgen/img/g32_q50.webp"),
  ("small_31x13", "corpus-src/libwebp-test-data/small_31x13.webp"),
  ("partitions4_1x17", "webp-rattle/spec_vp8/testgen/img/dixie_partitions4_1x17_trunc.vp8"),
  ("very_short_as_32x32", "webp-rattle/spec_vp8/testgen/img/very_short_as_32x32.vp8"),
  ("made_skip_127", "webp-rattle/spec_vp8/testgen/img/made_skip_127.vp8"),
  ("made_skip_220", "webp-rattle/spec_vp8/testgen/img/made_skip_220.vp8")]
