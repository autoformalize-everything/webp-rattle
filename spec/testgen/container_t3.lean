import WebP.Spec.Decode
import WebP.Container.Demux
open WebP.Spec

class A (α : Type) where
  f : α → String
  tail : α → String := f

def paren (s : String) : String :=
  if s.startsWith "(" || s.startsWith "[" || !(s.contains ' ') then s else "(" ++ s ++ ")"

instance : A Nat := ⟨toString, toString⟩
instance : A Bool := ⟨fun b => if b then "true" else "false", fun b => if b then "true" else "false"⟩
instance : A UInt32 := ⟨fun x => toString x.toNat, fun x => toString x.toNat⟩
instance : A UInt8 := ⟨fun x => toString x.toNat, fun x => toString x.toNat⟩
def fInt (i : Int) : String := match i with
  | .ofNat n => s!"pos {n}"
  | .negSucc n => s!"negsuc {n}"
instance : A Int := ⟨fInt, fInt⟩
def fList {α : Type} [A α] (l : List α) : String :=
  if l.isEmpty then "[]" else "[ " ++ ", ".intercalate (l.map A.f) ++ " ]"
instance {α : Type} [A α] : A (List α) := ⟨fList, fList⟩
instance {α : Type} [A α] : A (Array α) := ⟨fun a => fList a.toList, fun a => fList a.toList⟩
instance : A ByteArray := ⟨fun b => fList (b.toList.map (·.toNat)), fun b => fList (b.toList.map (·.toNat))⟩
def fOpt {α : Type} [A α] (o : Option α) : String := match o with
  | none => "None" | some x => "Some " ++ paren (A.f x)
instance {α : Type} [A α] : A (Option α) := ⟨fOpt, fOpt⟩
def fExc {α : Type} [A α] (o : Except String α) : String := match o with
  | .error _ => "None" | .ok x => "Some " ++ paren (A.f x)
instance {α : Type} [A α] : A (Except String α) := ⟨fExc, fExc⟩
instance {α β : Type} [A α] [A β] : A (α × β) :=
  ⟨fun (a, b) => "(" ++ A.f a ++ ", " ++ A.tail b ++ ")", fun (a, b) => A.f a ++ ", " ++ A.tail b⟩

def out {α : Type} [A α] (name : String) (v : α) : IO Unit := IO.println (name ++ "\t" ++ A.f v)

instance : A Chunk := ⟨fun c => s!"mk_chunk {c.tag} {c.off} {c.size}", fun c => s!"mk_chunk {c.tag} {c.off} {c.size}"⟩
def fVp8x (x : VP8XInfo) : String := s!"mk_vp8x {x.flags} {x.canvasWidth} {x.canvasHeight}"
instance : A VP8XInfo := ⟨fVp8x, fVp8x⟩
def fFrame (f : FrameInfo) : String :=
  s!"mk_frame {f.x} {f.y} {f.width} {f.height} {f.duration} {A.f f.blend} {A.f f.dispose} {paren (A.f f.alph)} {paren (A.f f.bits)}"
instance : A FrameInfo := ⟨fFrame, fFrame⟩
def fLayout (l : Layout) : String := match l with
  | .still v a b => s!"Layout.still {paren (A.f v)} {paren (A.f a)} {paren (A.f b)}"
  | .animated x bg lc fs => s!"Layout.animated {paren (A.f x)} {bg} {lc} {paren (A.f fs)}"
instance : A Layout := ⟨fLayout, fLayout⟩
def fOutput (o : Output) : String :=
  s!"mk_output {o.width} {o.height} {A.f o.animated} {A.f o.hasAlpha} {A.f o.lossy} {o.loopCount} {o.background} {paren (A.f o.frames)}"
instance : A Output := ⟨fOutput, fOutput⟩
def fakeVp8 (d : ByteArray) : Except String WebP.RGBAImage :=
  if d.size = 2 + 4 * (byte d 0 * byte d 1) then .ok ⟨byte d 0, byte d 1, d.extract 2 d.size⟩ else .error "fake"
def rgbaFields (r : Except String WebP.RGBAImage) : Except String (Nat × Nat × ByteArray) := r.map fun i => (i.width, i.height, i.data)
def layoutOf (d : ByteArray) : Layout := match WebP.Container.demux d with
  | .ok l => l | .error _ => .still none none ⟨0, 0, 0⟩
def framesOf (d : ByteArray) : List FrameInfo := match WebP.Container.demux d with
  | .ok (.animated _ _ _ fs) => fs | _ => []
def SC : Components := specComponents fakeVp8
def mkc (t o s : Nat) : Chunk := ⟨t, o, s⟩
def tags : List Nat := [RIFF, WEBP, VP8, VP8L, VP8X, ANIM, ANMF, ALPH, ICCP, EXIF, XMP, 0, 0x64636261]
def f_lossless : ByteArray := ⟨#[82, 73, 70, 70, 42, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 76, 18, 0, 0, 0, 47, 1, 64, 0, 16, 197, 65, 32, 15, 1, 120, 24, 208, 255, 253, 7, 222, 33, 97, 98, 99, 100, 3, 0, 0, 0, 120, 121, 122, 0, 1, 2]⟩
def f_lossy : ByteArray := ⟨#[82, 73, 70, 70, 22, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 32, 10, 0, 0, 0, 2, 1, 1, 2, 3, 255, 4, 5, 6, 255]⟩
def f_still_alpha : ByteArray := ⟨#[82, 73, 70, 70, 132, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 88, 10, 0, 0, 0, 16, 0, 0, 0, 2, 0, 0, 2, 0, 0, 73, 67, 67, 80, 3, 0, 0, 0, 105, 99, 99, 0, 65, 78, 73, 77, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0, 69, 88, 73, 70, 2, 0, 0, 0, 101, 120, 65, 76, 80, 72, 10, 0, 0, 0, 4, 250, 10, 3, 255, 128, 7, 100, 200, 90, 86, 80, 56, 32, 38, 0, 0, 0, 3, 3, 7, 36, 65, 94, 123, 152, 181, 210, 239, 12, 41, 70, 99, 128, 157, 186, 215, 244, 17, 46, 75, 104, 133, 162, 191, 220, 249, 22, 51, 80, 109, 138, 167, 196, 225, 254, 88, 77, 80, 32, 1, 0, 0, 0, 120, 0]⟩
def f_still_lossless : ByteArray := ⟨#[82, 73, 70, 70, 58, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 88, 10, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 65, 76, 80, 72, 1, 0, 0, 0, 7, 0, 86, 80, 56, 76, 18, 0, 0, 0, 47, 1, 64, 0, 16, 197, 65, 32, 15, 1, 120, 24, 208, 255, 253, 7, 222, 33]⟩
def f_anim : ByteArray := ⟨#[82, 73, 70, 70, 252, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 88, 10, 0, 0, 0, 18, 0, 0, 0, 1, 0, 0, 1, 0, 0, 73, 67, 67, 80, 1, 0, 0, 0, 97, 0, 73, 67, 67, 80, 2, 0, 0, 0, 98, 99, 65, 78, 73, 77, 6, 0, 0, 0, 68, 51, 34, 17, 3, 0, 65, 78, 77, 70, 60, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 100, 0, 0, 1, 86, 80, 56, 76, 36, 0, 0, 0, 47, 1, 64, 0, 0, 16, 16, 34, 198, 246, 255, 66, 55, 4, 132, 136, 255, 203, 122, 149, 128, 16, 177, 169, 255, 223, 18, 16, 34, 166, 247, 188, 168, 250, 135, 42, 117, 110, 107, 110, 5, 0, 0, 0, 49, 50, 51, 52, 53, 0, 65, 78, 77, 70, 56, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 50, 0, 0, 0, 122, 122, 122, 122, 1, 0, 0, 0, 113, 0, 65, 76, 80, 72, 3, 0, 0, 0, 0, 128, 255, 0, 86, 80, 56, 32, 10, 0, 0, 0, 1, 2, 200, 100, 50, 255, 10, 20, 30, 255, 65, 78, 77, 70, 42, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 112, 17, 1, 2, 86, 80, 56, 76, 17, 0, 0, 0, 47, 1, 0, 0, 0, 184, 72, 213, 35, 136, 62, 99, 118, 32, 224, 128, 7, 0]⟩
def f_canvas_mismatch : ByteArray := ⟨#[82, 73, 70, 70, 48, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 88, 10, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 3, 0, 0, 86, 80, 56, 76, 18, 0, 0, 0, 47, 1, 64, 0, 16, 197, 65, 32, 15, 1, 120, 24, 208, 255, 253, 7, 222, 33]⟩
def f_frame_mismatch : ByteArray := ⟨#[82, 73, 70, 70, 84, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 88, 10, 0, 0, 0, 2, 0, 0, 0, 1, 0, 0, 1, 0, 0, 65, 78, 73, 77, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0, 65, 78, 77, 70, 40, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 86, 80, 56, 76, 15, 0, 0, 0, 47, 0, 64, 0, 0, 184, 64, 193, 18, 124, 192, 96, 254, 3, 15, 0]⟩
def f_lossless_opaque : ByteArray := ⟨#[82, 73, 70, 70, 30, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 76, 17, 0, 0, 0, 47, 1, 0, 0, 0, 184, 72, 213, 35, 136, 62, 99, 118, 32, 224, 128, 7, 0]⟩
def f_bad_magic : ByteArray := ⟨#[82, 73, 70, 88, 30, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 76, 18, 0, 0, 0, 47, 1, 64, 0, 16, 197, 65, 32, 15, 1, 120, 24, 208, 255, 253, 7, 222, 33]⟩
def f_two_bitstreams : ByteArray := ⟨#[82, 73, 70, 70, 44, 0, 0, 0, 87, 69, 66, 80, 86, 80, 56, 76, 18, 0, 0, 0, 47, 1, 64, 0, 16, 197, 65, 32, 15, 1, 120, 24, 208, 255, 253, 7, 222, 33, 86, 80, 56, 32, 6, 0, 0, 0, 1, 1, 1, 2, 3, 255]⟩

def main : IO Unit := do
  out "argb_to_rgba_values" ([argbToRGBA #[0x80112233, 0xff000000, 0x01020304], argbToRGBA #[]])
  out "set_alpha_values" ([setAlpha ⟨#[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]⟩ ⟨#[100, 200, 250]⟩, setAlpha ⟨#[1, 2, 3, 4, 5, 6, 7, 8]⟩ ⟨#[100]⟩, setAlpha ⟨#[]⟩ ⟨#[1]⟩])
  out "payload_values" ([payload f_lossy (mkc 0 20 10), payload f_lossy (mkc 0 26 100), payload f_lossy (mkc 0 100 4), payload f_lossy (mkc 0 3 0)])
  out "decode_image_vp8l" (rgbaFields (decodeImage SC f_lossless none (mkc 1278758998 20 18)))
  out "decode_image_vp8l_alph" (rgbaFields (decodeImage SC f_lossless (some (mkc 1684234849 46 3)) (mkc 1278758998 20 18)))
  out "decode_image_vp8" (rgbaFields (decodeImage SC f_still_alpha none (mkc 540561494 92 38)))
  out "decode_image_vp8_alph" (rgbaFields (decodeImage SC f_still_alpha (some (mkc 1213221953 74 10)) (mkc 540561494 92 38)))
  out "decode_image_vp8_bad_alph" (rgbaFields (decodeImage SC f_still_alpha (some (mkc 1480085590 20 10)) (mkc 540561494 92 38)))
  out "decode_image_bad_vp8" (rgbaFields (decodeImage SC f_still_alpha none (mkc 1480085590 20 10)))
  out "decode_image_bad_vp8l" (rgbaFields (decodeImage SC f_still_alpha none (mkc 1278758998 20 10)))
  out "is_lossy_frame_values" ((framesOf f_anim).map isLossyFrame)
  out "decode_frames_f_anim" ((decodeFrames SC f_anim (framesOf f_anim)).map fun l => l.map fun (f, b) => (f.duration, b))
  out "decode_frames_none" ((decodeFrames SC f_anim []).map fun l => l.map fun (f, b) => (f.duration, b))
  out "decode_frames_mismatch" ((decodeFrames SC f_frame_mismatch (framesOf f_frame_mismatch)).map fun l => l.map fun (f, b) => (f.duration, b))
  out "decode_layout_f_lossless" (decodeLayout SC f_lossless (layoutOf f_lossless))
  out "decode_layout_f_lossy" (decodeLayout SC f_lossy (layoutOf f_lossy))
  out "decode_layout_f_still_alpha" (decodeLayout SC f_still_alpha (layoutOf f_still_alpha))
  out "decode_layout_f_still_lossless" (decodeLayout SC f_still_lossless (layoutOf f_still_lossless))
  out "decode_layout_f_anim" (decodeLayout SC f_anim (layoutOf f_anim))
  out "decode_layout_f_canvas_mismatch" (decodeLayout SC f_canvas_mismatch (layoutOf f_canvas_mismatch))
  out "decode_layout_f_frame_mismatch" (decodeLayout SC f_frame_mismatch (layoutOf f_frame_mismatch))
  out "decode_layout_f_lossless_opaque" (decodeLayout SC f_lossless_opaque (layoutOf f_lossless_opaque))
  out "decode_layout_other_file" (decodeLayout SC f_lossy (layoutOf f_lossless))
