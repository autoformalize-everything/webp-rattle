import WebP.Spec.Lossless
open WebP.Spec WebP.Spec.VP8L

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

def px8 : Array UInt32 := #[2164227841, 318669055, 4278850760, 0, 4294967295, 2139128194, 16909060, 3362004490]
def px16 : Array UInt32 := #[1401181143, 3816266512, 2950288811, 3098215336, 4260046087, 2140813768, 1035485675, 944061808, 1866542167, 3802926752, 2458248267, 2127474008, 2810603975, 212670872, 2923609291, 2353484640]
def px12 : Array UInt32 := #[1401181143, 3816266512, 2950288811, 3098215336, 4260046087, 2140813768, 1035485675, 944061808, 1866542167, 3802926752, 2458248267, 2127474008]
def channels (p : UInt32) : List UInt32 := [chA p, chR p, chG p, chB p]
def codeOrFail (r : Except String Code) : Code := match r with
  | .ok c => c | .error _ => ⟨fun _ => .error ""⟩
def codeProbe (r : Except String (Code × Nat)) (ps : List Nat) :
    Except String (List (Except String (Nat × Nat)) × Nat) :=
  r.map fun (c, p) => (ps.map c.decode, p)
def groupProbe (g : Group) (p : Nat) : List (Except String (Nat × Nat)) :=
  [g.green.decode p, g.red.decode p, g.blue.decode p, g.alpha.decode p, g.dist.decode p]
def groupsProbe (r : Except String (Array Group × Nat)) (p : Nat) :
    Except String (List (List (Except String (Nat × Nat))) × Nat) :=
  r.map fun (gs, q) => (gs.toList.map (groupProbe · p), q)
def imageFields (r : Except String Image) : Except String (Nat × Nat × Bool × Array UInt32) :=
  r.map fun i => (i.width, i.height, i.alphaHint, i.pixels)
def fTransform (t : Transform) : String := match t with
  | .predictor w bits sub => s!"predictor {w} {bits} {A.f sub}"
  | .color w bits sub => s!"color {w} {bits} {A.f sub}"
  | .subtractGreen => "subtract_green"
  | .colorIndexing w bits pal => s!"color_indexing {w} {bits} {A.f pal}"
instance : A Transform := ⟨fTransform, fTransform⟩
def sub16 : Array UInt32 := Array.ofFn (n := 16) fun i => (i.val.toUInt32 <<< 8) ||| 0xab0000cd
def sub4 : Array UInt32 := #[0xff000b00, 0x00000c11, 0x12340d56, 0xffff05ff]
def cte4 : Array UInt32 := #[0xff20f00d, 0x007f8081, 0x12ff01fe, 0x00000000]
def pal3 : Array UInt32 := #[0xff102030, 0x00f0e0d0, 0x80808080]
def bits4 : ByteArray := ⟨#[181, 28, 110, 167]⟩
def clLens : Array Nat := #[2, 0, 0, 2, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 3, 3]
def rcl1 : ByteArray := ⟨#[166, 49, 61, 96, 7]⟩
def rcl2 : ByteArray := ⟨#[197, 14]⟩
def rpc_simple_1bit_d : ByteArray := ⟨#[89, 90]⟩
def rpc_simple_8bit_d : ByteArray := ⟨#[69, 46, 45]⟩
def rpc_simple_two_d : ByteArray := ⟨#[63, 64, 46, 45]⟩
def rpc_simple_dropped_d : ByteArray := ⟨#[63, 64, 46, 45]⟩
def rpc_simple_none_d : ByteArray := ⟨#[69, 46, 45]⟩
def rpc_normal_d : ByteArray := ⟨#[106, 3, 164, 97, 208, 173, 252, 144, 53, 58, 92, 11]⟩
def rpc_normal_max_d : ByteArray := ⟨#[106, 3, 164, 97, 115, 232, 86, 126, 200, 26, 29, 174, 5]⟩
def rpc_max_too_large_d : ByteArray := ⟨#[0, 72, 254, 255, 31]⟩
def rpc_cl_incomplete_d : ByteArray := ⟨#[0, 136, 252, 255, 3]⟩
def rpc_short_d : ByteArray := ⟨#[0]⟩
def groups_d : ByteArray := ⟨#[31, 72, 200, 35, 39, 247, 127, 2, 128, 36, 249, 255, 191, 8, 70, 11, 110, 112, 208, 147, 22]⟩
def s_1x1 : ByteArray := ⟨#[47, 0, 0, 0, 16, 40, 77, 37, 106, 85, 192, 0]⟩
def s_2x2_sg : ByteArray := ⟨#[47, 1, 64, 0, 0, 197, 65, 32, 15, 1, 120, 24, 208, 255, 253, 7, 222, 33]⟩
def s_4x4_pred : ByteArray := ⟨#[47, 3, 192, 0, 16, 129, 46, 68, 244, 63, 64, 32, 32, 26, 188, 98, 146, 73, 38, 53, 41, 2, 1, 209, 224, 5, 147, 76, 50, 169, 73, 17, 8, 136, 6, 47, 153, 100, 146, 73, 77, 74, 64, 136, 98, 211, 123, 30, 64, 16, 114, 128, 171, 254, 95, 245, 127, 245, 255, 171, 111, 163, 190, 13, 240, 54, 192, 85, 192]⟩
def s_4x4_color : ByteArray := ⟨#[47, 3, 192, 0, 0, 131, 194, 23, 164, 13, 253, 15, 16, 8, 136, 92, 49, 201, 36, 147, 154, 212, 44, 2, 1, 145, 11, 38, 153, 100, 82, 147, 154, 68, 32, 32, 114, 201, 36, 147, 76, 106, 82, 19, 4, 132, 136, 233, 61, 15, 32, 8, 57, 192, 219, 168, 255, 191, 74, 253, 255, 85, 192, 219, 84, 1, 111, 163, 254, 255, 109, 0]⟩
def s_5x2_pal2 : ByteArray := ⟨#[47, 4, 64, 0, 0, 15, 112, 16, 240, 67, 192, 31, 6, 122, 254, 3, 15, 215, 168, 141, 232, 127, 4]⟩
def s_5x2_pal3_sg : ByteArray := ⟨#[47, 4, 64, 0, 0, 23, 32, 32, 68, 174, 152, 218, 212, 102, 9, 8, 145, 11, 38, 55, 185, 9, 2, 66, 228, 146, 137, 77, 108, 146, 128, 16, 49, 189, 231, 5, 254, 85, 21, 2, 10, 68, 221, 232, 255, 179, 70, 69, 244, 63, 54, 0]⟩
def s_3x2_pal5 : ByteArray := ⟨#[47, 2, 64, 0, 0, 39, 64, 32, 32, 194, 19, 83, 155, 218, 44, 2, 1, 17, 30, 152, 220, 228, 38, 16, 8, 136, 240, 200, 196, 38, 54, 137, 64, 64, 132, 229, 122, 94, 84, 255, 207, 182, 169, 2, 65, 64, 129, 136, 142, 244, 160, 255, 75, 35, 250, 31, 57]⟩
def s_2x2_pal17 : ByteArray := ⟨#[47, 1, 64, 0, 0, 135, 48, 32, 3, 65, 32, 65, 34, 8, 65, 208, 152, 254, 175, 235, 127, 124, 36, 148, 1, 18, 202, 0, 9, 101, 128, 16, 18, 16, 170, 38, 248, 191, 59, 162, 255, 17, 11]⟩
def s_4x4_cache : ByteArray := ⟨#[47, 3, 192, 0, 0, 14, 3, 9, 144, 92, 113, 146, 147, 156, 228, 69, 237, 68, 4, 129, 64, 128, 88, 144, 36, 73, 146, 84, 129, 0, 177, 36, 73, 146, 36, 105, 2, 66, 196, 244, 158, 39, 32, 68, 52, 160, 31, 128, 169, 175, 170, 250, 41, 111, 191, 3]⟩
def s_8x1_meta : ByteArray := ⟨#[47, 7, 0, 0, 0, 132, 9, 136, 136, 232, 80, 176, 7, 2, 61, 24, 240, 252, 135, 128, 16, 185, 98, 82, 147, 250, 191, 64, 72, 144, 92, 96, 146, 147, 252, 159, 4, 132, 200, 37, 147, 154, 212, 228, 3, 254, 7, 86, 241, 119, 135, 7]⟩
def s_4x4_three : ByteArray := ⟨#[47, 3, 192, 0, 0, 129, 54, 68, 244, 63, 6, 5, 236, 95, 3, 251, 31, 53, 16, 8, 136, 92, 49, 201, 164, 38, 53, 169, 49, 173, 32, 16, 16, 185, 96, 146, 73, 38, 53, 169, 73, 4, 2, 34, 151, 76, 50, 201, 164, 38, 53, 65, 64, 136, 152, 222, 243, 42, 0, 156, 106, 255, 234, 251, 87, 255, 84, 251, 87, 239, 6]⟩
def e_transform_twice : ByteArray := ⟨#[47, 1, 64, 0, 0, 45, 34, 50, 2]⟩
def e_signature : ByteArray := ⟨#[46, 0, 0, 0, 0, 136, 200, 8]⟩
def e_version : ByteArray := ⟨#[47, 0, 0, 0, 32, 136, 200, 8]⟩
def e_cache_bits_0 : ByteArray := ⟨#[47, 0, 0, 0, 0, 130, 136, 140, 0]⟩
def e_cache_bits_12 : ByteArray := ⟨#[47, 0, 0, 0, 0, 178, 136, 140, 0]⟩
def e_copy_before_start : ByteArray := ⟨#[47, 1, 0, 0, 0, 0, 8, 226, 63, 219, 69, 68, 36]⟩
def e_copy_past_end : ByteArray := ⟨#[47, 1, 0, 0, 0, 0, 8, 194, 255, 181, 139, 104, 65, 164]⟩
def e_truncated : ByteArray := ⟨#[47, 3, 192, 0, 16, 129, 46, 68, 244, 63, 64, 32, 32, 26, 188, 98, 146, 73, 38, 53, 41, 2, 1, 209, 224, 5, 147, 76, 50, 169, 73, 17, 8, 136]⟩
def s_4x4_pred_tail : ByteArray := ⟨#[129, 46, 68, 244, 63, 64, 32, 32, 26, 188, 98, 146, 73, 38, 53, 41, 2, 1, 209, 224, 5, 147, 76, 50, 169, 73, 17, 8, 136, 6, 47, 153, 100, 146, 73, 77, 74, 64, 136, 98, 211, 123, 30, 64, 16, 114, 128, 171, 254, 95, 245, 127, 245, 255, 171, 111, 163, 190, 13, 240, 54, 192, 85, 192]⟩
def data_2x2 : ByteArray := ⟨#[14, 2, 117, 8, 160, 195, 128, 245, 63, 240, 3]⟩
def c_1x1_z0 : ByteArray := ⟨#[47, 0, 0, 0, 16, 7, 80, 154, 74, 212, 170, 128, 129, 136, 232, 127, 0]⟩
def c_1x1_z9 : ByteArray := ⟨#[47, 0, 0, 0, 16, 40, 77, 37, 106, 85, 192, 0]⟩
def c_2x2_z0 : ByteArray := ⟨#[47, 1, 64, 0, 16, 31, 32, 16, 72, 218, 31, 122, 141, 249, 23, 16, 20, 249, 63, 154, 128, 160, 232, 57, 211, 3, 248, 85, 193, 46, 68, 244, 63, 2]⟩
def c_2x2_z3 : ByteArray := ⟨#[47, 1, 64, 0, 16, 31, 32, 16, 72, 218, 31, 122, 13, 1, 65, 145, 255, 163, 205, 191, 128, 160, 232, 186, 229, 2, 230, 70, 131, 130, 180, 13, 88, 212, 221, 136, 254, 199, 3]⟩
def c_2x2_z6 : ByteArray := ⟨#[47, 1, 64, 0, 16, 31, 32, 16, 72, 218, 31, 122, 13, 1, 65, 145, 255, 163, 205, 191, 128, 160, 232, 186, 229, 2, 230, 70, 203, 69, 68, 255, 3, 55, 232, 143, 136, 16]⟩
def c_2x2_z9 : ByteArray := ⟨#[47, 1, 64, 0, 16, 152, 255, 249, 159, 127, 1, 65, 97, 186, 231, 133, 4, 71]⟩
def c_2x2_z9exact : ByteArray := ⟨#[47, 1, 64, 0, 16, 16, 8, 36, 65, 236, 175, 186, 134, 144, 32, 33, 251, 255, 175, 2, 129, 36, 146, 253, 45, 23, 16, 20, 166, 123, 94, 152, 193, 87, 1]⟩
def c_2x2_z0exact : ByteArray := ⟨#[47, 1, 64, 0, 16, 31, 32, 16, 65, 218, 97, 127, 194, 29, 214, 16, 18, 16, 178, 255, 91, 85, 2, 1, 130, 17, 255, 91, 78, 4, 4, 69, 207, 153, 30, 154, 250, 49, 6, 118, 33, 162, 255, 17]⟩
def c_4x4_gradient_z0 : ByteArray := ⟨#[47, 3, 192, 0, 0, 127, 240, 251, 255, 129, 80, 24, 73, 146, 25, 187, 123, 219, 198, 252, 71, 80, 36, 37, 167, 164, 166, 165, 103, 100, 102, 101, 231, 228, 230, 229, 7, 130, 0, 136, 5, 45, 90, 180, 104, 209, 162, 69, 139, 142, 136, 254, 7, 40, 167, 59]⟩
def c_4x4_gradient_z6 : ByteArray := ⟨#[47, 3, 192, 0, 0, 127, 240, 251, 255, 129, 80, 24, 73, 146, 25, 187, 123, 219, 198, 252, 71, 80, 36, 37, 167, 164, 166, 165, 103, 100, 102, 101, 231, 228, 230, 229, 151, 171, 64, 68, 255, 3, 2, 1, 98, 65, 131, 22, 255, 85, 34, 34, 34, 177, 1]⟩
def c_4x4_gradient_z9 : ByteArray := ⟨#[47, 3, 192, 0, 0, 185, 50, 68, 244, 63, 20, 102, 218, 182, 25, 127, 140, 225, 209, 115, 64, 44, 16, 72, 241, 8, 33, 173, 168, 145, 20, 54, 120, 133, 246, 68, 10, 82, 136, 248, 48, 28, 79, 246, 94, 67, 31, 250, 1]⟩
def c_4x4_noise_z0 : ByteArray := ⟨#[47, 3, 192, 0, 16, 127, 160, 168, 109, 27, 56, 246, 48, 156, 238, 130, 51, 69, 109, 27, 49, 143, 174, 227, 178, 248, 227, 58, 4, 138, 218, 182, 129, 30, 134, 211, 93, 244, 199, 206, 76, 219, 182, 185, 195, 64, 10, 160, 221, 226, 255, 3, 0, 138, 116, 10, 0, 233, 43, 0, 204, 205, 3, 192, 117, 10, 0, 32, 18, 128, 136, 182, 216, 228, 147, 15, 182, 184, 96, 139, 45, 17, 253, 143, 158, 114, 6]⟩
def c_4x4_noise_z3 : ByteArray := ⟨#[47, 3, 192, 0, 16, 127, 160, 160, 109, 27, 6, 107, 25, 239, 194, 49, 15, 5, 109, 27, 57, 199, 31, 222, 226, 114, 63, 44, 41, 104, 219, 134, 225, 79, 171, 8, 118, 225, 88, 82, 208, 182, 13, 67, 167, 252, 145, 236, 194, 177, 20, 137, 196, 2, 240, 243, 5, 80, 243, 15, 48, 57, 3, 240, 83, 15, 0, 130, 0, 136, 15, 45, 22, 180, 208, 226, 197, 147, 164, 136, 254, 71, 132, 175, 38]⟩
def c_4x4_noise_z9 : ByteArray := ⟨#[47, 3, 192, 0, 16, 185, 10, 68, 244, 63, 160, 160, 109, 27, 6, 107, 187, 199, 232, 211, 29, 8, 5, 109, 219, 48, 197, 218, 238, 48, 250, 100, 21, 180, 109, 195, 112, 109, 187, 141, 209, 103, 51, 100, 10, 218, 182, 97, 240, 148, 86, 187, 195, 232, 147, 173, 0, 240, 200, 186, 186, 207, 191, 186, 34, 131, 65, 36, 25, 100, 34, 131, 32, 51, 248, 1]⟩
def c_4x4_two_colors_z0 : ByteArray := ⟨#[47, 3, 192, 0, 0, 15, 112, 36, 228, 43, 152, 223, 163, 104, 254, 35, 13, 100, 210, 182, 161, 118, 123, 27, 209, 255, 120, 15]⟩
def c_4x4_two_colors_z9 : ByteArray := ⟨#[47, 3, 192, 0, 0, 6, 130, 108, 27, 133, 251, 19, 29, 177, 187, 2, 252, 61, 198, 250, 31, 187, 131, 42, 40]⟩
def c_4x4_alpha_z0 : ByteArray := ⟨#[47, 3, 192, 0, 16, 127, 96, 144, 109, 164, 227, 60, 176, 47, 208, 169, 61, 4, 65, 182, 205, 197, 6, 84, 177, 115, 14, 160, 129, 180, 109, 115, 131, 8, 217, 126, 130, 73, 154, 106, 59, 38, 147, 19, 44, 5, 88, 10, 189, 255, 15, 32, 8, 128, 56, 209, 160, 69, 139, 6, 79, 22, 60, 249, 136, 232, 127, 48, 131, 123, 1]⟩
def c_4x4_alpha_z3 : ByteArray := ⟨#[47, 3, 192, 0, 16, 127, 32, 16, 32, 252, 215, 82, 97, 97, 30, 6, 112, 74, 18, 248, 58, 32, 8, 128, 88, 208, 162, 69, 139, 22, 45, 90, 180, 232, 136, 232, 127, 128, 114, 186, 3]⟩
def c_4x4_alpha_z6 : ByteArray := ⟨#[47, 3, 192, 0, 16, 127, 32, 16, 32, 252, 215, 82, 97, 97, 30, 6, 112, 74, 18, 248, 58, 185, 10, 68, 244, 63, 32, 16, 32, 22, 52, 104, 241, 95, 37, 34, 34, 18, 27]⟩
def c_4x4_alpha_z9exact : ByteArray := ⟨#[47, 3, 192, 0, 16, 185, 140, 232, 127, 128, 48, 219, 200, 223, 107, 66, 37, 184, 223, 49, 8, 4, 82, 188, 65, 66, 15, 160, 64, 54, 89, 48, 55, 14, 56, 214, 0, 160, 125, 1]⟩
def c_4x4_alpha_z0exact : ByteArray := ⟨#[47, 3, 192, 0, 16, 127, 160, 16, 96, 34, 200, 51, 177, 1, 5, 86, 247, 64, 16, 100, 219, 76, 236, 64, 21, 59, 231, 0, 42, 104, 219, 0, 133, 7, 33, 164, 48, 105, 3, 166, 187, 175, 164, 0, 131, 61, 185, 167, 251, 79, 48, 8, 2, 32, 78, 52, 104, 209, 162, 193, 147, 5, 79, 62, 34, 250, 31, 204, 224, 94]⟩

def main : IO Unit := do
  out "channels_px8" (px8.toList.map channels)
  out "argb_values" ([argb 0x12 0x34 0x56 0x78, argb 0x180 0x1ff 0x100 0x7f, argb 0 0 0 0, argb 255 255 255 255])
  out "add_pixels_px8" (px8.map (addPixels 0x80ff7f01))
  out "sub_sample_size_values" ([subSampleSize 1 0, subSampleSize 5 2, subSampleSize 4 2, subSampleSize 17 3, subSampleSize 16384 9, subSampleSize 1 9])
  out "average2_px8" (px8.map (average2 0x80ff7f01))
  out "select_tl" (px8.map (select 0x80ff7f01 0x12fe80ff))
  out "select_t" (px8.map (fun t => select 0xff0a14c8 t 0x12fe80ff))
  out "clamp_values" (([0, 255, 256, 1000, -1, -301, 17] : List Int).map clamp)
  out "clamp_add_subtract_full_c" (px8.map (clampAddSubtractFull 0x80ff7f01 0x12fe80ff))
  out "clamp_add_subtract_full_b" (px8.map (fun b => clampAddSubtractFull 0xff0a14c8 b 0x80ff7f01))
  out "clamp_add_subtract_half_b" (px8.map (clampAddSubtractHalf 0x80ff7f01))
  out "clamp_add_subtract_half_a" (px8.map (fun a => clampAddSubtractHalf a 0x12fe80ff))
  out "predict_modes_1" ((List.range 17).map fun m => predict m 0x80ff7f01 0x12fe80ff 0xff0a14c8 0x7f808182)
  out "predict_modes_2" ((List.range 17).map fun m => predict m 0x01020304 0xc8641e0a 0xffffffff 0x12fe80ff)
  out "inverse_predictor_all_modes" (inversePredictor 4 4 0 sub16 px16)
  out "inverse_predictor_blocks" (inversePredictor 4 3 1 sub4 px12)
  out "to_int8_values" (([0, 1, 127, 128, 255, 200] : List UInt32).map toInt8)
  out "color_transform_delta_values" (([(0, 0), (255, 255), (128, 127), (127, 127), (128, 128), (3, 200), (200, 3), (31, 1), (1, 255), (32, 255)] : List (UInt32 × UInt32)).map fun (a, b) => colorTransformDelta a b)
  out "inverse_color_pixel_1" (px8.map (inverseColorPixel 0xff20f00d))
  out "inverse_color_pixel_2" (px8.map (inverseColorPixel 0x007f8081))
  out "inverse_color_blocks" (inverseColor 4 3 1 cte4 px12)
  out "add_green_pixel_px8" (px8.map addGreenPixel)
  out "inverse_subtract_green_px8" (inverseSubtractGreen px8)
  out "width_bits_values" ([0, 1, 2, 3, 4, 5, 16, 17, 256].map widthBits)
  out "inverse_color_indexing_bits3" (inverseColorIndexing 5 2 3 #[0xff102030, 0x00f0e0d0] #[0xff00b500, 0xff001a00])
  out "inverse_color_indexing_bits2" (inverseColorIndexing 5 2 2 pal3 #[0xff00e400, 0xff000200, 0xff001b00, 0xff000100])
  out "inverse_color_indexing_bits1" (inverseColorIndexing 3 2 1 pal3 #[0xff002100, 0xff000200, 0xff00f000, 0xff000100])
  out "inverse_color_indexing_bits0" (inverseColorIndexing 2 2 0 pal3 #[0xff000200, 0x00000100, 0x12340056, 0xff000300])
  out "delta_decode_palette_values" ([deltaDecodePalette px8, deltaDecodePalette #[7], deltaDecodePalette #[]])
  out "inverse_each" ([Transform.inverse 3 (.predictor 4 1 sub4) px12, Transform.inverse 3 (.color 4 1 cte4) px12, Transform.inverse 3 .subtractGreen px12, Transform.inverse 2 (.colorIndexing 5 2 pal3) #[0xff00e400, 0xff000200, 0xff001b00, 0xff000100]])
  out "apply_inverse_transforms_order" (applyInverseTransforms 3 [.predictor 4 1 sub4, .color 4 1 cte4, .subtractGreen] px12)
  out "apply_inverse_transforms_none" (applyInverseTransforms 3 [] px12)
  out "distance_map_whole" (distanceMap)
  out "distance_map_length" (distanceMap.size)
  out "plane_code_to_distance_w1" ((List.range 125).map (planeCodeToDistance 1))
  out "plane_code_to_distance_w4" ((List.range 125).map (planeCodeToDistance 4))
  out "plane_code_to_distance_w100" ((List.range 125).map (planeCodeToDistance 100))
  out "cache_size_values" ([0, 1, 2, 11].map cacheSize)
  out "cache_index_bits0" (px8.toList.map (cacheIndex 0))
  out "cache_index_bits1" (px8.toList.map (cacheIndex 1))
  out "cache_index_bits4" (px8.toList.map (cacheIndex 4))
  out "cache_index_bits11" (px8.toList.map (cacheIndex 11))
  out "cache_index_bits40" (px8.toList.map (cacheIndex 40))
  out "cache_insert_values" ([cacheInsert 2 #[1, 2, 3, 4] 0x80ff7f01, cacheInsert 2 (cacheInsert 2 #[1, 2, 3, 4] 0x80ff7f01) 0x12fe80ff, cacheInsert 0 #[] 0x80ff7f01, cacheInsert 0 #[5] 0x80ff7f01])
  out "rb_values" ([(rb specPrims bits4 3).run 5, (rb specPrims bits4 0).run 32, (rb specPrims bits4 14).run 9, (rb specPrims bits4 1).run 32, (rb specPrims bits4 32).run 0])
  out "read_sym_values" ([(readSym (codeOrFail (Prefix.build bits4 #[2, 1, 3, 3]))).run 4, (readSym (codeOrFail (Prefix.build bits4 #[2, 1, 3, 3]))).run 31, (readSym (codeOrFail (Prefix.build bits4 #[0, 3]))).run 99])
  out "build_code_values" ([codeProbe ((buildCode specPrims bits4 #[2, 1, 3, 3]).run 7) [0, 4], codeProbe ((buildCode specPrims bits4 #[2, 1, 3]).run 7) [0, 4]])
  out "prefix_value_minus_one_codes" ((List.range 40).map fun c => (prefixValueMinusOne specPrims bits4 c).run 3)
  out "k_code_length_code_order_whole" (kCodeLengthCodeOrder)
  out "read_code_lengths_all" ((readCodeLengths specPrims rcl1 (codeOrFail (Prefix.build rcl1 clLens)) 31 31 8 #[]).run 0)
  out "read_code_lengths_max_sym" ((readCodeLengths specPrims rcl1 (codeOrFail (Prefix.build rcl1 clLens)) 30 3 8 #[]).run 0)
  out "read_code_lengths_max_sym_0" ((readCodeLengths specPrims rcl1 (codeOrFail (Prefix.build rcl1 clLens)) 30 0 8 #[]).run 0)
  out "read_code_lengths_overflow" ((readCodeLengths specPrims rcl1 (codeOrFail (Prefix.build rcl1 clLens)) 20 30 8 #[]).run 0)
  out "read_code_lengths_exact" ((readCodeLengths specPrims rcl1 (codeOrFail (Prefix.build rcl1 clLens)) 24 30 8 #[]).run 0)
  out "read_code_lengths_first_16" ((readCodeLengths specPrims rcl2 (codeOrFail (Prefix.build rcl2 clLens)) 10 30 8 #[]).run 0)
  out "read_code_lengths_prev" ((readCodeLengths specPrims rcl2 (codeOrFail (Prefix.build rcl2 clLens)) 12 30 5 #[1, 2]).run 0)
  out "read_code_lengths_full" ((readCodeLengths specPrims rcl1 (codeOrFail (Prefix.build rcl1 clLens)) 2 30 8 #[1, 2]).run 0)
  out "read_code_lengths_eof" ((readCodeLengths specPrims rcl2 (codeOrFail (Prefix.build rcl2 clLens)) 30 30 8 #[]).run 0)
  out "rpc_simple_1bit" (codeProbe ((readPrefixCode specPrims rpc_simple_1bit_d 256).run 0) [4, 9])
  out "rpc_simple_8bit" (codeProbe ((readPrefixCode specPrims rpc_simple_8bit_d 256).run 0) [11, 12])
  out "rpc_simple_two" (codeProbe ((readPrefixCode specPrims rpc_simple_two_d 256).run 0) [19, 20, 21, 30, 31])
  out "rpc_simple_dropped" (codeProbe ((readPrefixCode specPrims rpc_simple_dropped_d 40).run 0) [19, 20])
  out "rpc_simple_none" (codeProbe ((readPrefixCode specPrims rpc_simple_none_d 40).run 0) [11])
  out "rpc_normal" (codeProbe ((readPrefixCode specPrims rpc_normal_d 40).run 0) [72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83])
  out "rpc_normal_max" (codeProbe ((readPrefixCode specPrims rpc_normal_max_d 40).run 0) [79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90])
  out "rpc_max_too_large" (codeProbe ((readPrefixCode specPrims rpc_max_too_large_d 40).run 0) [0])
  out "rpc_cl_incomplete" (codeProbe ((readPrefixCode specPrims rpc_cl_incomplete_d 40).run 0) [0])
  out "rpc_short" (codeProbe ((readPrefixCode specPrims rpc_short_d 40).run 0) [0])
  out "read_group_one" (groupsProbe (((readGroup specPrims groups_d 0).run 0).map fun (g, p) => (#[g], p)) 159)
  out "read_groups_two" (groupsProbe ((do let g ← readGroup specPrims groups_d 0; readGroups specPrims groups_d 2 1 #[g]).run 0) 159)
  out "read_groups_cache" (groupsProbe ((readGroups specPrims groups_d 2 1 #[]).run 65) 159)
  out "read_groups_zero" (groupsProbe ((readGroups specPrims groups_d 0 0 #[]).run 3) 0)
  out "read_groups_eof" (groupsProbe ((readGroups specPrims groups_d 0 3 #[]).run 0) 0)
  out "read_color_cache_info_values" ([0, 0x0b, 0x17, 0x03, 0x01, 0x19, 0x1f].map fun (b : UInt8) => (readColorCacheInfo specPrims ⟨#[b]⟩).run 0)
  out "read_color_cache_info_eof" ([(readColorCacheInfo specPrims ⟨#[0x0b]⟩).run 4, (readColorCacheInfo specPrims ⟨#[]⟩).run 0])
  out "group_index_values" ([groupIndex none 3 4, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 3 3, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 4 3, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 3 4, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 7 7, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 8 8])
  out "copy_pixels_run" (copyPixels 2 1 5 3 #[10, 20, 30, 0, 0, 0, 0, 0, 0] #[1, 2, 3, 4])
  out "copy_pixels_far" (copyPixels 0 4 2 4 #[0x80ff7f01, 0x12fe80ff, 0xff0a14c8, 4, 0, 0, 0] #[])
  out "copy_pixels_cache" (copyPixels 3 2 3 2 #[0x80ff7f01, 0x12fe80ff, 0, 0, 0, 0] (Array.replicate 8 0))
  out "copy_pixels_none" (copyPixels 2 1 0 3 #[10, 20, 30] #[1, 2, 3, 4])
  out "decode_s_1x1" (imageFields (decode s_1x1))
  out "decode_s_2x2_sg" (imageFields (decode s_2x2_sg))
  out "decode_s_4x4_pred" (imageFields (decode s_4x4_pred))
  out "decode_s_4x4_color" (imageFields (decode s_4x4_color))
  out "decode_s_5x2_pal2" (imageFields (decode s_5x2_pal2))
  out "decode_s_5x2_pal3_sg" (imageFields (decode s_5x2_pal3_sg))
  out "decode_s_3x2_pal5" (imageFields (decode s_3x2_pal5))
  out "decode_s_2x2_pal17" (imageFields (decode s_2x2_pal17))
  out "decode_s_4x4_cache" (imageFields (decode s_4x4_cache))
  out "decode_s_8x1_meta" (imageFields (decode s_8x1_meta))
  out "decode_s_4x4_three" (imageFields (decode s_4x4_three))
  out "decode_e_transform_twice" (imageFields (decode e_transform_twice))
  out "decode_e_signature" (imageFields (decode e_signature))
  out "decode_e_version" (imageFields (decode e_version))
  out "decode_e_cache_bits_0" (imageFields (decode e_cache_bits_0))
  out "decode_e_cache_bits_12" (imageFields (decode e_cache_bits_12))
  out "decode_e_copy_before_start" (imageFields (decode e_copy_before_start))
  out "decode_e_copy_past_end" (imageFields (decode e_copy_past_end))
  out "decode_e_truncated" (imageFields (decode e_truncated))
  out "decode_empty" (imageFields (decode ⟨#[]⟩))
  out "decode_pixels_no_group" ((decodePixels specPrims bits4 1 1 0 #[] none 0 #[0] #[]).run 0)
  out "decode_pixels_done" ((decodePixels specPrims bits4 2 1 0 #[] none 2 #[5, 6] #[]).run 7)
  out "read_header_s_4x4_pred" ((readHeader specPrims s_4x4_pred).run 0)
  out "read_header_only_values" ([readHeaderOnly s_4x4_pred, readHeaderOnly s_1x1, readHeaderOnly e_signature, readHeaderOnly e_version, readHeaderOnly ⟨#[0x2f, 0, 0, 0]⟩])
  out "read_transforms_s_4x4_pred" ((readTransforms specPrims s_4x4_pred 4 5 [] 4 []).run 40)
  out "read_transforms_s_4x4_three" ((readTransforms specPrims s_4x4_three 4 5 [] 4 []).run 40)
  out "read_transforms_s_5x2_pal3_sg" ((readTransforms specPrims s_5x2_pal3_sg 2 5 [] 5 []).run 40)
  out "read_transforms_s_1x1" ((readTransforms specPrims s_1x1 1 5 [] 1 []).run 40)
  out "read_transforms_no_fuel" ((readTransforms specPrims s_4x4_three 4 0 [] 4 []).run 40)
  out "decode_image_stream_s_4x4_pred" ((decodeImageStream specPrims s_4x4_pred 4 4).run 40)
  out "decode_stream_tail" (decodeStream s_4x4_pred_tail 4 4)
  out "decode_stream_with_tail" (decodeStreamWith specPrims s_4x4_pred_tail 4 4)
  out "decode_stream_wrong_size" (decodeStream s_4x4_pred_tail 5 5)
  out "decode_with_s_1x1" (imageFields (decodeWith specPrims s_1x1))
  out "decode_data_2x2" ((decodeData specPrims data_2x2 2 2 0 none 1).run 1)
  out "decode_entropy_coded_image_2x2" ((decodeEntropyCodedImage specPrims data_2x2 2 2).run 0)
  out "decode_spatially_coded_image_meta" ((decodeSpatiallyCodedImage specPrims s_8x1_meta 8 1).run 41)
  out "decode_pixels_from_2" ((do let gs ← readGroups specPrims data_2x2 0 1 #[]; decodePixels specPrims data_2x2 2 2 0 gs none 2 #[7, 8, 0, 0] #[]).run 1)
  out "decode_c_1x1_z0" (imageFields (decode c_1x1_z0))
  out "transforms_c_1x1_z0" ((do let (w, h, _) ← readHeader specPrims c_1x1_z0; readTransforms specPrims c_1x1_z0 h 5 [] w []).run 0)
  out "decode_c_1x1_z9" (imageFields (decode c_1x1_z9))
  out "transforms_c_1x1_z9" ((do let (w, h, _) ← readHeader specPrims c_1x1_z9; readTransforms specPrims c_1x1_z9 h 5 [] w []).run 0)
  out "decode_c_2x2_z0" (imageFields (decode c_2x2_z0))
  out "transforms_c_2x2_z0" ((do let (w, h, _) ← readHeader specPrims c_2x2_z0; readTransforms specPrims c_2x2_z0 h 5 [] w []).run 0)
  out "decode_c_2x2_z3" (imageFields (decode c_2x2_z3))
  out "transforms_c_2x2_z3" ((do let (w, h, _) ← readHeader specPrims c_2x2_z3; readTransforms specPrims c_2x2_z3 h 5 [] w []).run 0)
  out "decode_c_2x2_z6" (imageFields (decode c_2x2_z6))
  out "transforms_c_2x2_z6" ((do let (w, h, _) ← readHeader specPrims c_2x2_z6; readTransforms specPrims c_2x2_z6 h 5 [] w []).run 0)
  out "decode_c_2x2_z9" (imageFields (decode c_2x2_z9))
  out "transforms_c_2x2_z9" ((do let (w, h, _) ← readHeader specPrims c_2x2_z9; readTransforms specPrims c_2x2_z9 h 5 [] w []).run 0)
  out "decode_c_2x2_z9exact" (imageFields (decode c_2x2_z9exact))
  out "transforms_c_2x2_z9exact" ((do let (w, h, _) ← readHeader specPrims c_2x2_z9exact; readTransforms specPrims c_2x2_z9exact h 5 [] w []).run 0)
  out "decode_c_2x2_z0exact" (imageFields (decode c_2x2_z0exact))
  out "transforms_c_2x2_z0exact" ((do let (w, h, _) ← readHeader specPrims c_2x2_z0exact; readTransforms specPrims c_2x2_z0exact h 5 [] w []).run 0)
  out "decode_c_4x4_gradient_z0" (imageFields (decode c_4x4_gradient_z0))
  out "transforms_c_4x4_gradient_z0" ((do let (w, h, _) ← readHeader specPrims c_4x4_gradient_z0; readTransforms specPrims c_4x4_gradient_z0 h 5 [] w []).run 0)
  out "decode_c_4x4_gradient_z6" (imageFields (decode c_4x4_gradient_z6))
  out "transforms_c_4x4_gradient_z6" ((do let (w, h, _) ← readHeader specPrims c_4x4_gradient_z6; readTransforms specPrims c_4x4_gradient_z6 h 5 [] w []).run 0)
  out "decode_c_4x4_gradient_z9" (imageFields (decode c_4x4_gradient_z9))
  out "transforms_c_4x4_gradient_z9" ((do let (w, h, _) ← readHeader specPrims c_4x4_gradient_z9; readTransforms specPrims c_4x4_gradient_z9 h 5 [] w []).run 0)
  out "decode_c_4x4_noise_z0" (imageFields (decode c_4x4_noise_z0))
  out "transforms_c_4x4_noise_z0" ((do let (w, h, _) ← readHeader specPrims c_4x4_noise_z0; readTransforms specPrims c_4x4_noise_z0 h 5 [] w []).run 0)
  out "decode_c_4x4_noise_z3" (imageFields (decode c_4x4_noise_z3))
  out "transforms_c_4x4_noise_z3" ((do let (w, h, _) ← readHeader specPrims c_4x4_noise_z3; readTransforms specPrims c_4x4_noise_z3 h 5 [] w []).run 0)
  out "decode_c_4x4_noise_z9" (imageFields (decode c_4x4_noise_z9))
  out "transforms_c_4x4_noise_z9" ((do let (w, h, _) ← readHeader specPrims c_4x4_noise_z9; readTransforms specPrims c_4x4_noise_z9 h 5 [] w []).run 0)
  out "decode_c_4x4_two_colors_z0" (imageFields (decode c_4x4_two_colors_z0))
  out "transforms_c_4x4_two_colors_z0" ((do let (w, h, _) ← readHeader specPrims c_4x4_two_colors_z0; readTransforms specPrims c_4x4_two_colors_z0 h 5 [] w []).run 0)
  out "decode_c_4x4_two_colors_z9" (imageFields (decode c_4x4_two_colors_z9))
  out "transforms_c_4x4_two_colors_z9" ((do let (w, h, _) ← readHeader specPrims c_4x4_two_colors_z9; readTransforms specPrims c_4x4_two_colors_z9 h 5 [] w []).run 0)
  out "decode_c_4x4_alpha_z0" (imageFields (decode c_4x4_alpha_z0))
  out "transforms_c_4x4_alpha_z0" ((do let (w, h, _) ← readHeader specPrims c_4x4_alpha_z0; readTransforms specPrims c_4x4_alpha_z0 h 5 [] w []).run 0)
  out "decode_c_4x4_alpha_z3" (imageFields (decode c_4x4_alpha_z3))
  out "transforms_c_4x4_alpha_z3" ((do let (w, h, _) ← readHeader specPrims c_4x4_alpha_z3; readTransforms specPrims c_4x4_alpha_z3 h 5 [] w []).run 0)
  out "decode_c_4x4_alpha_z6" (imageFields (decode c_4x4_alpha_z6))
  out "transforms_c_4x4_alpha_z6" ((do let (w, h, _) ← readHeader specPrims c_4x4_alpha_z6; readTransforms specPrims c_4x4_alpha_z6 h 5 [] w []).run 0)
  out "decode_c_4x4_alpha_z9exact" (imageFields (decode c_4x4_alpha_z9exact))
  out "transforms_c_4x4_alpha_z9exact" ((do let (w, h, _) ← readHeader specPrims c_4x4_alpha_z9exact; readTransforms specPrims c_4x4_alpha_z9exact h 5 [] w []).run 0)
  out "decode_c_4x4_alpha_z0exact" (imageFields (decode c_4x4_alpha_z0exact))
  out "transforms_c_4x4_alpha_z0exact" ((do let (w, h, _) ← readHeader specPrims c_4x4_alpha_z0exact; readTransforms specPrims c_4x4_alpha_z0exact h 5 [] w []).run 0)
