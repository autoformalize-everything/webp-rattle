# Proving the port against the specification

`PORTING.md` covers the code. This page covers the second step: contracts that tie each ported
function to the specification in `spec/`, and their proofs. `pilot/` is the worked example: it
proves libwebp's `VP8LReadBits` (with `ShiftBytes`) against the specification's `read_bits`, the
counterpart of Lean's `fastReadBits_eq`. Read its four files before you start:
`pilot/src/lib.rt`, `pilot/specs/Lib.antt`, `pilot/proofs/Invariants.antt`, `pilot/proofs/Lib.antt`,
and `lemmas/specs/BitLaws.antt`, where the mathematics is.

## What is claimed

The port is libwebp, and libwebp is not the specification on every input (`../FINDINGS.md`). It
was agreed that the port may differ from the specification on corrupted streams. So every claim
has the form

> wherever the specification accepts, the port gives what the specification gives.

Nothing is claimed about inputs that the specification refuses, beyond what the Rust dialect's
verdict already gives (memory safety). What is true only of a valid stream is never a `requires`: a
function also runs on streams that break it, and a caller could not prove it there. So the
`ensures` about the specification is an implication:

```rattle
pub fn read_bits(&mut self, n_bits: u32) -> u32
    ensures { specs.Reads self.old n_bits self.new result }
```

```antt
abbrev pub Reads : BitReader → ℕ → BitReader → ℕ → Type 0
Reads old n new result =
    Ready old → n ≤ 24 → position old + n ≤ 8 * length old.buf.now →
    (result ≡ read_bits_val old.buf.now (position old) n) × Ready new × (position new ≡ position old + n)
    × (new.buf.now ≡ old.buf.now)
```

`Ready` is the invariant that links the function's state to the specification's (here: the
64-bit window is the eight bytes that end at `pos`, and the specification's bit position is
`8 * (pos - 8) + bit_pos`). The hypothesis `position old + n ≤ ..` is "the specification's read
succeeds". Every stage has such a pair: a relation between the port's state and the
specification's, and the hypothesis that the specification succeeds from there.

What a function needs so as not to panic is a `requires`, and the function is `#[total]`. These
conditions (`specs/NoPanic.antt` in each crate: a reader's position is inside its buffer, a table
has every key) hold on every stream, corrupted or not, so each caller proves them, and the
`ensures` that keeps them has no hypothesis about the stream.

Small helpers get an exact, unconditional `ensures` instead (`prefetch_bits`,
`is_end_of_stream`, `set_end_of_stream` in the pilot): the default tactic proves those alone, and
a caller sees nothing of a callee but its `ensures`, so a helper without one is opaque.

Where libwebp and the specification differ on a stream that the specification accepts, the claim
is false and no proof will be found. Do not bend the statement to make it pass, and do not change
the code: write the case down with a concrete input, and state the theorem with the extra
hypothesis that excludes exactly that case, named after what it excludes.

## How a proof goes

1. Write the predicates in the crate's `specs/` over the generated value types
   (`from Rattle.CRATE.types use BitReader`; a `&[u8]` field is `br.buf.now`).
2. Add the `ensures`. Label every loop (`'shift: while ..`), so that goals have stable names.
3. `tools/b.sh run //CRATE:NAME.dev -- --only PREFIX` prints the open goals with what is known at
   each. (`WHO=x tools/b.sh ..` uses your own Bazel server.)
4. Give each loop its invariant in `proofs/Invariants.antt`, also as an implication from the
   entry state's hypothesis (`Shifts` in the pilot). `init` and `returns` then mostly prove
   themselves, and `preserved` is where the mathematics goes.
5. Put the mathematics in lemmas that cite no goal, in `lemmas/specs/` (other crates can import a
   crate's `specs/`, never its `proofs/`). An answer to a goal is then a few typed `let` steps
   and one lemma.
6. Finish with `tools/b.sh build //CRATE` (exit 0 is the verdict), then plant a bug in the body
   and see the build refuse it.

## What the goals look like

- In the Rust dialect an operator leaves no goal. It leaves a fact instead: `add-pos.passed`,
  `shl.passed` say that the check passed.
- A `u8` slice comes with `known.ranges.self-buf-items`, which is exactly
  `Bytes buf` of `lemmas/specs/BitLaws.antt`: `(i x : ℕ) → get_elem? buf i ≡ Some x → x < 256`.
- An index gives `known.element-self-buf.is : get_elem? buf i ≡ Some v`; `byte_at` turns that into
  the specification's `byte buf i ≡ v`.
- `x >> 8`, `x << 56`, `a | b`, `a & b` on `u64` appear as `x / 2 ^ 8`, `x * 2 ^ 56 % 2 ^ 64`,
  `bit_or a b`, `bit_and a b`. `native.Bits` has the laws (`mul-two-pow-bit_or`,
  `bit_and-two-pow-sub-one`, `test_bit-*`, `eq_of_test_bit-eq`).
- After an `if`, the two ways are `known.after-if-NAME.branch`; `elim` it and use `way.STEP.FIELD`.
  The way that the hypotheses rule out ends in `absurd (omega ..)` or `absurd (grind only (..))`.

## Tactics, as they behaved

- `omega` is linear. `x % 2 ^ n` and `x / 2 ^ s` with a variable exponent are atoms to it, and two
  atoms that are equal only after rewriting are different atoms: rewrite with `ap` first.
- `omega` does not use a hypothesis that is an implication (`8 ≤ len → 8 ≤ pos`); `grind only (..)`
  does.
- `suc k + 7` and `k + 8` are not the same term: `let same : suc k + 7 ≡ k + 8 = omega in ap f same`.
- A chain of `ap (λ x. ..) step ∙ ..` with each step a typed `let` is easy to debug, since an
  error names the two sides. Leave `?name` in a proof to see the goal and the context there.
- Induction is a function by clauses that calls itself; list the recursive call for the tactic:
  `le_snoc d (suc n) k = grind (le_snoc d n (suc k), pow-suc 256 n)`.
- A split on a small number is eight clauses of `omega` (`low_bit`), since `2 ^ t` computes only
  at a literal.
- Products nest as the type is written: with `Shifting br = Windowed br × A × B` and `Windowed` a
  product of five, the window's equation is `h.0.4`, and `A` is `h.1`.
