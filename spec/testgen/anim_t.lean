import WebP.Spec.Anim
open WebP.Spec WebP.Spec.Anim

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

def frame (x y w h dur : Nat) (blend dispose : Bool) : FrameInfo := ⟨x, y, w, h, dur, blend, dispose, none, ⟨0, 0, 0⟩⟩
def alphas : List Nat := [0, 1, 127, 128, 254, 255]
def canvas42 : ByteArray := ⟨#[255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 128, 250, 251, 252, 253, 9, 9, 9, 0, 200, 100, 50, 128, 10, 20, 30, 64, 255, 0, 0, 255]⟩
def img22 : ByteArray := ⟨#[200, 100, 50, 128, 9, 9, 9, 0, 0, 255, 0, 255, 10, 20, 30, 64]⟩
def img21 : ByteArray := ⟨#[10, 20, 30, 64, 0, 0, 255, 128]⟩
def img12 : ByteArray := ⟨#[200, 100, 50, 128, 255, 0, 0, 255]⟩

def main : IO Unit := do
  out "round_div_values" ([roundDiv 0 255, roundDiv 127 255, roundDiv 128 255, roundDiv 7 2, roundDiv 5 2, roundDiv 9 0, roundDiv 65025 255])
  out "blend_alpha_grid" ((List.range 36).map fun p => blendAlpha (alphas.getD (p % 6) 0) (alphas.getD (p / 6) 0))
  out "blend_color_values" (([(255, 255, 0, 0), (255, 0, 100, 255), (200, 128, 100, 255), (200, 128, 100, 128), (17, 1, 250, 1), (0, 0, 0, 0), (90, 0, 77, 0), (255, 254, 255, 254), (1, 127, 254, 3), (100, 255, 200, 255), (13, 64, 240, 200)] : List (Nat × Nat × Nat × Nat)).map fun (a, b, c, d) => blendColor a b c d)
  out "in_rect_grid" ((List.range 20).map fun p => inRect (frame 2 1 2 2 0 true false) (p % 5) (p / 5))
  out "render_frame_blend" (renderFrame 4 canvas42 (frame 2 0 2 2 0 true false) img22)
  out "render_frame_no_blend" (renderFrame 4 canvas42 (frame 2 0 2 2 0 false false) img22)
  out "render_frame_blend_left" (renderFrame 4 canvas42 (frame 0 1 2 1 0 true true) img21)
  out "render_frame_short_image" (renderFrame 4 canvas42 (frame 0 0 2 2 0 false false) img21)
  out "render_frame_outside" (renderFrame 4 canvas42 (frame 4 0 2 2 0 false false) img22)
  out "dispose_frame_values" ([disposeFrame 4 canvas42 (frame 2 0 2 2 0 true true), disposeFrame 4 canvas42 (frame 0 1 1 1 0 true false), disposeFrame 4 canvas42 (frame 0 0 4 2 0 true true)])
  out "compose_two_frames" (compose 2 2 [(frame 0 0 2 2 100 true false, img22), (frame 0 0 1 2 50 true false, img12)])
  out "compose_dispose" (compose 2 2 [(frame 0 0 2 2 100 true true, img22), (frame 0 0 1 2 50 true false, img12), (frame 0 0 2 1 50 false true, img21), (frame 0 0 2 2 1 true false, img22)])
  out "compose_4x2" (compose 4 2 [(frame 2 0 2 2 7 false true, img22), (frame 0 0 2 1 7 true false, img21)])
  out "compose_none" (compose 2 2 [])
  out "compose_go_from" (compose.go 4 canvas42 (some (frame 0 0 2 1 0 true true)) [(frame 2 0 2 2 7 true false, img22)])
