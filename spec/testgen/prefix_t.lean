import WebP.Spec.Prefix
open WebP.Spec WebP.Spec.Prefix

def fl (l : List Nat) : String := if l.isEmpty then "[]" else "[ " ++ ", ".intercalate (l.map toString) ++ " ]"
def fo (r : Except String (Nat × Nat)) : String := match r with
  | .ok (a, b) => s!"Some ({a}, {b})" | .error _ => "None"
def fb (b : Bool) : String := if b then "true" else "false"

def lensA : Array Nat := #[2, 1, 3, 3]
def lensB : Array Nat := #[0, 2, 1, 0, 3, 3]
def d : ByteArray := ⟨#[0xb5, 0x1c, 0x6e]⟩

def dec (lens : Array Nat) (pos : Nat) : String :=
  match build d lens with
  | .ok c => fo (c.decode pos)
  | .error _ => "build-None"

def main : IO Unit := do
  IO.println s!"count lensB 3 = {count lensB 3}; count lensB 0 = {count lensB 0}; count lensB 7 = {count lensB 7}"
  IO.println s!"firstCode lensB 0..4 = {(List.range 5).map (firstCode lensB)}"
  IO.println s!"firstCode lensA 0..4 = {(List.range 5).map (firstCode lensA)}"
  IO.println s!"codeword lensB 0..6 = {(List.range 7).map (codeword lensB)}"
  IO.println s!"codeword lensA 0..4 = {(List.range 5).map (codeword lensA)}"
  IO.println s!"bitsMSB d 0 0..9 = {(List.range 10).map (bitsMSB d 0)}"
  IO.println s!"bitsMSB d 5 0..9 = {(List.range 10).map (bitsMSB d 5)}"
  IO.println s!"bitsMSB d 20 6 = {bitsMSB d 20 6}"
  IO.println s!"matchesAt d lensB pos=0 s=0..6 = {(List.range 7).map (matchesAt d lensB 0)}"
  IO.println s!"matchesAt d lensB pos=1 s=0..6 = {(List.range 7).map (matchesAt d lensB 1)}"
  IO.println s!"matchesAt d lensB pos=22 s=0..6 = {(List.range 7).map (matchesAt d lensB 22)}"
  IO.println s!"matchesAt d lensB pos=23 s=0..6 = {(List.range 7).map (matchesAt d lensB 23)}"
  IO.println s!"kraft lensA = {kraft lensA}; kraft lensB = {kraft lensB}; kraft [0,0,5] = {kraft #[0,0,5]}; kraft [1,1,1] = {kraft #[1,1,1]}; kraft [] = {kraft #[]}"
  IO.println s!"coded lensB = {coded lensB}; coded [0,0,0] = {coded #[0,0,0]}; coded [] = {coded #[]}"
  IO.println s!"decode lensB at 0..24 = {(List.range 25).map (dec lensB)}"
  IO.println s!"decode lensA at 0..8 = {(List.range 9).map (dec lensA)}"
  IO.println s!"decode [0,0,7,0] at 5, 100 = {dec #[0,0,7,0] 5} {dec #[0,0,7,0] 100}"
  IO.println s!"decode [0,16] = {dec #[0,16] 0}; [] = {dec #[] 0}; [0,0,0] = {dec #[0,0,0] 0}; [1,2] = {dec #[1,2] 0}; [1,1,1] = {dec #[1,1,1] 0}; [1,1] at 0,1 = {dec #[1,1] 0} {dec #[1,1] 1}; [15,16,1] = {dec #[15,16,1] 0}"
