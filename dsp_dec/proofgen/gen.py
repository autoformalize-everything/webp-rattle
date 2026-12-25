#!/usr/bin/env python3
"""Generates the per-predictor text for wip/dsp_dec/specs/Luma4.antt and wip/dsp_dec/proofs/Luma4.antt.

Input: the goal dumps runs_tmp/P7b/dev.NAME.out (`b.sh run //wip/dsp_dec:dsp_dec.dev -- --only dec-NAME`
with the function's `ensures` in place and no answer), from which the names of the facts and what each
call was given are read; and the table SPEC below, transcribed from spec_vp8/specs/Predict.antt
(`predict4x4_vals`). A wrong table only makes the build fail.

Usage: gen.py specs | proofs
"""
import re
import sys

HERE = 'runs_tmp/P7b/'


def A(k):
    return k + 1


def L(k):
    return 9 + k


def avg3(x, y, z):
    return ('3', x, y, z)


def avg2(x, y):
    return ('2', x, y)


def spec_vals(mode):
    if mode == 2:
        v = [avg3(A(-1), A(0), A(1)), avg3(A(0), A(1), A(2)), avg3(A(1), A(2), A(3)), avg3(A(2), A(3), A(4))]
        return v * 4
    if mode == 3:
        r = [avg3(A(-1), L(0), L(1)), avg3(L(0), L(1), L(2)), avg3(L(1), L(2), L(3)), avg3(L(2), L(3), L(3))]
        return [r[i // 4] for i in range(16)]
    if mode == 4:
        p = [avg3(A(i), A(i + 1), A(i + 2)) for i in range(6)] + [avg3(A(6), A(7), A(7))]
        return [p[i] for i in [0, 1, 2, 3, 1, 2, 3, 4, 2, 3, 4, 5, 3, 4, 5, 6]]
    if mode == 5:
        p = [avg3(L(0), A(-1), A(0)), avg3(A(-1), A(0), A(1)), avg3(A(0), A(1), A(2)), avg3(A(1), A(2), A(3)),
             avg3(L(1), L(0), A(-1)), avg3(L(2), L(1), L(0)), avg3(L(3), L(2), L(1))]
        return [p[i] for i in [0, 1, 2, 3, 4, 0, 1, 2, 5, 4, 0, 1, 6, 5, 4, 0]]
    if mode == 6:
        p = [avg2(A(-1), A(0)), avg2(A(0), A(1)), avg2(A(1), A(2)), avg2(A(2), A(3)),
             avg3(L(0), A(-1), A(0)), avg3(A(-1), A(0), A(1)), avg3(A(0), A(1), A(2)), avg3(A(1), A(2), A(3)),
             avg3(L(1), L(0), A(-1)), avg3(L(2), L(1), L(0))]
        return [p[i] for i in [0, 1, 2, 3, 4, 5, 6, 7, 8, 0, 1, 2, 9, 4, 5, 6]]
    if mode == 7:
        p = [avg2(A(0), A(1)), avg2(A(1), A(2)), avg2(A(2), A(3)), avg2(A(3), A(4)),
             avg3(A(0), A(1), A(2)), avg3(A(1), A(2), A(3)), avg3(A(2), A(3), A(4)), avg3(A(3), A(4), A(5)),
             avg3(A(4), A(5), A(6)), avg3(A(5), A(6), A(7))]
        return [p[i] for i in [0, 1, 2, 3, 4, 5, 6, 7, 1, 2, 3, 8, 5, 6, 7, 9]]
    if mode == 8:
        p = [avg2(L(0), A(-1)), avg3(L(0), A(-1), A(0)), avg3(A(-1), A(0), A(1)), avg3(A(0), A(1), A(2)),
             avg2(L(1), L(0)), avg3(L(1), L(0), A(-1)), avg2(L(2), L(1)), avg3(L(2), L(1), L(0)),
             avg2(L(3), L(2)), avg3(L(3), L(2), L(1))]
        return [p[i] for i in [0, 1, 2, 3, 4, 5, 0, 1, 6, 7, 4, 5, 8, 9, 6, 7]]
    if mode == 9:
        p = [avg2(L(0), L(1)), avg3(L(0), L(1), L(2)), avg2(L(1), L(2)), avg3(L(1), L(2), L(3)),
             avg2(L(2), L(3)), avg3(L(2), L(3), L(3)), ('1', L(3))]
        return [p[i] for i in [0, 1, 2, 3, 2, 3, 4, 5, 4, 5, 6, 6, 6, 6, 6, 6]]
    raise ValueError(mode)


# function, the specification's mode, whether the contract has the hypothesis `33 ≤ off`
DIAGONAL = [('rd4_c', 5, False), ('vr4_c', 6, False), ('ld4_c', 4, True), ('vl4_c', 7, True),
            ('hd4_c', 8, False), ('hu4_c', 9, False)]

# The index of a read as the dump prints it -> which edge byte it is.
EDGE_AT = {
    '(args.off - 1) - 32': 0, 'args.off - 32': 1, '(args.off + 1) - 32': 2, '(args.off + 2) - 32': 3,
    '(args.off + 3) - 32': 4, '(args.off + 4) - 32': 5, '(args.off + 5) - 32': 6, '(args.off + 6) - 32': 7,
    '(args.off + 7) - 32': 8, 'args.off - 1': 9, '(args.off + 32) - 1': 10, '(args.off + (2 * 32)) - 1': 11,
    '(args.off + (3 * 32)) - 1': 12,
}
# .. and where the specification reads that byte.
PLACE = ['p - 32 - 1'] + ['p - 32 - 1 + %d' % k for k in range(1, 9)] + ['p - 1', 'p - 1 + 32', 'p - 1 + 64',
                                                                         'p - 1 + 96']


def parse(name):
    """The steps of the function, from its dump."""
    reads = {}      # element fact -> edge
    ints = []       # (variable fact, element fact)
    edge_of = {}    # variable fact -> edge
    values = []     # (fact, kind, [variable facts])
    cells = []      # (row, column, value fact), in the code's order
    subs = []
    last = None
    for line in open(HERE + 'dev.%s.out' % name):
        line = line.strip()
        m = re.match(r'(sub(?:-\d+)?) : \{ passed', line)
        if m:
            subs.append(m.group(1))
        m = re.match(r'(element-dst(?:-\d+)?) : \{ value : ℕ; is : get_elem\? args\.dst\.old (.*) ≡ Some', line)
        if m:
            index = m.group(2)
            if index.startswith('(') and index.endswith(')'):
                index = index[1:-1]
            reads[m.group(1)] = EDGE_AT[index]
        m = re.match(r'(\w+_) : \{ result : ℤ; is : \w+\.result ≡ pos (element-dst(?:-\d+)?)\.value', line)
        if m:
            ints.append((m.group(1), m.group(2)))
            edge_of[m.group(1)] = reads[m.group(2)]
        m = re.match(r'(avg3[-\w]*) : .* where a = (\w+)\.result, b = (\w+)\.result, c = (\w+)\.result, result', line)
        if m:
            values.append((m.group(1), '3', [m.group(2), m.group(3), m.group(4)]))
        m = re.match(r'(avg2[-\w]*) : .* where a = (\w+)\.result, b = (\w+)\.result, result', line)
        if m:
            values.append((m.group(1), '2', [m.group(2), m.group(3)]))
        m = re.match(r'(v) : \{ result : ℕ; is : v\.result ≡ \(converted truncating .* (\w+)\.result\)\.result', line)
        if m:
            values.append((m.group(1), '1', [m.group(2)]))
        m = re.match(r'(dst_xy(?:-\d+)?) : .* x = (\d), y = (\d), v = ([-\w]+)\.result', line)
        if m:
            cells.append((int(m.group(3)), int(m.group(2)), m.group(4), m.group(1)))
            last = m.group(1)
    assert len(cells) == 16, (name, len(cells))
    assert sorted((r, c) for r, c, _, _ in cells) == [(r, c) for r in range(4) for c in range(4)], name
    return dict(reads=reads, ints=ints, edge_of=edge_of, values=values, cells=cells, subs=subs, last=last)


def term(kind, edges):
    return 'a%s %s' % (kind, ' '.join('(e %d)' % k for k in edges))


def wrap(items, indent, width=118):
    lines, cur = [], ''
    for i, item in enumerate(items):
        piece = item + (',' if i + 1 < len(items) else '')
        if cur and len(indent) + len(cur) + 1 + len(piece) > width:
            lines.append(indent + cur)
            cur = piece
        else:
            cur = (cur + ' ' + piece) if cur else piece
    lines.append(indent + cur)
    return '\n'.join(lines)


def gen_specs():
    out = []
    for name, mode, _ in DIAGONAL:
        f = parse(name)
        short = name[:-2]
        expr = {fact: (kind, [f['edge_of'][a] for a in args]) for fact, kind, args in f['values']}
        port = {(r, c): expr[v] for r, c, v, _ in f['cells']}
        out.append('-- `%s`: its sixteen `DST(x, y) = ..`, in its order, as (row, column, value).' % name.upper().replace('_C', '_C'))
        out.append('abbrev pub %s_cells : (e : ℕ → ℕ) → List Cell' % short)
        out.append('%s_cells e =' % short)
        items = ['(%d, %d, %s)' % (r, c, term(*expr[v])) for r, c, v, _ in f['cells']]
        text = wrap(items, '      ')
        out.append('    [ ' + text.lstrip() + ' ]')
        out.append('')
        out.append('pub %s_vals : (e : ℕ → ℕ) → rows (predict4x4_vals (edge_list e) %d) ≡ sort (%s_cells e)' % (short, mode, short))
        out.append('unfolding predict4x4_vals')
        out.append('%s_vals e =' % short)
        spec = spec_vals(mode)
        items = []
        for r in range(4):
            for c in range(4):
                s = spec[4 * r + c]
                kind, edges = port[(r, c)]
                if (kind, *edges) == s:
                    lemma = 's%s' % kind
                elif (kind, *reversed(edges)) == s:
                    lemma = 's%sr' % kind
                else:
                    raise SystemExit('%s: cell (%d, %d): the code has %r, the specification %r' % (name, r, c, (kind, edges), s))
                items.append('(%d, %d, %s %s t)' % (r, c, lemma, ' '.join('(e %d)' % k for k in s[1:])))
        text = wrap(items, '        ')
        out.append('    λ t.')
        out.append('      [ ' + text.lstrip() + ' ]')
        out.append('')
    return '\n'.join(out)


# .. and where the code reads it (`code_edges`).
CODE_PLACE = ['p - 1 - 32', 'p - 32'] + ['p + %d - 32' % k for k in range(1, 8)] + ['p - 1', 'p + 32 - 1', 'p + 64 - 1',
                                                                                 'p + 96 - 1']


def gen_proofs():
    out = []
    for name, mode, hyp in DIAGONAL:
        f = parse(name)
        short = name[:-2]
        goal = 'dec-%s-returns' % name + ('-clause-exact' if hyp else '')
        out.append('pub %s {𝓁} : %s-goal {𝓁}' % (goal, goal))
        out.append('%s known =' % goal)
        out.append('    let old = known.args.dst.old in')
        out.append('    let p = known.args.off in')
        if hyp:
            # The clause without a hypothesis: the bytes where the code reads them.
            out.append('    let e = code_edges old p in')
        else:
            out.append('    let e = edges_of old p in')
            bound = 33 if 0 in f['reads'].values() else 1
            out.append('    let room : %d ≤ p =' % bound)
            out.append(wrap(['omega (' + 'known.%s.passed' % f['subs'][0]] + ['known.%s.passed' % s for s in f['subs'][1:-1]]
                            + ['known.%s.passed) in' % f['subs'][-1]], '        '))
        for var, element in f['ints']:
            k = f['reads'][element]
            out.append('    let %s : known.%s.result ≡ pos (e %d) =' % (var, var, k))
            if hyp:
                out.append('        edge_is old _ (%s) _ _ known.%s.is known.%s.is refl in' % (CODE_PLACE[k], var, element))
            else:
                out.append('        edge_is old _ (%s) _ _ known.%s.is known.%s.is (omega room) in' % (PLACE[k], var, element))
        names = {}
        for n, (fact, kind, args) in enumerate(f['values']):
            v = 'v%d' % (n + 1)
            names[fact] = v
            edges = [f['edge_of'][a] for a in args]
            if kind == '1':
                out.append('    let %s : known.%s.result ≡ %s = known.%s.is ∙ ap low_byte %s in' % (v, fact, term(kind, edges), fact, args[0]))
            else:
                out.append('    let %s : known.%s.result ≡ %s =' % (v, fact, term(kind, edges)))
                blanks = ' '.join(['_'] * (2 * len(args) + 1))
                out.append('        avg%s_is %s known.%s.ensures.value %s in' % (kind, blanks, fact, ' '.join(args)))
        prev = None
        for n, (r, c, v, fact) in enumerate(f['cells']):
            w = 'w%d' % (n + 1)
            start = '[] _ _ %d %d _ _ (no_writes old p)' % (r, c) if prev is None else '_ _ _ %d %d _ _ %s' % (r, c, prev)
            out.append('    let %s = put_next old p %s known.%s.ensures.value %s in' % (w, start, fact, names[v]))
            prev = w
        if hyp:
            out.append('    known.end-dst ∙ %s' % prev)
            out.append('')
            spec = 'dec-%s-returns-clause-spec' % name
            out.append('pub %s {𝓁} : %s-goal {𝓁}' % (spec, spec))
            out.append('%s known room =' % spec)
            out.append('    let old = known.args.dst.old in')
            out.append('    let p = known.args.off in')
            out.append('    %s known ∙ ap (λ e. writes_xy old p (%s_cells e)) (code_edges_are old p room)' % (goal, short))
            out.append('    ∙ luma4_is old p %d (%s_cells (edges_of old p)) (%s_vals (edges_of old p)) refl' % (mode, short, short))
        else:
            out.append('    known.end-dst ∙ %s ∙ luma4_is old p %d (%s_cells e) (%s_vals e) refl' % (prev, mode, short, short))
        out.append('')
    return '\n'.join(out)


if __name__ == '__main__':
    print({'specs': gen_specs, 'proofs': gen_proofs}[sys.argv[1]]())
