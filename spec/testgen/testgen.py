"""Shared by the gen_*.py scripts: a test is (name, AnTT term, Lean term). The Lean terms are run
with `lake env lean --run`, printed in AnTT syntax, and written as `refl` tests."""
import os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
WEBP = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))  # the repository around webp-rattle/
LEAN_DIR = WEBP + '/webp-lean'

PRINTERS = r'''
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
'''

def lean_bytes(name, bs):
    return f'def {name} : ByteArray := ⟨#[{", ".join(str(b) for b in bs)}]⟩\n'

def antt_list(xs):
    return '[]' if not xs else '[ ' + ', '.join(str(x) for x in xs) + ' ]'

def wrap(s, indent=4, width=100):
    """break a long list at commas"""
    if len(s) + indent <= width:
        return s
    parts = s.split(', ')
    lines, cur = [], ''
    for p in parts:
        add = p if not cur else cur + ', ' + p
        if len(add) + indent > width and cur:
            lines.append(cur + ',')
            cur = p
        else:
            cur = add
    lines.append(cur)
    return ('\n' + ' ' * indent).join(lines)

def antt_bytes(name, bs, ty='List ℕ'):
    return f'abbrev {name} : {ty}\n{name} =\n    {wrap(antt_list(bs))}\n\n'

def run_lean(stem, imports, opens, lean_defs, tests):
    """tests: list of (name, antt_term, lean_term). Returns {name: value string}."""
    src = ''.join(f'import {i}\n' for i in imports) + f'open {opens}\n' + PRINTERS + lean_defs
    src += '\ndef main : IO Unit := do\n'
    for name, _, lean in tests:
        src += f'  out "{name}" ({lean})\n'
    path = os.path.join(HERE, stem + '.lean')
    open(path, 'w').write(src)
    r = subprocess.run(['lake', 'env', 'lean', '--run', path], cwd=LEAN_DIR, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout[-6000:] + r.stderr[-6000:])
        sys.exit(1)
    vals = {}
    for line in r.stdout.splitlines():
        if '\t' in line:
            k, v = line.split('\t', 1)
            vals[k] = v
    missing = [t[0] for t in tests if t[0] not in vals]
    assert not missing, missing
    return vals

def antt_tests(tests, vals, unfolding, comments=None):
    out = ''
    for name, antt, _ in tests:
        if comments and name in comments:
            out += f'-- {comments[name]}\n'
        v = vals[name]
        one = f'pub {name} : {antt} ≡ {v}'
        if len(one) <= 100:
            out += one + '\n'
        else:
            out += f'pub {name} :\n    {antt} ≡\n      {wrap(v, 6)}\n'
        if unfolding:
            out += f'unfolding {unfolding}\n'
        out += f'{name} = refl\n\n'
    return out
