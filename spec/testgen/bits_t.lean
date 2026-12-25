import WebP.Spec.Bits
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
def bs : ByteArray := ⟨#[47, 1, 181, 28, 110, 255, 128]⟩

def main : IO Unit := do
  out "byte_values" ((List.range 9).map (byte bs))
  out "le_values" ([le bs 0 0, le bs 0 1, le bs 1 2, le bs 2 3, le bs 3 4, le bs 5 4, le bs 9 4, le bs 0 7])
  out "u16_values" ((List.range 8).map (u16 bs))
  out "u24_values" ((List.range 8).map (u24 bs))
  out "u32_values" ((List.range 8).map (u32 bs))
  out "fourcc_values" ([fourcc 'a' 'b' 'c' 'd', fourcc 'R' 'I' 'F' 'F', fourcc (Char.ofNat 0) (Char.ofNat 0) (Char.ofNat 0) (Char.ofNat 1), fourcc (Char.ofNat 255) (Char.ofNat 255) (Char.ofNat 255) (Char.ofNat 255)])
  out "fourcc_constants" ([RIFF, WEBP, VP8, VP8L, VP8X, ANIM, ANMF, ALPH, ICCP, EXIF, XMP])
  out "bit_values" ((List.range 60).map (bit bs))
  out "read_bits_val_values" ([readBitsVal bs 0 8, readBitsVal bs 0 0, readBitsVal bs 3 14, readBitsVal bs 16 32, readBitsVal bs 50 10, readBitsVal bs 7 1, readBitsVal bs 100 5])
  out "read_bits_values" ([readBits bs 0 8, readBits bs 3 14, readBits bs 24 32, readBits bs 25 32, readBits bs 56 0, readBits bs 56 1, readBits bs 57 0, readBits ⟨#[]⟩ 0 0])
