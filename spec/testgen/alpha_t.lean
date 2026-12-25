import WebP.Spec.Alpha
import WebP.Spec.Lossless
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
def tbl : ByteArray := ⟨#[200, 13, 255, 0, 77, 128, 91, 254, 1, 60, 199, 33]⟩
def raw9 : ByteArray := ⟨#[250, 10, 3, 255, 128, 7, 100, 200, 90]⟩
def raw8 : ByteArray := ⟨#[5, 250, 250, 250, 1, 2, 3, 255]⟩
def raw_f0 : ByteArray := ⟨#[0, 250, 10, 3, 255, 128, 7, 100, 200, 90]⟩
def raw_f1 : ByteArray := ⟨#[4, 250, 10, 3, 255, 128, 7, 100, 200, 90]⟩
def raw_f2 : ByteArray := ⟨#[8, 250, 10, 3, 255, 128, 7, 100, 200, 90]⟩
def raw_f3 : ByteArray := ⟨#[12, 250, 10, 3, 255, 128, 7, 100, 200, 90]⟩
def raw_rsv : ByteArray := ⟨#[248, 250, 10, 3, 255, 128, 7, 100, 200, 90]⟩
def comp2 : ByteArray := ⟨#[2, 250, 10, 3, 255, 128, 7, 100, 200, 90]⟩
def comp3 : ByteArray := ⟨#[3, 250, 10, 3, 255, 128, 7, 100, 200, 90]⟩
def ll_f0 : ByteArray := ⟨#[1, 32, 155, 32, 65, 163, 255, 255, 109, 233, 13, 128, 32, 252, 87, 3, 4, 225, 191, 26, 32, 136, 255, 106, 0, 65, 200, 233, 54, 204, 1]⟩
def ll_f1 : ByteArray := ⟨#[5, 32, 155, 32, 65, 163, 255, 255, 109, 233, 13, 128, 32, 252, 87, 3, 4, 225, 191, 26, 32, 136, 255, 106, 0, 65, 200, 233, 54, 204, 1]⟩
def ll_f3 : ByteArray := ⟨#[13, 32, 155, 32, 65, 163, 255, 255, 109, 233, 13, 128, 32, 252, 87, 3, 4, 225, 191, 26, 32, 136, 255, 106, 0, 65, 200, 233, 54, 204, 1]⟩
def ll_cut : ByteArray := ⟨#[5, 32, 155, 32, 65, 163]⟩
def c_m0_none : ByteArray := ⟨#[0, 0, 37, 74, 111, 153, 190, 227, 8, 50, 87, 124, 161, 203, 240, 21, 58]⟩
def c_hgrad_none : ByteArray := ⟨#[1, 63, 32, 16, 72, 36, 130, 216, 159, 113, 136, 136, 200, 28, 132, 217, 70, 10, 99, 25, 203, 88, 206, 255, 123, 6, 17, 253, 15, 108, 31]⟩
def c_hgrad_best : ByteArray := ⟨#[9, 23, 48, 20, 17, 17, 134, 64, 32, 133, 73, 126, 68, 255, 227, 0, 0]⟩
def c_vgrad_none : ByteArray := ⟨#[1, 31, 112, 5, 143, 136, 8, 135, 64, 128, 48, 105, 210, 164, 141, 136, 254, 7, 104, 61]⟩
def c_diag_none : ByteArray := ⟨#[1, 185, 10, 68, 244, 63, 64, 164, 109, 51, 54, 43, 243, 111, 241, 232, 14, 34, 38, 32, 153, 233, 4]⟩

def main : IO Unit := do
  out "clip_values" (([0, 255, 256, -1, 300, -300, 128] : List Int).map Alpha.clip)
  out "predictor_method0" ((List.range 12).map (Alpha.predictor 0 4 (fun j => tbl.data.getD j 0 |>.toNat)))
  out "predictor_method1" ((List.range 12).map (Alpha.predictor 1 4 (fun j => tbl.data.getD j 0 |>.toNat)))
  out "predictor_method2" ((List.range 12).map (Alpha.predictor 2 4 (fun j => tbl.data.getD j 0 |>.toNat)))
  out "predictor_method3" ((List.range 12).map (Alpha.predictor 3 4 (fun j => tbl.data.getD j 0 |>.toNat)))
  out "predictor_method4" ((List.range 12).map (Alpha.predictor 4 4 (fun j => tbl.data.getD j 0 |>.toNat)))
  out "predictor_width_1" ((List.range 5).map (Alpha.predictor 3 1 (fun j => tbl.data.getD j 0 |>.toNat)))
  out "predictor_width_0" ((List.range 5).map (Alpha.predictor 1 0 (fun j => tbl.data.getD j 0 |>.toNat)))
  out "value_method0" ((List.range 10).map (Alpha.value 0 3 raw9))
  out "value_method1" ((List.range 10).map (Alpha.value 1 3 raw9))
  out "value_method2" ((List.range 10).map (Alpha.value 2 3 raw9))
  out "value_method3" ((List.range 10).map (Alpha.value 3 3 raw9))
  out "unfilter_method0" (Alpha.unfilter 0 3 3 raw9)
  out "unfilter_method1" (Alpha.unfilter 1 3 3 raw9)
  out "unfilter_method2" (Alpha.unfilter 2 3 3 raw9)
  out "unfilter_method3" (Alpha.unfilter 3 3 3 raw9)
  out "unfilter_4x2" (Alpha.unfilter 3 4 2 raw8)
  out "unfilter_2x4" (Alpha.unfilter 3 2 4 raw8)
  out "unfilter_short" (Alpha.unfilter 1 3 4 raw9)
  out "unfilter_empty" ([Alpha.unfilter 2 0 5 raw9, Alpha.unfilter 2 5 0 raw9, Alpha.unfilter 2 2 2 ⟨#[]⟩])
  out "decode_with_raw_filter0" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream raw_f0 3 3)
  out "decode_with_raw_filter1" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream raw_f1 3 3)
  out "decode_with_raw_filter2" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream raw_f2 3 3)
  out "decode_with_raw_filter3" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream raw_f3 3 3)
  out "decode_with_reserved_bits" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream raw_rsv 3 3)
  out "decode_with_raw_wrong_size" ([Alpha.decodeWith Alpha.unfilter VP8L.decodeStream raw_f1 3 2, Alpha.decodeWith Alpha.unfilter VP8L.decodeStream raw_f1 5 2])
  out "decode_with_empty" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream ⟨#[]⟩ 1 1)
  out "decode_with_bad_compression" ([Alpha.decodeWith Alpha.unfilter VP8L.decodeStream comp2 3 3, Alpha.decodeWith Alpha.unfilter VP8L.decodeStream comp3 3 3])
  out "decode_with_lossless_filter0" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream ll_f0 4 2)
  out "decode_with_lossless_filter1" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream ll_f1 4 2)
  out "decode_with_lossless_filter3" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream ll_f3 4 2)
  out "decode_with_lossless_wrong_size" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream ll_f1 4 3)
  out "decode_with_lossless_cut" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream ll_cut 4 2)
  out "decode_with_other_functions" (Alpha.decodeWith (fun m w h raw => ⟨#[m.toUInt8, w.toUInt8, h.toUInt8, raw.size.toUInt8]⟩) (fun d _ _ => .ok #[0x1234, d.size.toUInt32]) ⟨#[0x0d, 7, 8]⟩ 5 6)
  out "decode_with_c_m0_none" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream c_m0_none 4 4)
  out "decode_with_c_hgrad_none" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream c_hgrad_none 8 8)
  out "decode_with_c_hgrad_best" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream c_hgrad_best 8 8)
  out "decode_with_c_vgrad_none" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream c_vgrad_none 8 4)
  out "decode_with_c_diag_none" (Alpha.decodeWith Alpha.unfilter VP8L.decodeStream c_diag_none 6 6)
