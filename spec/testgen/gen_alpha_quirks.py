#!/usr/bin/env python3
"""Writes spec/proofs/AlphaQuirksTests.antt: `refl` tests that pin the field `alpha_flag` of
`Quirks` (specs/AnimQuirks.antt, specs/DecodeQuirks.antt) to libwebp and to the specification.

The files are those of findings/container/ (five still images), one small animation and one
lossy still written here. Expected values:
* libwebp mode: `tools/ref_decode info FILE`, which prints libwebp's `WebPGetFeatures`;
* exact mode: the Lean specification, `webp-lean info FILE` (`hasAlpha`).

Run: uv run --no-project spec/testgen/gen_alpha_quirks.py [OUT.antt]
(scratch files go to runs_tmp/P16/testgen/)."""
import os, re, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from testgen import antt_list, wrap
ROOT = os.path.normpath(os.path.join(HERE, '../..'))
TMP = os.path.join(ROOT, 'runs_tmp/P16/testgen')
os.makedirs(TMP, exist_ok=True)
REF = os.path.join(ROOT, 'tools/ref_decode')
LEAN = os.path.join(ROOT, '../webp-lean/.lake/build/bin/webp-lean')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'spec/proofs/AlphaQuirksTests.antt')
tag = lambda s: int.from_bytes(s.ljust(4).encode(), 'little')
VP8, VP8L, ALPH, ANIM, ANMF = (tag(s) for s in ('VP8', 'VP8L', 'ALPH', 'ANIM', 'ANMF'))

def read_info(path):
    out = os.path.join(TMP, os.path.basename(path) + '.info')
    subprocess.run([REF, 'info', path, out], check=True)
    h = open(out).read().split()
    assert h[0] == 'OK', (path, h)
    w, ht, alpha, anim = (int(x) for x in h[1:5])
    r = subprocess.run([LEAN, 'info', path], capture_output=True, text=True, check=True).stdout
    g = lambda k: re.search(rf'^{k}: (\w+)$', r, re.M).group(1)
    assert (int(g('width')), int(g('height')), g('animated') == 'true') == (w, ht, anim == 1)
    return w, ht, bool(anim), bool(alpha), g('hasAlpha') == 'true'

def parse(d, p, stop):
    out = []
    while p < stop:
        n = int.from_bytes(d[p + 4:p + 8], 'little')
        out.append((int.from_bytes(d[p:p + 4], 'little'), p + 8, n)); p += 8 + n + (n & 1)
    assert p == stop
    return out
mk = lambda c: f'mk_chunk {c[0]} {c[1]} {c[2]}'
clist = lambda cs: '[ ' + ', '.join(map(mk, cs)) + ' ]' if cs else '[]'
opt = lambda c: 'None' if c is None else f'(Some ({mk(c)}))'
b = lambda v: 'true' if v else 'false'
g3 = lambda d, o: int.from_bytes(d[o:o + 3], 'little')
def seq(cs, stop, ind='        '):
    out = f'ChunkSeq.nil {stop}'
    for i in reversed(range(len(cs))):
        out = f'ChunkSeq.cons {cs[i][1] - 8} {stop} {clist(cs[i + 1:])}\n{ind}({out})'
    return out
def frame_data(alph, bits):
    return f'frame_data_none ({mk(bits)}) refl' if alph is None else f'frame_data_some ({mk(alph)}) ({mk(bits)}) refl refl'

def layout(d):
    """the layout and a term of type `Demux d layout`; AnTT checks both"""
    stop = 8 + int.from_bytes(d[4:8], 'little')
    cs = parse(d, 12, stop); x, rest = cs[0], cs[1:]
    vx = f'mk_vp8x {d[x[1]]} {g3(d, x[1] + 4) + 1} {g3(d, x[1] + 7) + 1}'
    rf = f'(record {{ riff = refl; webp = refl; size_max = omega; fits = omega;\n      chunks =\n        {seq(cs, stop)} }})'
    if not any(c[0] == ANMF for c in cs):
        alph, bits = (rest[0] if rest[0][0] == ALPH else None), rest[-1]
        assert rest == ([alph] if alph else []) + [bits]
        return (f'Layout.still (Some ({vx})) {opt(alph)} ({mk(bits)})',
                f'Demux.still ({mk(x)}) {clist(rest)} [] {opt(alph)} ({mk(bits)})\n      {rf}\n'
                f'      refl omega omega refl refl tt\n      ({frame_data(alph, bits)})')
    a, f = rest                              # one frame, one bitstream chunk
    assert (a[0], f[0]) == (ANIM, ANMF)
    sub = parse(d, f[1] + 16, f[1] + f[2]); bits, = sub
    fl = d[f[1] + 15]
    fr = (f'mk_frame {2 * g3(d, f[1])} {2 * g3(d, f[1] + 3)} {g3(d, f[1] + 6) + 1} {g3(d, f[1] + 9) + 1} {g3(d, f[1] + 12)} '
          f'{b(not fl >> 1 & 1)} {b(fl & 1)} None ({mk(bits)})')
    bg, loops = int.from_bytes(d[a[1]:a[1] + 4], 'little'), int.from_bytes(d[a[1] + 4:a[1] + 6], 'little')
    return (f'Layout.animated ({vx}) {bg} {loops} [ {fr} ]',
            f'Demux.animated ({mk(x)}) {clist(rest)} [] ({mk(a)}) [ {mk(f)} ]\n      [ {fr} ]\n      {rf}\n'
            f'      refl omega omega refl refl tt refl omega (cons-ne-nil _ _)\n'
            f'      (Frames.cons ({mk(f)})\n        ({fr})\n        [] []\n        (refl, omega,\n          ({clist(sub)},\n'
            f'            {seq(sub, f[1] + f[2], "            ")},\n            refl, {frame_data(None, bits)}, refl))\n       (Frames.nil))\n'
            f'      ((omega, omega), tt)')

DIR = os.path.join(ROOT, 'findings/container')
files = [
    ('alph_without_flag', 'alph-without-flag.webp', "'VP8 ' with an 'ALPH' chunk, alpha flag of 'VP8X' clear: the modes differ"),
    ('alph_with_flag', 'alph-with-flag.webp', 'the same file with the flag set: the modes agree'),
    ('flag_without_hint', 'flag-without-hint.webp', "'VP8L' with `alpha_is_used` 0, flag set: the modes differ"),
    ('hint_without_flag', 'hint-without-flag.webp', "'VP8L' with `alpha_is_used` 1, flag clear: the modes differ"),
    ('alph_before_vp8l', 'still-alph-before-vp8l.webp', "an 'ALPH' chunk before 'VP8L', `alpha_is_used` 0, flag clear: the modes differ, by the\n-- 'ALPH' chunk alone"),
]
data = {n: open(os.path.join(DIR, f), 'rb').read() for n, f, _ in files}
paths = {n: os.path.join(DIR, f) for n, f, _ in files}
# an animation whose only frame has `alpha_is_used` 1, with the alpha flag of 'VP8X' clear
ch = lambda t, p: t + struct.pack('<I', len(p)) + p + b'\0' * (len(p) & 1)
bits = [p for p in [data['hint_without_flag']]][0][38:68]
le3 = lambda v: v.to_bytes(3, 'little')
body = (b'WEBP' + ch(b'VP8X', bytes([2, 0, 0, 0]) + le3(15) + le3(15)) + ch(b'ANIM', struct.pack('<IH', 0, 1))
        + ch(b'ANMF', le3(0) * 2 + le3(15) * 2 + le3(10) + b'\0' + ch(b'VP8L', bits)))
files.append(('anim_hint_without_flag', 'anim-hint-without-flag.webp', "an animation, flag clear, whose frame has `alpha_is_used` 1: both modes report the flag"))
data['anim_hint_without_flag'] = b'RIFF' + struct.pack('<I', len(body)) + body
paths['anim_hint_without_flag'] = os.path.join(TMP, 'anim-hint-without-flag.webp')
open(paths['anim_hint_without_flag'], 'wb').write(data['anim_hint_without_flag'])

# a lossy still with the alpha flag and no 'ALPH' chunk: the flag counts by itself
af = data['alph_with_flag']
body = b'WEBP' + af[12:30] + af[442:]
files.append(('flag_without_alph', 'flag-without-alph.webp', "'VP8 ' without 'ALPH', flag set: both modes report the flag"))
data['flag_without_alph'] = b'RIFF' + struct.pack('<I', len(body)) + body
paths['flag_without_alph'] = os.path.join(TMP, 'flag-without-alph.webp')
open(paths['flag_without_alph'], 'wb').write(data['flag_without_alph'])

o = '''-- Tests of the field `alpha_flag` of `Quirks` (specs/AnimQuirks.antt, specs/DecodeQuirks.antt).
-- Written by spec/testgen/gen_alpha_quirks.py; do not edit by hand.
--
-- `lib_*`: the libwebp mode gives the width, height, has_animation and has_alpha that libwebp's
-- `WebPGetFeatures` reports for the file (`tools/ref_decode info`). That mode is not from RFC 9649.
-- `exact_*`: the exact mode gives what the Lean specification gives (`webp-lean info`).
-- `demux_*`: the file is well formed and has the layout the test uses.
-- Five files are in findings/container/; the animation and the last one are written by the
-- generator.

from RattleGenerated.Prelude use
    Bool, List, None, Option, Some, [], false, refl, true, ℕ, ◌≡◌, ◌∷◌
from Rattle.webp_spec.crate.proofs.ContainerTests use
    frame_data_none, frame_data_some, mk_chunk, mk_frame, mk_vp8x
from Rattle.webp_spec.specs.Alpha use alpha_defs
from Rattle.webp_spec.specs.Anim use anim_defs
from Rattle.webp_spec.specs.AnimQuirks use Quirks, anim_quirks_defs, libwebp_quirks, no_quirks
from Rattle.webp_spec.specs.Basic use RGBAImage
from Rattle.webp_spec.specs.Bits use le
from Rattle.webp_spec.specs.Container use ChunkSeq, Demux, Frames, Layout
from Rattle.webp_spec.specs.Decode use Output, decode_defs
from Rattle.webp_spec.specs.DecodeQuirks use decode_layout_with, decode_quirks_defs
from Rattle.webp_spec.specs.Lossless use lossless_defs
from std.List use cons-ne-nil, map, replicate

-- The 'VP8 ' decoder is not in this crate. The lossy files hold one 31 x 13 image; its
-- pixels do not matter here, only that it decodes to that size.
abbrev vp8_31_13 : List ℕ → Option RGBAImage
vp8_31_13 d = Some (record { width = 31; height = 13; rgba = replicate 1612 0 })

abbrev features : Option Output → Option (ℕ × ℕ × Bool × Bool)
features None = None
features (Some o) = Some (o.width, o.height, o.animated, o.has_alpha)

abbrev features_with : Quirks → List ℕ → Layout → Option (ℕ × ℕ × Bool × Bool)
features_with q d L = features (decode_layout_with q vp8_31_13 d L)

'''
for n, f, note in files:
    w, h, anim, lib, exact = read_info(paths[n])
    L, D = layout(data[n])
    print(f, (w, h, anim), 'libwebp', lib, 'specification', exact)
    U = 'unfolding decode_defs decode_quirks_defs alpha_defs anim_defs anim_quirks_defs lossless_defs'
    o += f'''-- ---- {f}: {note}.
abbrev {n} : List ℕ
{n} =
    {wrap(antt_list(list(data[n])))}

abbrev layout_{n} : Layout
layout_{n} =
    {L}

pub demux_{n} : Demux {n} layout_{n}
unfolding le
demux_{n} =
    {D}

pub lib_{n} : features_with libwebp_quirks {n} layout_{n} ≡ Some ({w}, {h}, {b(anim)}, {b(lib)})
{U}
lib_{n} = refl

pub exact_{n} : features_with no_quirks {n} layout_{n} ≡ Some ({w}, {h}, {b(anim)}, {b(exact)})
{U}
exact_{n} = refl

'''
open(OUT, 'w').write(o.rstrip() + '\n')
