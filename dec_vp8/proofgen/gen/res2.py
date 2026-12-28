# Generates the arithmetic lemmas of specs/Residuals.antt that go by cases of small numbers.
import itertools, os
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))+'/'
def num(k, tail="zero"):
    s=tail
    for _ in range(k): s="(suc %s)"%s
    return s
out=[]
def emit(s): out.append(s)
def pats(kind, n):
    if kind=='small':   # 0..n-1
        return [(num(k), None) for k in range(n)] + [(num(n,"k_"), 'big')]
    if kind=='even2':   # 0, 2
        return [(num(0),None),(num(1),'odd'),(num(2),None),(num(3,"k_"),'big')]
    if kind=='only':    # n
        return [(num(k), 'low') for k in range(n)] + [(num(n),None),(num(n+1,"k_"),'big')]
def by_cases(name, sig, cvars, rest, nh, ncomp, absurd):
    """sig: the type; the case variables are the first arguments. rest: names of the other
    non-hypothesis arguments. nh: number of hypotheses h0.. . absurd[i][why] = hypothesis names."""
    emit("pub %s : %s" % (name, sig))
    hs=["h%d"%i for i in range(nh)]
    facts="("+", ".join(hs)+")"
    lists=[pats(k,n) for (k,n) in cvars]
    for combo in itertools.product(*lists):
        ps=" ".join(p.replace("k_","k%d_"%i) for i,(p,_) in enumerate(combo))
        bad=[(i,why) for i,(p,why) in enumerate(combo) if why]
        line="%s %s %s %s =" % (name, ps, rest, " ".join(hs))
        if bad:
            i,why=bad[0]
            line+=" absurd (omega (%s))" % absurd[i][why]
        elif ncomp==1:
            line+=" omega %s" % facts
        else:
            line+="\n    (" + ", ".join(["omega %s" % facts]*ncomp) + ")"
        emit(line)
    emit("")

emit('''
-- ---- The packed flags through the loops: arithmetic, by cases of the small numbers

-- Luma. `VL`, `VA` are the packed left and above flags of the specification (`pack8`).''')
by_cases("ly_bit",
 "(yn lnz VL : ℕ) → yn < 4 → lnz ≡ VL % 16 * 257 / 2 ^ yn % 256 → VL < 256\n    → lnz % 2 ≡ VL / 2 ^ yn % 2",
 [('small',4)], "lnz VL", 3, 1, {0:{'big':"h0"}})
by_cases("lx_ctx",
 "(xn tnz VA : ℕ) → xn < 4 → tnz ≡ VA % 16 * 257 / 2 ^ xn % 256 → VA < 256\n    → tnz % 2 ≡ VA / 2 ^ xn % 2",
 [('small',4)], "tnz VA", 3, 1, {0:{'big':"h0"}})
by_cases("lx_top",
 "(xn tnz VA VA' nz : ℕ) → xn < 4 → tnz ≡ VA % 16 * 257 / 2 ^ xn % 256\n    → VA' + 2 ^ xn * (VA / 2 ^ xn % 2) ≡ VA + 2 ^ xn * nz → nz ≤ 1 → VA < 256 → VA' < 256\n    → (tnz / 2 + 128 * nz ≡ VA' % 16 * 257 / 2 ^ (xn + 1) % 256) × (VA' / 16 ≡ VA / 16) × (tnz / 2 < 128)",
 [('small',4)], "tnz VA VA' nz", 6, 3, {0:{'big':"h0"}})
by_cases("lx_left",
 "(yn lnz VL VL' nz : ℕ) → yn < 4 → lnz / 2 ≡ VL % 16 * 257 / 2 ^ yn % 256 / 2\n    → VL' + 2 ^ yn * (VL / 2 ^ yn % 2) ≡ VL + 2 ^ yn * nz → nz ≤ 1 → VL < 256 → VL' < 256\n    → (nz ≡ VL' / 2 ^ yn % 2) × (lnz / 2 ≡ VL' % 16 * 257 / 2 ^ yn % 256 / 2) × (VL' / 16 ≡ VL / 16)",
 [('small',4)], "lnz VL VL' nz", 6, 3, {0:{'big':"h0"}})
by_cases("ly_next",
 "(yn tnz l lnz VL VA : ℕ) → yn < 4 → tnz ≡ VA % 16 * 257 / 2 ^ 4 % 256 → l ≡ VL / 2 ^ yn % 2\n    → lnz / 2 ≡ VL % 16 * 257 / 2 ^ yn % 256 / 2 → VL < 256 → VA < 256\n    → (tnz / 16 ≡ VA % 16) × (lnz / 2 + 128 * l ≡ VL % 16 * 257 / 2 ^ (yn + 1) % 256) × (lnz / 2 < 128)\n      × (l ≤ 1)",
 [('small',4)], "tnz l lnz VL VA", 6, 4, {0:{'big':"h0"}})
by_cases("ly_done",
 "(yn lnz VL : ℕ) → yn ≤ 4 → 4 ≤ yn → lnz ≡ VL % 16 * 257 / 2 ^ yn % 256 → VL < 256\n    → lnz / 16 ≡ VL % 16",
 [('only',4)], "lnz VL", 4, 1, {0:{'big':"h0",'low':"h1"}})

emit('''-- Chroma: `chn` is 0 (U) or 2 (V); the two flags of the plane are the bits `4 + chn` and `5 + chn`.
-- The top flags in `tnz` after `xn` blocks of a row; `W` is `VA / 2 ^ (4 + chn)`.
abbrev pub CxT : (xn tnz W : ℕ) → Type 0
CxT zero tnz W = tnz % 4 ≡ W % 4
CxT (suc zero) tnz W = (tnz % 2 ≡ W / 2 % 2) × (tnz / 8 ≡ W % 2)
CxT (suc (suc n)) tnz W = tnz / 4 ≡ W % 4

-- The left flags in `lnz` after `yn` rows.
abbrev pub CyL : (chn yn VL : ℕ) → ℕ
CyL chn yn VL = (VL / 2 ^ (4 + chn) + 64 * (VL / 2 ^ (4 + chn) % 4)) / 2 ^ yn % 64
''')
E={0:{'odd':"h0",'big':"h1"}}
by_cases("cy_init",
 "(chn tnz lnz aN lN VL VA : ℕ) → chn % 2 ≡ 0 → chn ≤ 2\n    → tnz ≡ aN / 2 ^ (4 + chn) → lnz ≡ lN / 2 ^ (4 + chn)\n    → VA / 2 ^ (4 + chn) ≡ aN / 2 ^ (4 + chn) → VL / 2 ^ (4 + chn) ≡ lN / 2 ^ (4 + chn)\n    → aN < 256 → lN < 256 → VL < 256 → VA < 256\n    → (VA / 2 ^ (6 + chn) ≡ aN / 2 ^ (6 + chn)) × (VL / 2 ^ (6 + chn) ≡ lN / 2 ^ (6 + chn))\n      × (tnz % 4 ≡ VA / 2 ^ (4 + chn) % 4) × (tnz < 16) × (lnz ≡ CyL chn 0 VL)",
 [('even2',0)], "tnz lnz aN lN VL VA", 10, 5, E)
E2={0:{'odd':"h0",'big':"h1"},1:{'big':"h2"}}
by_cases("cy_bit",
 "(chn yn lnz VL : ℕ) → chn % 2 ≡ 0 → chn ≤ 2 → yn < 2 → lnz ≡ CyL chn yn VL → VL < 256\n    → lnz % 2 ≡ VL / 2 ^ (4 + chn + yn) % 2",
 [('even2',0),('small',2)], "lnz VL", 5, 1, E2)
# cx_ctx, cx_top: CxT in hypotheses: a pair for xn = 1, so the facts differ by clause; written by hand below.
def cx_clauses(name, sig, rest, nh, cxt_index, concl):
    """clauses over chn in {0,2} and xn in {0,1}; hypothesis cxt_index is CxT xn .."""
    emit("pub %s : %s" % (name, sig))
    hs=["h%d"%i for i in range(nh)]
    for (cp,cwhy) in pats('even2',0):
        for (xp,xwhy) in pats('small',2):
            line="%s %s %s %s %s =" % (name, cp, xp.replace("k_","j_"), rest, " ".join(hs))
            if cwhy: line+=" absurd (omega (%s))" % {'odd':'h0','big':'h1'}[cwhy]
            elif xwhy: line+=" absurd (omega (h2))"
            else:
                xn = 0 if xp=="zero" else 1
                fl=[h for i,h in enumerate(hs) if i!=cxt_index]
                fl += (["h%d"%cxt_index] if xn==0 else ["h%d.0"%cxt_index,"h%d.1"%cxt_index])
                facts="("+", ".join(fl)+")"
                line+="\n    "+concl(xn,facts)
            emit(line)
    emit("")
cx_clauses("cx_ctx",
 "(chn xn tnz VA : ℕ) → chn % 2 ≡ 0 → chn ≤ 2 → xn < 2 → CxT xn tnz (VA / 2 ^ (4 + chn)) → VA < 256\n    → tnz % 2 ≡ VA / 2 ^ (4 + chn + xn) % 2",
 "tnz VA", 5, 3, lambda xn,f: "omega %s" % f)
cx_clauses("cx_top",
 "(chn xn tnz VA VA' nz out_t aN : ℕ) → chn % 2 ≡ 0 → chn ≤ 2 → xn < 2\n    → CxT xn tnz (VA / 2 ^ (4 + chn)) → tnz < 16\n    → VA' + 2 ^ (4 + chn + xn) * (VA / 2 ^ (4 + chn + xn) % 2) ≡ VA + 2 ^ (4 + chn + xn) * nz → nz ≤ 1\n    → VA < 256 → VA' < 256 → out_t ≡ VA % 2 ^ (4 + chn) → VA / 2 ^ (6 + chn) ≡ aN / 2 ^ (6 + chn)\n    → CxT (xn + 1) (tnz / 2 + 8 * nz) (VA' / 2 ^ (4 + chn)) × (tnz / 2 + 8 * nz < 16)\n      × (out_t ≡ VA' % 2 ^ (4 + chn)) × (VA' / 2 ^ (6 + chn) ≡ aN / 2 ^ (6 + chn)) × (tnz / 2 < 8)",
 "tnz VA VA' nz out_t aN", 11, 3,
 lambda xn,f: ("((omega %s, omega %s), omega %s, omega %s, omega %s, omega %s)" % (f,f,f,f,f,f)) if xn==0 else ("(omega %s, omega %s, omega %s, omega %s, omega %s)" % (f,f,f,f,f)))
by_cases("cx_left",
 "(chn yn lnz VL VL' nz out_l lN : ℕ) → chn % 2 ≡ 0 → chn ≤ 2 → yn < 2\n    → lnz / 2 ≡ CyL chn yn VL / 2\n    → VL' + 2 ^ (4 + chn + yn) * (VL / 2 ^ (4 + chn + yn) % 2) ≡ VL + 2 ^ (4 + chn + yn) * nz → nz ≤ 1\n    → VL < 256 → VL' < 256 → out_l ≡ VL % 2 ^ (4 + chn) → VL / 2 ^ (6 + chn) ≡ lN / 2 ^ (6 + chn)\n    → (nz ≡ VL' / 2 ^ (4 + chn + yn) % 2) × (lnz / 2 ≡ CyL chn yn VL' / 2) × (out_l ≡ VL' % 2 ^ (4 + chn))\n      × (VL' / 2 ^ (6 + chn) ≡ lN / 2 ^ (6 + chn))",
 [('even2',0),('small',2)], "lnz VL VL' nz out_l lN", 10, 4, E2)
by_cases("cy_next",
 "(chn yn tnz l lnz VL VA : ℕ) → chn % 2 ≡ 0 → chn ≤ 2 → yn < 2\n    → tnz / 4 ≡ VA / 2 ^ (4 + chn) % 4 → tnz < 16 → l ≡ VL / 2 ^ (4 + chn + yn) % 2\n    → lnz / 2 ≡ CyL chn yn VL / 2 → VL < 256\n    → (tnz / 4 % 4 ≡ VA / 2 ^ (4 + chn) % 4) × (tnz / 4 < 4) × (lnz / 2 + 32 * l ≡ CyL chn (yn + 1) VL)\n      × (lnz / 2 < 32) × (l ≤ 1)",
 [('even2',0),('small',2)], "tnz l lnz VL VA", 8, 5, E2)
by_cases("ch_next",
 "(chn tnz lnz out_t out_l VL VA aN lN : ℕ) → chn % 2 ≡ 0 → chn ≤ 2\n    → out_t ≡ VA % 2 ^ (4 + chn) → out_l ≡ VL % 2 ^ (4 + chn) → tnz % 4 ≡ VA / 2 ^ (4 + chn) % 4 → tnz < 4\n    → lnz ≡ CyL chn 2 VL → VA / 2 ^ (6 + chn) ≡ aN / 2 ^ (6 + chn) → VL / 2 ^ (6 + chn) ≡ lN / 2 ^ (6 + chn)\n    → VL < 256 → VA < 256\n    → (out_t + tnz * 2 ^ (4 + chn) ≡ VA % 2 ^ (4 + (chn + 2)))\n      × (out_l + lnz / 16 * 2 ^ (4 + chn) ≡ VL % 2 ^ (4 + (chn + 2)))\n      × (VA / 2 ^ (4 + (chn + 2)) ≡ aN / 2 ^ (4 + (chn + 2)))\n      × (VL / 2 ^ (4 + (chn + 2)) ≡ lN / 2 ^ (4 + (chn + 2)))\n      × (out_t < 2 ^ (4 + chn)) × (out_l < 2 ^ (4 + chn)) × (lnz < 256)",
 [('even2',0)], "tnz lnz out_t out_l VL VA aN lN", 11, 7, E)
by_cases("ch_done",
 "(chn out VV : ℕ) → chn ≤ 4 → 4 ≤ chn → out ≡ VV % 2 ^ (4 + chn) → VV < 256 → out ≡ VV",
 [('only',4)], "out VV", 4, 1, {0:{'big':"h0",'low':"h1"}})
emit('''-- `out_t_nz |= (tnz << 4) << ch` and `out_l_nz |= (lnz & 0xf0) << ch`.
pub or_t : (chn out_t tnz : ℕ) → chn % 2 ≡ 0 → chn ≤ 2 → out_t < 2 ^ (4 + chn) → tnz < 4
    → bit_or out_t (tnz * 2 ^ 4 % 2 ^ 32 * 2 ^ chn % 2 ^ 32) ≡ out_t + tnz * 2 ^ (4 + chn)''')
for (cp,cwhy) in pats('even2',0):
    if cwhy: emit("or_t %s out_t tnz h0 h1 h2 h3 = absurd (omega (%s))" % (cp, {'odd':'h0','big':'h1'}[cwhy]))
    else:
        c = 0 if cp=="zero" else 2
        emit('''or_t %s out_t tnz h0 h1 h2 h3 =
    let whole : tnz * 2 ^ 4 %% 2 ^ 32 * 2 ^ %d %% 2 ^ 32 ≡ tnz * 2 ^ %d = omega (h3) in
    let sum : tnz * 2 ^ %d + out_t ≡ out_t + tnz * 2 ^ %d = omega in
    ap (λ x. bit_or out_t x) whole ∙ bit_or_comm out_t (tnz * 2 ^ %d) ∙ mul-two-pow-bit_or %d tnz out_t h2 ∙ sum''' % (cp, c, 4+c, 4+c, 4+c, 4+c, 4+c))
emit('''
pub or_l : (chn out_l lnz : ℕ) → chn % 2 ≡ 0 → chn ≤ 2 → out_l < 2 ^ (4 + chn) → lnz < 256
    → bit_or out_l (bit_and lnz 240 * 2 ^ chn % 2 ^ 32) ≡ out_l + lnz / 16 * 2 ^ (4 + chn)''')
for (cp,cwhy) in pats('even2',0):
    if cwhy: emit("or_l %s out_l lnz h0 h1 h2 h3 = absurd (omega (%s))" % (cp, {'odd':'h0','big':'h1'}[cwhy]))
    else:
        c = 0 if cp=="zero" else 2
        emit('''or_l %s out_l lnz h0 h1 h2 h3 =
    let whole : lnz / 16 * 16 * 2 ^ %d %% 2 ^ 32 ≡ lnz / 16 * 2 ^ %d = omega (h3) in
    let sum : lnz / 16 * 2 ^ %d + out_l ≡ out_l + lnz / 16 * 2 ^ %d = omega in
    ap (λ x. bit_or out_l (x * 2 ^ %d %% 2 ^ 32)) (and240 lnz h3) ∙ ap (λ x. bit_or out_l x) whole
    ∙ bit_or_comm out_l (lnz / 16 * 2 ^ %d) ∙ mul-two-pow-bit_or %d (lnz / 16) out_l h2 ∙ sum''' % (cp, c, 4+c, 4+c, 4+c, c, 4+c, 4+c))
emit("")
open(R+'runs_tmp/P8/gen/Residuals.part2','w').write("\n".join(out)+"\n")
