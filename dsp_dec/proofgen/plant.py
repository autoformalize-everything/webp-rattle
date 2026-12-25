#!/usr/bin/env python3
"""Plants one bug at a time in wip/dsp_dec, builds, and restores. Log: runs_tmp/P7b/plant.log.

While it runs it owns wip/dsp_dec and the P7b build."""
import re
import subprocess
import sys

SRC = 'wip/dsp_dec/src/dec.rt'
WITNESS = 'wip/dsp_dec/specs/Witness.antt'

# (file, function or None, old text, new text, what)
BUGS = [
    (SRC, 've4_c', 'avg3(dst[top] as i32, dst[top + 1] as i32, dst[top + 2] as i32)',
     'avg3(dst[top + 1] as i32, dst[top] as i32, dst[top + 2] as i32)', 'VE4: second value, first two AVG3 arguments swapped'),
    (SRC, 've4_c', 'dst[off + i * BPS + k] = vals[k];', 'dst[off + i * BPS + k] = vals[i];', 'VE4: vals[i] for vals[k]'),
    (SRC, 've4_c', 'dst[off + i * BPS + k] = vals[k];', 'dst[off + k * BPS + i] = vals[k];', 'VE4: rows and columns exchanged'),
    (SRC, 'he4_c', 'fill(dst, off + 1 * BPS, avg3(b_, c_, d_), 4);', 'fill(dst, off + 1 * BPS, avg3(c_, b_, d_), 4);',
     'HE4: row 1, first two AVG3 arguments swapped'),
    (SRC, 'he4_c', 'fill(dst, off + 3 * BPS, avg3(d_, e_, e_), 4);', 'fill(dst, off + 3 * BPS, avg3(d_, e_, e_), 3);',
     'HE4: last row of 3 bytes'),
    (SRC, 'he4_c', 'let e_ = dst[off + 3 * BPS - 1] as i32;', 'let e_ = dst[off + 2 * BPS - 1] as i32;', 'HE4: E read from row 2'),
    (SRC, 'rd4_c', 'dst_xy(dst, off, 1, 2, v);', 'dst_xy(dst, off, 2, 1, v);', 'RD4: DST(1, 2) written at (2, 1)'),
    (SRC, 'rd4_c', 'let v = avg3(a_, x_, i_);', 'let v = avg3(x_, a_, i_);', 'RD4: first two AVG3 arguments swapped'),
    (SRC, 'ld4_c', 'dst_xy(dst, off, 3, 3, avg3(g_, h_, h_));', 'dst_xy(dst, off, 3, 3, avg3(g_, g_, h_));', 'LD4: AVG3(G, G, H) for AVG3(G, H, H)'),
    (SRC, 'ld4_c', 'let h_ = dst[off + 7 - BPS] as i32;', 'let h_ = dst[off + 6 - BPS] as i32;', 'LD4: H read from above[6]'),
    (SRC, 'ld4_c', 'dst_xy(dst, off, 2, 1, v);', 'dst_xy(dst, off, 2, 2, v);', 'LD4: DST(2, 1) written at (2, 2)'),
    (SRC, 'vr4_c', 'dst_xy(dst, off, 0, 3, avg3(k_, j_, i_));', 'dst_xy(dst, off, 0, 3, avg3(j_, k_, i_));', 'VR4: first two AVG3 arguments swapped'),
    (SRC, 'vr4_c', 'let v = avg2(a_, b_);', 'let v = avg2(a_, c_);', 'VR4: AVG2(A, C) for AVG2(A, B)'),
    (SRC, 'vl4_c', 'dst_xy(dst, off, 3, 2, avg3(e_, f_, g_));\n    dst_xy(dst, off, 3, 3, avg3(f_, g_, h_));',
     'dst_xy(dst, off, 3, 2, avg3(f_, g_, h_));\n    dst_xy(dst, off, 3, 3, avg3(e_, f_, g_));', 'VL4: the last two values exchanged'),
    (SRC, 'vl4_c', 'dst_xy(dst, off, 0, 1, avg3(a_, b_, c_));', 'dst_xy(dst, off, 0, 1, avg3(b_, a_, c_));', 'VL4: first two AVG3 arguments swapped'),
    (SRC, 'hu4_c', 'let v = l_ as u8;', 'let v = k_ as u8;', 'HU4: K for L in the last row'),
    (SRC, 'hu4_c', 'dst_xy(dst, off, 1, 0, avg3(i_, j_, k_));', 'dst_xy(dst, off, 0, 1, avg3(i_, j_, k_));', 'HU4: DST(1, 0) written at (0, 1)'),
    (SRC, 'hd4_c', 'dst_xy(dst, off, 1, 3, avg3(l_, k_, j_));', 'dst_xy(dst, off, 1, 3, avg3(k_, l_, j_));', 'HD4: first two AVG3 arguments swapped'),
    (SRC, 'hd4_c', 'let v = avg2(j_, i_);', 'let v = avg2(k_, i_);', 'HD4: AVG2(K, I) for AVG2(J, I)'),
    (SRC, 'vp8_pred_luma4', '4 => rd4_c(dst, off),', '4 => ld4_c(dst, off),', 'VP8PredLuma4: mode 4 calls LD4'),
    (SRC, 'vp8_pred_luma4', '8 => hd4_c(dst, off),\n        9 => hu4_c(dst, off),', '8 => hu4_c(dst, off),\n        9 => hd4_c(dst, off),',
     'VP8PredLuma4: modes 8 and 9 exchanged'),
    (SRC, 'vp8_pred_luma4', '5 => vr4_c(dst, off),', '5 => vl4_c(dst, off),', 'VP8PredLuma4: mode 5 calls VL4'),
    (SRC, 'avg2', '((a + b + 1) >> 1) as u8', '((a + b) >> 1) as u8', 'AVG2 without its rounding'),
    (WITNESS, None, '131 0 ≡ 191', '131 0 ≡ 190', 'witness: the specification\'s value at off = 32, LD4, 190 for 191'),
    (WITNESS, None, '(vl4_cells (code_edges edge_witness 32))) 131 0 ≡ 0', '(vl4_cells (code_edges edge_witness 32))) 131 0 ≡ 64',
     'witness: the code\'s value at off = 32, VL4, 64 for 0'),
]


def build():
    out = subprocess.run(['tools/b.sh', 'build', '//wip/dsp_dec'], env={**__import__('os').environ, 'WHO': 'P7b'},
                         capture_output=True, text=True).stdout
    verdict = out.strip().splitlines()[-1]
    errors = [l for l in out.splitlines() if l.startswith('error')]
    return verdict, errors


def main():
    only = sys.argv[1:]
    log = open('runs_tmp/P7b/plant.log', 'a')

    def say(text):
        print(text, flush=True)
        log.write(text + '\n')
        log.flush()

    refused = 0
    for n, (path, function, old, new, what) in enumerate(BUGS, 1):
        if only and str(n) not in only:
            continue
        good = open(path).read()
        if function:
            start = good.index('fn %s(' % function)
            end = good.index('\n}\n', start)
            body = good[start:end]
            assert body.count(old) == 1, (n, what, body.count(old))
            bad = good[:start] + body.replace(old, new) + good[end:]
        else:
            assert good.count(old) == 1, (n, what, good.count(old))
            bad = good.replace(old, new)
        try:
            open(path, 'w').write(bad)
            verdict, errors = build()
        finally:
            open(path, 'w').write(good)
        ok = verdict != 'exit 0'
        refused += ok
        say('%2d. %s: %s [%s]' % (n, what, 'REFUSED' if ok else 'ACCEPTED (!)', verdict))
        for e in errors[:2]:
            say('      ' + e[:260])
    verdict, errors = build()
    say('restored: %s; %d refused' % (verdict, refused))


main()
