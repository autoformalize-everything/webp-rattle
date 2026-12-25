# P7b — the eight 4x4 predictors of `dsp_dec` against the specification's `predict4x4`

Continues `notes/P7.md` (section "D", OPEN). Working copy: `wip/dsp_dec/`; `dsp_dec/` is untouched.
Verdict: `WHO=P7b tools/b.sh build //wip/dsp_dec` prints `exit 0`.

State: **all eight are proved** (`ve4_c`, `he4_c`, `rd4_c`, `vr4_c`, `ld4_c`, `vl4_c`, `hd4_c`,
`hu4_c`), and `vp8_pred_luma4` has a clause for each of its ten modes. Nothing is OPEN. No hole, no
axiom, nothing marked unproved. Twenty-five planted bugs were refused (below).

No disagreement between port and specification was found inside the hypotheses. The one hypothesis,
`33 ≤ off` on `ld4_c` and `vl4_c`, is needed, and the build checks that it is: at `off = 32` the two
sides are computed and differ (`specs/Witness.antt`, `edge_witness`).

## Contracts (exact text)

```
fn ve4_c(dst: &mut [u8], off: usize)
    ensures { dst.new ≡ specs.predict4x4 dst.old off 32 2 }
fn he4_c(dst: &mut [u8], off: usize)
    ensures { dst.new ≡ specs.predict4x4 dst.old off 32 3 }
fn rd4_c(dst: &mut [u8], off: usize)
    ensures { dst.new ≡ specs.predict4x4 dst.old off 32 5 }
fn ld4_c(dst: &mut [u8], off: usize)
    ensures exact { dst.new ≡ specs.writes_xy dst.old off (specs.ld4_cells (specs.code_edges dst.old off)) }
    ensures spec { 33 ≤ off → dst.new ≡ specs.predict4x4 dst.old off 32 4 }
fn vr4_c(dst: &mut [u8], off: usize)
    ensures { dst.new ≡ specs.predict4x4 dst.old off 32 6 }
fn vl4_c(dst: &mut [u8], off: usize)
    ensures exact { dst.new ≡ specs.writes_xy dst.old off (specs.vl4_cells (specs.code_edges dst.old off)) }
    ensures spec { 33 ≤ off → dst.new ≡ specs.predict4x4 dst.old off 32 7 }
fn hu4_c(dst: &mut [u8], off: usize)
    ensures { dst.new ≡ specs.predict4x4 dst.old off 32 9 }
fn hd4_c(dst: &mut [u8], off: usize)
    ensures { dst.new ≡ specs.predict4x4 dst.old off 32 8 }

pub fn vp8_pred_luma4(mode: usize, dst: &mut [u8], off: usize)
    ensures dc { mode ≡ 0 → dst.new ≡ specs.predict_dc_nxn dst.old off 32 4 }        (P7)
    ensures tm { mode ≡ 1 → dst.new ≡ specs.predict_tm_nxn dst.old off 32 4 }        (P7)
    ensures ve { mode ≡ 2 → dst.new ≡ specs.predict4x4 dst.old off 32 2 }
    ensures he { mode ≡ 3 → dst.new ≡ specs.predict4x4 dst.old off 32 3 }
    ensures rd { mode ≡ 4 → dst.new ≡ specs.predict4x4 dst.old off 32 5 }
    ensures vr { mode ≡ 5 → dst.new ≡ specs.predict4x4 dst.old off 32 6 }
    ensures ld { mode ≡ 6 → 33 ≤ off → dst.new ≡ specs.predict4x4 dst.old off 32 4 }
    ensures vl { mode ≡ 7 → 33 ≤ off → dst.new ≡ specs.predict4x4 dst.old off 32 7 }
    ensures hd { mode ≡ 8 → dst.new ≡ specs.predict4x4 dst.old off 32 8 }
    ensures hu { mode ≡ 9 → dst.new ≡ specs.predict4x4 dst.old off 32 9 }
```

`specs.predict4x4` is the specification's (`spec_vp8/specs/Predict.antt`), re-exported in
`specs/Lib.antt`; the last argument is the specification's mode number, the stride is `BPS = 32`.

The mode numbers, checked against `predict4x4_vals` and `ModeMV.antt` (`B_VE_PRED = 2` ..
`B_HU_PRED = 9`): libwebp 2 `VE4` = 2, 3 `HE4` = 3, 4 `RD4` = 5 (`B_RD_PRED`), 5 `VR4` = 6
(`B_VR_PRED`), 6 `LD4` = 4 (`B_LD_PRED`), 7 `VL4` = 7, 8 `HD4` = 8, 9 `HU4` = 9. A caller that maps
them otherwise cannot use the clauses: with modes exchanged in the dispatcher the build fails (bugs
20–22).

Only loop labels were added to the code: `ve4_c` has `'rows` and `'cells`. With every `ensures` and
label removed and white space ignored, each file of `wip/dsp_dec/src/` is its original in
`dsp_dec/src/` (`runs_tmp/P7b/same_code.py`).

## The hypothesis `33 ≤ off`

Six of the eight need none. `ve4_c`, `he4_c`, `rd4_c`, `vr4_c`, `hd4_c` read `dst[off - 33]`, so they
return only when `33 ≤ off` (the proofs take it from the passed subtractions). `hu4_c` reads the left
column only, and the specification's mode 9 uses `left[0..3]` only: they agree from `off = 1` on.

`ld4_c` and `vl4_c` read `dst[off - 32 + k]`, `k` in 0..7, and never `dst[off - 33]`, so they also
run at `off = 32`. There the specification's `edges4x4` takes `a = p - stride - 1` in ℕ, which is 0
and not -1, and reads `above[k]` at `a + k + 1 = k + 1`, one byte to the right of libwebp. It is an
artefact of the truncated subtraction, not a difference in VP8, and no block is at 32 in libwebp's
work buffer (the first is at `BPS + 8`). The build checks it (`specs/Witness.antt`):

- `edge_witness = set (replicate 200 0) 8 255`, block at `off = 32`, last pixel of the block (index
  `32 + 3 * 32 + 3 = 131`).
- `edge_witness_ld_code`: `LD4_C`'s exact model gives 0 (`(0 + 3 * 0 + 2) >> 2`);
  `edge_witness_ld_spec`: `predict4x4 edge_witness 32 32 4` gives 191 (`(0 + 3 * 255 + 2) >> 2`).
- `edge_witness_vl_code`: `VL4_C` gives 0; `edge_witness_vl_spec`: `predict4x4 edge_witness 32 32 7`
  gives 64 (`(0 + 0 + 255 + 2) >> 2`).

All four by `refl`; wrong values there are refused (bugs 24, 25). The `exact` clauses are what makes
the code side of the witness a statement about the code: they hold for every `off`.

- `specs.code_edges b p n`: the thirteen bytes around the block where libwebp reads them, `n = 0`
  for `dst[-1 - BPS]`, 1..8 for `dst[k - BPS]`, 9..12 for `dst[-1 + k * BPS]`.
- `specs.ld4_cells e`, `specs.vl4_cells e`: the sixteen `DST(x, y) = ..` of the function in its
  order, as (row, column, value), the values written with `a3`/`a2` of the edge bytes `e`.
- `specs.writes_xy b p cells`: those writes done first to last, each `set b (p + x + y * 32) v`.

## How the proof goes

Both sides are sixteen writes of one byte at sixteen different places.

1. **The order of writes** (`specs/Luma4.antt`, first part). A write is a `Cell = ℕ × ℕ × ℕ` (row,
   column, byte). `writes b p ws` does the writes of a list from first to last, at
   `p + row * 32 + column`. `sort` is insertion sort by `key w = row * 32 + column`; `distinct ws` is a
   `Bool` (no two writes at one place).
   **`writes_sort : distinct ws ≡ true → writes b p (sort ws) ≡ writes b p ws`**, by `set_comm`
   (`native.List`). For a list with literal rows and columns `sort` computes and `distinct ..  ≡ true`
   is `refl`, whatever the values are.
2. **The specification as writes.** `put4x4_rows : put4x4 b p 32 vals ≡ writes b p (rows vals)` (by
   `refl`: the two loops with literal bounds compute), `rows vals` being the sixteen
   `(r, c, stored (get_or vals (4 * r + c) (pos 0)))`, `stored v = to_nat v % 256` (what `set_px`
   stores). `edges_are : edges4x4 b p 32 ≡ edge_list (edges_of b p)`: the thirteen edges are `pos` of
   thirteen bytes, `edges_of b p n` the byte where the specification reads edge `n`.
3. **One predictor** is then two things, both for every `e : ℕ → ℕ`:
   `NAME_cells e`, the code's writes in the code's order, and
   **`NAME_vals e : rows (predict4x4_vals (edge_list e) M) ≡ sort (NAME_cells e)`**: the
   specification's sixteen values, in its order, are the code's, sorted. Its proof is a list of
   sixteen paths, one per pixel, each `s3`/`s2`/`s1` (same operands in the same order: `refl`) or
   `s3r`/`s2r` (operands reversed, `AVG3(c, b, a)` for `avg3 a b c`: `omega`).
4. **`luma4_is : rows (predict4x4_vals (edge_list (edges_of b p)) mode) ≡ sort cells → distinct cells ≡ true → writes_xy b p cells ≡ predict4x4 b p 32 mode`**
   puts 1–3 together; `luma4_rows` is the same for `writes`.
5. **The answer to a goal** (`proofs/Luma4.antt`): each read is the specification's edge byte
   (`edge_is`, the index by `omega` from `33 ≤ off`); each `avg3`/`avg2` result is `a3`/`a2` of edge
   bytes (`avg3_is`, `avg2_is`); the sixteen `dst_xy` are a list of writes (`put_next`, one line
   each); then `luma4_is .. (NAME_vals e) refl`.

`ve4_c` and `he4_c` write in the specification's order already. `ve4_c`: two loop invariants (below),
then `ve_loops` (the loops at 4 by 4 are sixteen writes, by `refl`). `he4_c`: `four_fills` (four
`memset`s of four bytes are sixteen writes). Both end in `luma4_rows`, whose `sort` then does nothing.

`ld4_c`, `vl4_c`: the `exact` clause is steps 5 without `luma4_is`, with `code_edges` for `edges_of`
(the indices then agree by `refl`); the `spec` clause is `exact`, then
`code_edges_are : 33 ≤ p → code_edges b p ≡ edges_of b p`, then `luma4_is`.

`vp8_pred_luma4`: the default tactic proves all ten clauses from the callees'.

### Invariants (`proofs/Invariants.antt`)

```
dec-ve4_c:
  rows  = λ now. (now.dst.old ≡ turns now.i now.args.dst.old (ve_row now.args.off now.vals)) × (now.i ≤ 4)
  cells = λ now. (now.dst.old ≡ turns now.k now.dst-initial.old (ve_cell now.args.off now.vals now.i)) × (now.k ≤ 4)
```

`ve_cell off vals i k b = set b (off + i * 32 + k) (get_or vals k 0)`, `ve_row off vals i b = turns 4 b (ve_cell off vals i)`.
The default tactic proves `init` and `preserved` of both; only `returns` is answered.

## Lemmas (`specs/Luma4.antt`)

- Writes: `Cell`, `writes`, `writes_xy` (`unfoldable`, see pitfall 2), `xy_is : writes_xy b p ws ≡ writes b p ws`,
  `writes_xy_more : writes_xy b p (ws ++ us) ≡ writes_xy (writes_xy b p ws) p us`, `no_writes : b ≡ writes_xy b p []`,
  **`put_next : cur ≡ writes_xy b p ws → new ≡ set cur (p + c + r * 32) v → v ≡ v' → new ≡ writes_xy b p (ws ++ [ (r, c, v') ])`**.
- Order: `key`, `insert`, `sort`, `fresh k ws` (no write of `ws` at `k`), `distinct`,
  `writes_swap : key w ≢ key u → writes b p (u ∷ w ∷ ws) ≡ writes b p (w ∷ u ∷ ws)`, `fresh_head`, `fresh_tail`,
  `writes_insert : fresh (key w) ws ≡ true → writes b p (insert w ws) ≡ writes b p (w ∷ ws)`, `fresh_insert`,
  `fresh_sort`, `distinct_head`, `distinct_tail`, **`writes_sort`**.
- The specification: `stored`, `rows`, **`put4x4_rows`**, `edge_list`, `edges_of`, `edges_are`, `code_edges`,
  **`code_edges_are`**, **`luma4_rows`**, **`luma4_is`**.
- Values: `a3 x y z = low_byte (asr (pos x +ℤ pos 2 *ℤ pos y +ℤ pos z +ℤ pos 2) 2)`, `a2`, `a1 x = low_byte (pos x)`
  (`HU4_C`'s `(uint8_t)L`), `s3`, `s3r`, `s2`, `s2r`, `s1` (the specification's stored value is `a3`/`a2`/`a1`),
  `edge_is : z ≡ pos v → get_elem? b k ≡ Some v → k ≡ k' → z ≡ pos (byte_at b k')`, `avg3_is`, `avg2_is`.
- Per predictor: `rd4_cells`/`rd4_vals` (mode 5), `vr4_` (6), `ld4_` (4), `vl4_` (7), `hd4_` (8), `hu4_` (9) —
  generated; `ve_cell`, `ve_row`, `ve_cells`, `he_cells`, `ve_loops`, `four_fills`, `ve4_cells`/`ve4_vals` (2),
  `he4_cells`/`he4_vals` (3) — by hand.

No value needs `< 256`: both sides cut to a byte (`low_byte`, `% 256`), and every operand is `pos` of
a byte that was read.

## Files

| file | lines | what |
| --- | --- | --- |
| `specs/Luma4.antt` | 457 | new: everything above |
| `proofs/Luma4.antt` | 460 | new: the ten answers (`ld4_c`, `vl4_c` have two each) |
| `specs/Witness.antt` | 112 (was 85) | `edge_witness` and its four computations |
| `proofs/Invariants.antt` | 266 (was 257) | `dec-ve4_c` |
| `specs/Lib.antt` | 23 (was 20) | `pub mod Luma4`; exports `predict4x4`, `code_edges`, `ld4_cells`, `vl4_cells`, `writes_xy` |
| `proofs/Lib.antt` | 25 (was 24) | `pub mod Luma4` |
| `src/dec.rt` | 1469 (was 1443) | 18 clauses, 2 labels |

The six diagonal predictors' text is generated, and the hand-written text of both files is kept
beside the generator, so that a change of the code is a rerun:

- `runs_tmp/P7b/gen.py specs|proofs`: reads the goal dumps `runs_tmp/P7b/dev.NAME.out` (the names of
  the facts, what each `avg` was given, where each `dst_xy` wrote) and a table of `predict4x4_vals`
  transcribed in Python. It stops if a pixel's value in the code is neither the specification's nor
  its reverse. A wrong table or dump only makes the build fail: nothing generated is trusted.
- `runs_tmp/P7b/assemble.sh`: rewrites `specs/Luma4.antt` after its marker line (generated part, then
  `specs.tail.antt`) and all of `proofs/Luma4.antt` (`proofs.head.antt`, generated part,
  `proofs.tail.antt`). **Edit the tails and the head there, not in the crate**, or the next run of
  `assemble.sh` loses the edit. The part of `specs/Luma4.antt` above the marker is edited in place.
- A dump lists facts only while the goal is open: to make new dumps, move `proofs/Luma4.antt` out of
  the crate and take `pub mod Luma4` out of `proofs/Lib.antt` (both: a file that no `mod` line names
  is an error), then `WHO=P7b tools/b.sh run //wip/dsp_dec:dsp_dec.dev -- --only dec-NAME > runs_tmp/P7b/dev.NAME.out`.
  The generator's output is what is in the crate now (checked by `diff`).
- `runs_tmp/P7b/plant.py` (the bugs), `same_code.py`, `orig_dsp_dec/` (the crate as P7 left it),
  `good_dsp_dec/` (the crate as it is now).

## Planted bugs

`runs_tmp/P7b/plant.py`, log `runs_tmp/P7b/plant.log`: each bug planted alone, built, restored; all
25 refused (`exit 1`), then the restored crate builds (`exit 0`). It was run twice with the same
result (`plant.first.log`: before the export list of `specs/Lib.antt` was cut down to four names and
the imports of `proofs/Luma4.antt` rewrapped). One edit came after the second run: `pub mod Luma4`
moved two lines down in `specs/Lib.antt`; the build of that text is `exit 0`.

1. `ve4_c`: second value `avg3(top[1], top[0], top[2])`.
2. `ve4_c`: `vals[i]` for `vals[k]`.
3. `ve4_c`: `dst[off + k * BPS + i]`.
4. `he4_c`: row 1 `avg3(c_, b_, d_)`.
5. `he4_c`: last `fill(.., 3)`.
6. `he4_c`: `e_` read from `off + 2 * BPS - 1`.
7. `rd4_c`: `dst_xy(dst, off, 1, 2, v)` → `(2, 1)`.
8. `rd4_c`: `avg3(a_, x_, i_)` → `avg3(x_, a_, i_)`.
9. `ld4_c`: `avg3(g_, h_, h_)` → `avg3(g_, g_, h_)`.
10. `ld4_c`: `h_` read from `off + 6 - BPS`.
11. `ld4_c`: `dst_xy(dst, off, 2, 1, v)` → `(2, 2)`.
12. `vr4_c`: `avg3(k_, j_, i_)` → `avg3(j_, k_, i_)`.
13. `vr4_c`: `avg2(a_, b_)` → `avg2(a_, c_)`.
14. `vl4_c`: the values of `DST(3, 2)` and `DST(3, 3)` exchanged.
15. `vl4_c`: `avg3(a_, b_, c_)` → `avg3(b_, a_, c_)`.
16. `hu4_c`: `l_ as u8` → `k_ as u8`.
17. `hu4_c`: `dst_xy(dst, off, 1, 0, ..)` → `(0, 1)`.
18. `hd4_c`: `avg3(l_, k_, j_)` → `avg3(k_, l_, j_)`.
19. `hd4_c`: `avg2(j_, i_)` → `avg2(k_, i_)`.
20. `vp8_pred_luma4`: mode 4 calls `ld4_c`.
21. `vp8_pred_luma4`: modes 8 and 9 exchanged.
22. `vp8_pred_luma4`: mode 5 calls `vl4_c`.
23. `avg2`: `(a + b) >> 1`.
24. `Witness.antt`: the specification's value at `off = 32`, 190 for 191.
25. `Witness.antt`: the code's value at `off = 32` (`VL4_C`), 64 for 0.

What a refusal means here. For 1–5, 7–9, 11–19 the checker names the two terms that differ, or the
default tactic fails on a loop's goal (2, 3). For 6 and 10 the build fails earlier: a read of an
index that was read before leaves no new fact, so the answer names a fact that is gone
(`has no field element-dst-8`). That shows less than the others, so bug 10 was also taken to the end:
with a fresh dump of the changed `ld4_c` the generator stops with `ld4_c: cell (2, 3): the code has
('3', [6, 7, 7]), the specification ('3', 6, 7, 8)`. Bug 6 was not taken further (`he4_c` is by hand).

Not a bug that a build can refuse: `avg3(c, b, a)` for `avg3(a, b, c)`. It is the same value, and
`s3r` proves exactly that; the answer's text would have to be regenerated, and then passes.

## Pitfalls (beyond the 25 of `notes/P7.md`)

1. `.dev -- --only dec-NAME` prints the facts of a goal only while the goal is open. With the answer
   in place it prints one line, `passes its trial`. And a file in `proofs/` that no `mod` line names is
   an error, not an ignored file.
2. `writes_xy` is `unfoldable pub`, not `abbrev`, so that `put_next`'s list `ws` can be a blank that
   is read off the type of the step before (an `abbrev` computes away to nested `set`s, and the
   `antt` skill says such a blank is not solved; the `abbrev` form was not tried). Its lemmas have
   `unfolding writes_xy`. `writes` stays an `abbrev`, so that `put4x4_rows`, `ve_loops`, `four_fills`
   are `refl`; its list is always written out.
3. A shut `writes_xy b p []` does not compute for its users, so the first step takes `no_writes`
   and the list `[]` written out.
4. A tuple `(r, c, v) : ℕ × ℕ × ℕ` is flat, with `.0 .1 .2`; clauses on a list of them take `w ∷ ws`
   and project. `[ (0, 3, v), .. ]` needs no annotation where the type is known.
5. A split on a stuck `cond (ltb ..) x y` in a goal: `elim (ltb a b) as (λ t. GOAL with t) [ true ↦ .. | false ↦ .. ]`.
   A plain `elim` does not rewrite the goal.
6. `grind` proves the Bool facts outright (`cond (eqb k (key u)) false (fresh k us) ≡ true` gives
   `k ≢ key u` and `fresh k us ≡ true`). Write `fresh`/`distinct` with `cond`, and with literals
   `distinct .. ≡ true` is `refl`.
7. A hypothesis `a ≢ b` is an implication, which `omega` does not use (`PROOFS.md`). Go the other
   way: `λ same. apart (omega same)`.
8. Everything in ℤ here computes to ℕ once the operands are `pos`: `stored (asr (pos x +ℤ pos 2 *ℤ pos y +ℤ pos z +ℤ pos 2) 2)`
   and `low_byte` of the same are both `(x + 2 * y + z + 2) / 4 % 256`, so `s3` is `refl` and `s3r`
   is `omega`. Turn what was read into `pos (byte ..)` first (`edge_is`) and no integer lemma is needed.
9. `l_ as u8` of an `i32` (`known.v.is`) is convertible with `low_byte known.l_.result`:
   `known.v.is ∙ ap low_byte l_`.
10. Reads in the argument of a call (`avg3(dst[top - 1] as i32, ..)`, `ve4_c`) leave no cast fact: the
    argument is `pos known.element-dst.value` itself, so `edge_is .. refl ..`. A second read of the
    same index leaves no fact at all (only a `check_bound`).
11. A local array `let vals: [u8; 4] = [..]` is `now.vals` in an invariant, and at `returns` the
    invariant has the literal list `known.avg3.result ∷ ..` in its place.
12. The names of the facts of repeated calls count per binding: `avg3`, `avg3-2` for calls in an
    argument, `avg3-v`, `avg3-v-2` for `let v = avg3(..)`. Copy them from the dump.
13. `off + 0 * 32 + 0` computes to `off + 0 + 0` and no further; `off + 0 + 96` and `off + 96` are
    different terms. Keep the code's shape of index in the model (`writes_xy`: `p + x + y * 32`,
    `writes`: `p + r * 32 + c`) and move between shapes once, for variables (`xy_is`, by `omega`).
14. A path between two functions needs no `fun_ext`: `λ t n. ..` (`code_edges_are`).
15. `pub from Luma4 use *` in `specs/Lib.antt` builds, but puts `sort`, `insert`, `rows`, `key` into
    `specs.`: only the four names that clauses use are exported.
16. The order of the `pub mod` lines in `specs/Lib.antt` does not matter: `Witness` imports `Luma4`
    and is listed before it.
