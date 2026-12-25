#!/usr/bin/env python3
"""Writes spec/proofs/AlphaTests.antt: values of the Lean `WebP.Spec.Alpha` definitions, as `refl`
tests of specs/Alpha.antt. Run: python3 gen_alpha.py"""
import os, sys, struct, subprocess, tempfile, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testgen import *
from vp8l_enc import *

T, C = [], {}
lean_defs, antt_defs = '', ''
def t(name, antt, lean, comment=None):
    T.append((name, antt, lean))
    if comment:
        C[name] = comment
def D(name, bs):
    global lean_defs, antt_defs
    lean_defs += lean_bytes(name, bs)
    antt_defs += antt_bytes(name, bs)

TBL = [200, 13, 255, 0, 77, 128, 91, 254, 1, 60, 199, 33]
RAW9 = [250, 10, 3, 255, 128, 7, 100, 200, 90]
RAW8 = [5, 250, 250, 250, 1, 2, 3, 255]
D('tbl', TBL); D('raw9', RAW9); D('raw8', RAW8)

t('clip_values', 'map clip [ pos 0, pos 255, pos 256, negsuc 0, pos 300, negsuc 299, pos 128 ]',
  '([0, 255, 256, -1, 300, -300, 128] : List Int).map Alpha.clip')
for m in range(5):
    t(f'predictor_method{m}', f'map (predictor {m} 4 (λ j. get_or tbl j 0)) (range 12)',
      f'(List.range 12).map (Alpha.predictor {m} 4 (fun j => tbl.data.getD j 0 |>.toNat))',
      {0: 'a 4 x 3 plane whose reconstructed values are `tbl`: method 0 predicts 0', 1: 'the pixel on the left; in the left column, the one above',
       2: 'the pixel above; in the top row, the one on the left', 3: 'clip(A + B - C)', 4: 'a method above 3 is read as 3'}[m])
t('predictor_width_1', 'map (predictor 3 1 (λ j. get_or tbl j 0)) (range 5)', '(List.range 5).map (Alpha.predictor 3 1 (fun j => tbl.data.getD j 0 |>.toNat))')
t('predictor_width_0', 'map (predictor 1 0 (λ j. get_or tbl j 0)) (range 5)', '(List.range 5).map (Alpha.predictor 1 0 (fun j => tbl.data.getD j 0 |>.toNat))',
  'with width 0, x is i and y is 0')
for m in range(4):
    t(f'value_method{m}', f'map (value {m} 3 raw9) (range 10)', f'(List.range 10).map (Alpha.value {m} 3 raw9)',
      'pixel 9 is past the data, where the filtered value is 0' if m == 0 else None)
for m in range(4):
    t(f'unfilter_method{m}', f'unfilter {m} 3 3 raw9', f'Alpha.unfilter {m} 3 3 raw9')
t('unfilter_4x2', 'unfilter 3 4 2 raw8', 'Alpha.unfilter 3 4 2 raw8')
t('unfilter_2x4', 'unfilter 3 2 4 raw8', 'Alpha.unfilter 3 2 4 raw8')
t('unfilter_short', 'unfilter 1 3 4 raw9', 'Alpha.unfilter 1 3 4 raw9', 'the plane is larger than the data')
t('unfilter_empty', '[ unfilter 2 0 5 raw9, unfilter 2 5 0 raw9, unfilter 2 2 2 [] ]', '[Alpha.unfilter 2 0 5 raw9, Alpha.unfilter 2 5 0 raw9, Alpha.unfilter 2 2 2 ⟨#[]⟩]')

def dw(d, w, h):
    return (f'decode_with unfilter decode_stream {d} {w} {h}', f'Alpha.decodeWith Alpha.unfilter VP8L.decodeStream {d} {w} {h}')
for f in range(4):
    D(f'raw_f{f}', [f << 2] + RAW9)
    t(f'decode_with_raw_filter{f}', *dw(f'raw_f{f}', 3, 3), 'no compression: the header byte, then w * h bytes' if f == 0 else None)
D('raw_rsv', [0xf0 | (2 << 2)] + RAW9)
t('decode_with_reserved_bits', *dw('raw_rsv', 3, 3), 'the reserved bits and the preprocessing bits are ignored')
t('decode_with_raw_wrong_size', '[ ' + dw('raw_f1', 3, 2)[0] + ', ' + dw('raw_f1', 5, 2)[0] + ' ]', '[' + dw('raw_f1', 3, 2)[1] + ', ' + dw('raw_f1', 5, 2)[1] + ']')
t('decode_with_empty', dw('[]', 1, 1)[0], 'Alpha.decodeWith Alpha.unfilter VP8L.decodeStream ⟨#[]⟩ 1 1')
D('comp2', [2] + RAW9); D('comp3', [3] + RAW9)
t('decode_with_bad_compression', '[ ' + dw('comp2', 3, 3)[0] + ', ' + dw('comp3', 3, 3)[0] + ' ]', '[' + dw('comp2', 3, 3)[1] + ', ' + dw('comp3', 3, 3)[1] + ']')
# lossless: an image stream whose green channel is the filtered plane
def lossless_alph(f, w, h, greens, **kw):
    bw = BW(); bw.put(1 | (f << 2), 8); end_transforms(bw)
    put_spatial_image(bw, w, h, [lit(0xff000000 | g << 8) for g in greens], **kw)
    return bw.bytes()
for f in (0, 1, 3):
    D(f'll_f{f}', lossless_alph(f, 4, 2, RAW8, kind='normal'))
    t(f'decode_with_lossless_filter{f}', *dw(f'll_f{f}', 4, 2), 'lossless compression: the green channel of a 4 x 2 image stream' if f == 0 else None)
t('decode_with_lossless_wrong_size', dw('ll_f1', 4, 3)[0], dw('ll_f1', 4, 3)[1], 'the stream ends before 4 x 3 pixels')
D('ll_cut', lossless_alph(1, 4, 2, RAW8, kind='normal')[:6])
t('decode_with_lossless_cut', *dw('ll_cut', 4, 2))
t('decode_with_other_functions', 'decode_with (λ m w h raw. [ m, w, h, length raw ]) (λ d w h. Some [ 0x1234, length d ]) [ 0x0d, 7, 8 ] 5 6',
  'Alpha.decodeWith (fun m w h raw => ⟨#[m.toUInt8, w.toUInt8, h.toUInt8, raw.size.toUInt8]⟩) (fun d _ _ => .ok #[0x1234, d.size.toUInt32]) ⟨#[0x0d, 7, 8]⟩ 5 6',
  'the two functions are parameters: the method, the size and the green bytes reach them')

# ALPH chunks made by libwebp's encoder
CWEBP = '/var/data/diff-fuzz/webp/build/libwebp-tools/cwebp'
def chunk(webp, want):
    p = 12
    while p < len(webp):
        tag, size = webp[p:p + 4], struct.unpack('<I', webp[p + 4:p + 8])[0]
        if tag == want:
            return list(webp[p + 8:p + 8 + size])
        p += 8 + size + (size & 1)
    return None
def pam(w, h, rgba):
    return b'P7\nWIDTH %d\nHEIGHT %d\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n' % (w, h) + bytes(rgba)
rgba = [v for i in range(16) for v in (i * 15, 255 - i * 15, 128, (i * 37 + 5 * (i // 4)) % 256)]
seen = set()
for method in (0, 1):
    for filt in ('none', 'fast', 'best'):
        with tempfile.TemporaryDirectory() as d:
            open(d + '/in.pam', 'wb').write(pam(4, 4, rgba))
            subprocess.run([CWEBP, '-quiet', '-q', '50', '-alpha_method', str(method), '-alpha_filter', filt, '-exact', d + '/in.pam', '-o', d + '/out.webp'], check=True)
            bs = chunk(open(d + '/out.webp', 'rb').read(), b'ALPH')
        key = bytes(bs)
        if key in seen:
            continue
        seen.add(key)
        name = f'c_m{method}_{filt}'
        D(name, bs)
        t(f'decode_with_{name}', *dw(name, 4, 4), f'the ALPH chunk of cwebp -q 50 -alpha_method {method} -alpha_filter {filt} on a 4 x 4 image (header byte {bs[0]})')
expected = antt_list(rgba[3::4])
# larger planes, which cwebp does compress (header bit 0), with and without a filter
EXPECT2 = {}
for (w, h, fn, label) in [(8, 8, lambda x, y: 40 + 20 * x, 'hgrad'), (8, 4, lambda x, y: (10 + 30 * y) % 256, 'vgrad'), (6, 6, lambda x, y: (x * 40 + y * 7) % 256, 'diag')]:
    rgba2 = [v for y in range(h) for x in range(w) for v in (x * 30 % 256, y * 30 % 256, 128, fn(x, y))]
    for filt in ('none', 'best'):
        with tempfile.TemporaryDirectory() as d:
            open(d + '/in.pam', 'wb').write(pam(w, h, rgba2))
            subprocess.run([CWEBP, '-quiet', '-q', '50', '-alpha_method', '1', '-alpha_filter', filt, '-exact', d + '/in.pam', '-o', d + '/out.webp'], check=True)
            bs = chunk(open(d + '/out.webp', 'rb').read(), b'ALPH')
        key = bytes(bs)
        if key in seen:
            continue
        seen.add(key)
        assert bs[0] & 3 == 1
        name = f'c_{label}_{filt}'
        D(name, bs)
        t(f'decode_with_{name}', *dw(name, w, h), f'the ALPH chunk of cwebp -q 50 -alpha_method 1 -alpha_filter {filt} on a {w} x {h} image: lossless compression, filter {(bs[0] >> 2) & 3} (header byte {bs[0]})')
        EXPECT2[f'decode_with_{name}'] = 'Some ' + antt_list(rgba2[3::4])

vals = run_lean('alpha_t', ['WebP.Spec.Alpha', 'WebP.Spec.Lossless'], 'WebP.Spec', lean_defs, T)
for k, v in vals.items():
    if k in EXPECT2:
        assert v.split() == EXPECT2[k].split(), (k, v, EXPECT2[k])
    elif k.startswith('decode_with_c_'):
        assert v == 'Some ' + expected, (k, v, expected)
print('the cwebp chunks give back the alpha of the source image')

header = '''-- Tests of specs/Alpha.antt: each value is what the Lean definition computes.
-- Written by runs_tmp/S1/gen_alpha.py, which runs the Lean (`lake env lean --run`) and prints its
-- values here.

from Prim.Native.Nat use suc, zero
from RattleGenerated.Prelude use List, None, Option, Some, [], length, pos, refl, ℕ, ℤ, ◌≡◌, ◌∷◌
from RattleIntegers.Integer use negsuc
from Rattle.webp_spec.specs.Alpha use alpha_defs, clip, decode_with, predictor, unfilter, value
from Rattle.webp_spec.specs.Core use range
from Rattle.webp_spec.specs.Lossless use decode_stream, lossless_defs
from native.List use get_or
from std.List use map

'''
open(os.path.join(HERE, '../../spec/proofs/AlphaTests.antt'), 'w').write(header + antt_defs + antt_tests(T, vals, 'alpha_defs lossless_defs', C))
print(len(T), 'tests')
