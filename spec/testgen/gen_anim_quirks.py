#!/usr/bin/env python3
"""Writes spec/proofs/AnimQuirksTests.antt: `refl` tests that pin the libwebp mode of
specs/AnimQuirks.antt and specs/DecodeQuirks.antt to libwebp itself, and the exact mode on the
same inputs to the existing `Anim.compose`.

Where the expected values come from:
* libwebp mode, canvases: `tools/ref_decode anim FILE` (libwebp's `WebPAnimDecoder`) on small
  animations written here (lossless frames by vp8l_enc.py; two lossy frames by libwebp's cwebp);
* libwebp's `has_alpha` of each frame: `runs_tmp/ref_demux FILE` (libwebp's `WebPIterator`);
* the formula tests: libwebp's own static functions, through lib_anim_probe.c;
* exact mode, canvases: the Lean decoder (`webp-lean decode FILE`), which is `Anim.compose`'s source;
* the frames' own pixels: for the lossless files the tests decode them with the specification's
  decoder (`decode_layout`), and this script checks that libwebp (`ref_decode still`) decodes
  every frame to the pixels it was written from; for the lossy file they are libwebp's
  (`ref_decode still` on each frame as a still image), since the 'VP8 ' decoder is not in this crate.
A Python model of both modes (`model`, below) is compared with libwebp and with Lean before
anything is written, so a wrong definition shows here first.

Run: uv run --no-project spec/testgen/gen_anim_quirks.py [OUT.antt]
(needs tools/ref_decode, runs_tmp/ref_demux, ../build/libwebp-tools/cwebp, the built webp-lean
binary, and cc for lib_anim_probe.c; scratch files go to runs_tmp/P13/testgen/)."""
import os, struct, subprocess, sys, textwrap
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from testgen import antt_list, wrap, antt_bytes
from vp8l_enc import BW, put_header, end_transforms, put_spatial_image, lit

ROOT = os.path.normpath(os.path.join(HERE, '../..'))
WEBP = os.path.normpath(os.path.join(ROOT, '..'))
TMP = os.path.join(ROOT, 'runs_tmp/P13/testgen')
os.makedirs(TMP, exist_ok=True)
REF_DECODE = os.path.join(ROOT, 'tools/ref_decode')
REF_DEMUX = os.path.join(ROOT, 'runs_tmp/ref_demux')
CWEBP = os.path.join(WEBP, 'build/libwebp-tools/cwebp')
LEAN = os.path.join(WEBP, 'webp-lean/.lake/build/bin/webp-lean')
PROBE = os.path.join(TMP, 'lib_anim_probe')
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'spec/proofs/AnimQuirksTests.antt')

subprocess.run(['cc', '-O2', '-o', PROBE, os.path.join(HERE, 'lib_anim_probe.c'), f'-I{WEBP}/libwebp', f'-I{WEBP}/libwebp/src',
                f'{WEBP}/build/libwebp-tools/libwebpdemux.a', f'{WEBP}/build/libwebp-tools/libwebp.a',
                f'{WEBP}/build/libwebp-tools/libsharpyuv.a', '-lm', '-lpthread'], check=True)
def probe(kind, args=()):
    r = subprocess.run([PROBE, kind] + [str(a) for a in args], check=True, capture_output=True, text=True)
    return [int(x) for x in r.stdout.split()]

# ---- containers (as gen_container.py)
def fourcc(s):
    return struct.unpack('<I', s)[0]
TAG = {n: fourcc(n.ljust(4).encode()) for n in ('RIFF', 'WEBP', 'VP8', 'VP8L', 'VP8X', 'ANIM', 'ANMF', 'ALPH', 'ICCP', 'EXIF', 'XMP')}
def chunk(tag, payload):
    payload = bytes(payload)
    return tag + struct.pack('<I', len(payload)) + payload + (b'\0' if len(payload) & 1 else b'')
def riff(chunks):
    body = b'WEBP' + b''.join(chunks)
    return list(b'RIFF' + struct.pack('<I', len(body)) + body)
def le3(v):
    return v.to_bytes(3, 'little')
def vp8x(flags, w, h):
    return chunk(b'VP8X', bytes([flags, 0, 0, 0]) + le3(w - 1) + le3(h - 1))
def anmf(x, y, w, h, dur, flags, subs):
    return chunk(b'ANMF', le3(x // 2) + le3(y // 2) + le3(w - 1) + le3(h - 1) + le3(dur) + bytes([flags]) + b''.join(subs))
def vp8l(w, h, rgba, hint):
    """a 'VP8L' payload of literal pixels; `hint` is the header's alpha_is_used bit"""
    bw = BW(); put_header(bw, w, h, alpha=hint)
    end_transforms(bw)
    put_spatial_image(bw, w, h, [lit((p[3] << 24) | (p[0] << 16) | (p[1] << 8) | p[2]) for p in rgba])
    return bytes(bw.bytes())
def parse(d, start, stop):
    out, p = [], start
    while p < stop:
        tag = int.from_bytes(bytes(d[p:p + 4]), 'little'); size = int.from_bytes(bytes(d[p + 4:p + 8]), 'little')
        out.append((tag, p + 8, size))
        p += 8 + size + (size & 1)
    assert p == stop
    return out

# ---- the reference programs
def run_ref_anim(path):
    out = path + '.anim'
    subprocess.run([REF_DECODE, 'anim', path, out], check=True)
    b = open(out, 'rb').read()
    nl = b.index(b'\n'); head = b[:nl].split(); p = nl + 1
    if head[0] != b'OK':
        return None
    cw, ch, loops, bg, n = (int(x) for x in head[1:])
    frames = []
    for _ in range(n):
        nl = b.index(b'\n', p); line = b[p:nl].split(); p = nl + 1
        assert line[0] == b'FRAME', line
        frames.append((int(line[1]), list(b[p:p + cw * ch * 4]))); p += cw * ch * 4
    assert p == len(b)
    return cw, ch, loops, bg, frames
def run_ref_still(path):
    out = path + '.still'
    subprocess.run([REF_DECODE, 'still', path, out], check=True)
    b = open(out, 'rb').read()
    nl = b.index(b'\n'); head = b[:nl].split()
    assert head[0] == b'OK', head
    return int(head[1]), int(head[2]), list(b[nl + 1:])
def run_ref_demux(path, n):
    out = path + '.demux'
    subprocess.run([REF_DEMUX, path, out], check=True)
    flags = []
    for line in open(out).read().splitlines():
        if line.startswith('frame ') and len(flags) < n:
            flags.append(dict(kv.split('=') for kv in line.split()[2:])['alpha'] == '1')
    assert len(flags) == n
    return flags
def run_lean(path, n):
    pre = path + '.lean'
    r = subprocess.run([LEAN, 'decode', path, pre], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    frames = []
    for i in range(n):
        b = open(f'{pre}.{i}.pam', 'rb').read()
        frames.append(list(b[b.index(b'ENDHDR\n') + 7:]))
    return frames

# ---- a model of both modes: specs/Anim.antt and specs/AnimQuirks.antt, line by line
def round_div(n, d):
    return (2 * n + d) // (2 * d) if d else 0
def blend_alpha(sa, da):
    return round_div(255 * sa + da * (255 - sa), 255)
def blend_color(sc, sa, dc, da):
    den = 255 * sa + da * (255 - sa)
    return 0 if den == 0 else round_div(255 * sc * sa + dc * da * (255 - sa), den)
def lib_dst_factor(sa, da):
    return da * (256 - sa) // 256
def lib_blend_alpha(sa, da):
    return sa + lib_dst_factor(sa, da)
def lib_blend_color(sc, sa, dc, da):
    a = lib_blend_alpha(sa, da)
    return (sc * sa + dc * lib_dst_factor(sa, da)) * ((1 << 24) // a if a else 0) // (1 << 24)
def lib_blend_byte(c, sc, sa, dc, da):
    if sa == 255: return sc
    if sa == 0: return dc
    return lib_blend_alpha(sa, da) if c == 3 else lib_blend_color(sc, sa, dc, da)
def in_rect(f, x, y):
    return f['x'] <= x < f['x'] + f['w'] and f['y'] <= y < f['y'] + f['h']
def byte(l, i):
    return l[i] if i < len(l) else 0
def lib_covers(W, H, f):
    return f['w'] == W and f['h'] == H
def lib_key_frame(W, H, prev, prev_key, f, has_alpha):
    if prev is None: return True
    return ((not has_alpha or not f['blend']) and lib_covers(W, H, f)) or (prev['dispose'] and (lib_covers(W, H, prev) or prev_key))
def model(lib, W, H, frames, flags):
    """frames: list of (frame, rgba bytes); returns the canvases and, per frame, whether it is a key frame"""
    canvas, prev, prev_key, out, keys = [0] * (W * H * 4), None, False, [], []
    for (f, img), ha in zip(frames, flags):
        disposed = list(canvas)
        if prev is not None and prev['dispose']:
            disposed = [0 if in_rect(prev, (k // 4) % W, (k // 4) // W) else canvas[k] for k in range(len(canvas))]
        key = lib_key_frame(W, H, prev, prev_key, f, ha)
        shown = []
        for k in range(len(disposed)):
            p, c = k // 4, k % 4
            x, y = p % W, p // W
            if in_rect(f, x, y):
                q = (y - f['y']) * f['w'] + (x - f['x'])
                s = lambda ch: byte(img, 4 * q + ch)
                t = lambda ch: byte(disposed, 4 * p + ch)
                if not lib:
                    if f['blend']:
                        v = (blend_alpha(s(3), t(3)) if c == 3 else blend_color(s(c), s(3), t(c), t(3))) % 256
                    else:
                        v = s(c) % 256
                else:
                    cleared = prev is not None and prev['dispose'] and in_rect(prev, x, y)
                    if not key and f['blend'] and not cleared:
                        v = lib_blend_byte(c, s(c) % 256, s(3) % 256, t(c), t(3))
                    else:
                        v = s(c) % 256
            else:
                v = (0 if key else disposed[k]) if lib else disposed[k]
            shown.append(v)
        out.append(shown); keys.append(key)
        canvas, prev, prev_key = shown, f, key
    return out, keys

# ---- AnTT text
def paren(s):
    return s if s.startswith('(') or s.startswith('[') or ' ' not in s else '(' + s + ')'
def mk_chunk(c):
    return f'mk_chunk {c[0]} {c[1]} {c[2]}'
def clist(cs):
    return '[]' if not cs else '[ ' + ', '.join(mk_chunk(c) for c in cs) + ' ]'
def opt(c):
    return 'None' if c is None else f'Some ({mk_chunk(c)})'
def seq(cs, stop, ind):
    out = f'ChunkSeq.nil {stop}'
    for i in reversed(range(len(cs))):
        out = f'ChunkSeq.cons {cs[i][1] - 8} {stop} {paren(clist(cs[i + 1:]))}\n{ind}({out})'
    return out
def forall(parts):
    out = 'tt'
    for p in reversed(parts):
        out = f'({p}, {out})'
    return out
def frame_data(alph, bits):
    if alph is None:
        return f'frame_data_none ({mk_chunk(bits)}) refl'
    return f'frame_data_some ({mk_chunk(alph)}) ({mk_chunk(bits)}) refl refl'
is_bits = lambda c: c[0] in (TAG['VP8'], TAG['VP8L'])
RECON = [TAG[k] for k in ('VP8X', 'ICCP', 'ANIM', 'ANMF', 'ALPH', 'VP8', 'VP8L')]
def b(v):
    return 'true' if v else 'false'

def layout_of(d):
    """the animated layout of a file written here (Python's reading of the grammar; `derivation`
    below is checked by AnTT against the specification's `Demux`)"""
    stop = 8 + int.from_bytes(bytes(d[4:8]), 'little')
    cs = parse(d, 12, stop)
    first = cs[0]
    flags = d[first[1]]
    g3 = lambda o: int.from_bytes(bytes(d[o:o + 3]), 'little')
    W, H = g3(first[1] + 4) + 1, g3(first[1] + 7) + 1
    a = [c for c in cs if c[0] == TAG['ANIM']][0]
    bg = int.from_bytes(bytes(d[a[1]:a[1] + 4]), 'little'); loops = int.from_bytes(bytes(d[a[1] + 4:a[1] + 6]), 'little')
    frames = []
    for c in cs:
        if c[0] != TAG['ANMF']:
            continue
        off = c[1]
        sub = parse(d, off + 16, off + c[2])
        core = [s for s in sub if s[0] == TAG['ALPH'] or is_bits(s)]
        fl = d[off + 15]
        frames.append(dict(x=2 * g3(off), y=2 * g3(off + 3), w=g3(off + 6) + 1, h=g3(off + 9) + 1, dur=g3(off + 12),
                           blend=(fl >> 1) & 1 == 0, dispose=fl & 1 == 1, alph=core[0] if len(core) == 2 else None, bits=core[-1]))
    return dict(flags=flags, W=W, H=H, bg=bg, loops=loops, frames=frames)
def mk_frame(f):
    return (f'mk_frame {f["x"]} {f["y"]} {f["w"]} {f["h"]} {f["dur"]} {b(f["blend"])} {b(f["dispose"])} '
            f'{paren(opt(f["alph"]))} ({mk_chunk(f["bits"])})')
def derivation(d):
    """a term of type `Demux d L` for an animation, built along the grammar (as gen_container.py)"""
    stop = 8 + int.from_bytes(bytes(d[4:8]), 'little')
    cs = parse(d, 12, stop)
    I = '        '
    riff_rec = f'(record {{ riff = refl; webp = refl; size_max = omega; fits = omega;\n      chunks =\n{I}{seq(cs, stop, I)} }})'
    first, rest = cs[0], cs[1:]
    recon = [c for c in rest if c[0] in RECON]
    iccps = [c for c in recon if c[0] == TAG['ICCP']]
    a = recon[len(iccps)]
    anmfs = recon[len(iccps) + 1:]
    L = layout_of(d)
    frames, proofs = [mk_frame(f) for f in L['frames']], []
    for c, f in zip(anmfs, L['frames']):
        off = c[1]
        sub = parse(d, off + 16, off + c[2])
        J = '            '
        proofs.append(f'(refl, omega,\n          ({clist(sub)},\n{J}{seq(sub, off + c[2], J)},\n{J}refl, {frame_data(f["alph"], f["bits"])}, refl))')
    fr = 'Frames.nil'
    for i in reversed(range(len(anmfs))):
        fr = (f'Frames.cons ({mk_chunk(anmfs[i])})\n        ({frames[i]})\n        {paren(clist(anmfs[i + 1:]))} {paren("[ " + ", ".join(frames[i + 1:]) + " ]" if frames[i + 1:] else "[]")}\n'
              f'        {proofs[i]}\n       ({fr})')
    return (f'Demux.animated ({mk_chunk(first)}) {paren(clist(rest))} {paren(clist(iccps))} ({mk_chunk(a)}) {paren(clist(anmfs))}\n'
            f'      [ {", ".join(frames)} ]\n      {riff_rec}\n'
            f'      refl omega omega refl refl {forall(["refl"] * len(iccps))} refl omega (cons-ne-nil _ _)\n      ({fr})\n'
            f'      {forall(["(omega, omega)"] * len(frames))}')
def canvases_text(durs, canvases, ind):
    parts = [f'({d}, {wrap(antt_list(c), ind + 4)})' for d, c in zip(durs, canvases)]
    return '[ ' + (',\n' + ' ' * ind).join(parts) + ' ]'
def lists_text(canvases, ind):
    return '[ ' + (',\n' + ' ' * ind).join(wrap(antt_list(c), ind + 2) for c in canvases) + ' ]'

# ---- the animations
def fr(x, y, w, h, pixels, hint, blend=True, dispose=False, dur=10):
    assert len(pixels) == w * h
    return dict(x=x, y=y, w=w, h=h, pixels=pixels, hint=hint, blend=blend, dispose=dispose, dur=dur)
def animation(W, H, frames, bg=0x80402010, loops=2):
    subs = [anmf(f['x'], f['y'], f['w'], f['h'], f['dur'], (0 if f['blend'] else 2) | (1 if f['dispose'] else 0),
                 [chunk(b'VP8L', vp8l(f['w'], f['h'], f['pixels'], f['hint']))]) for f in frames]
    return riff([vp8x(0x12, W, H), chunk(b'ANIM', struct.pack('<IH', bg, loops))] + subs)

O = lambda r, g, bl: (r, g, bl, 255)
RED, GREEN, BLUE, WHITE, BLACK, GREY = O(255, 0, 0), O(0, 255, 0), O(0, 0, 255), O(255, 255, 255), O(0, 0, 0), O(100, 150, 200)
T0 = (9, 9, 9, 0)            # alpha 0 with a colour
T0B = (200, 100, 50, 0)
ANIMS = {}
NOTE = {}

NOTE['q_over_opaque'] = ('translucent over opaque. 4 x 2. Frame 1 is opaque (key frame: the first). Frame 2 covers the canvas, blends and has the '
                         'alpha hint, so it is no key frame: its pixels of alpha 128, 1, 254, 255, 0 (with a colour), 127, 2, 64 go through '
                         "libwebp's integer blend over alpha 255, which is the exact value or one less")
ANIMS['q_over_opaque'] = (4, 2, [
    fr(0, 0, 4, 2, [RED, GREEN, BLUE, WHITE, BLACK, GREY, O(1, 2, 3), O(254, 253, 252)], 0),
    fr(0, 0, 4, 2, [(0, 0, 255, 128), (255, 255, 255, 1), (10, 20, 30, 254), (7, 8, 9, 255), T0, (250, 1, 99, 127), (0, 255, 0, 2), (33, 66, 99, 64)], 1)])

NOTE['q_over_translucent'] = ('translucent over translucent. 8 x 2. Frame 1 (key frame: the first) is stored as it is, so its pixels of alpha 0 keep '
                              'their colour, where the exact mode gives transparent black. Frame 2 is blended over it; the pairs are those of '
                              "notes/P12.md's witnesses: alpha 1 over 1 (colours 127 apart), 138 over 243, 192 over 252, 22 over 248, alpha 0 "
                              'over alpha 0, opaque over translucent, translucent over alpha 0')
ANIMS['q_over_translucent'] = (8, 2, [
    fr(0, 0, 8, 2, [(254, 0, 77, 1), (0, 254, 78, 1), (1, 200, 100, 243), (255, 255, 255, 252), (248, 0, 31, 248), T0, T0B, (5, 6, 7, 128),
                    (10, 20, 30, 0), (0, 0, 0, 0), (255, 0, 255, 254), (1, 1, 1, 1), (77, 88, 99, 100), (250, 240, 230, 3), (60, 70, 80, 200), (0, 0, 0, 255)], 1),
    fr(0, 0, 8, 2, [(0, 254, 177, 1), (254, 0, 178, 1), (201, 3, 50, 138), (0, 0, 0, 192), (47, 255, 131, 22), (1, 2, 3, 0), (90, 80, 70, 3), (3, 2, 1, 255),
                    (255, 255, 255, 128), (1, 3, 5, 7), (0, 255, 0, 1), (255, 255, 255, 255), (99, 88, 77, 100), (1, 1, 1, 3), (200, 150, 100, 55), (40, 50, 60, 0)], 1)])

NOTE['q_hint_clear'] = ("FINDINGS 12. 2 x 2. Frame 2 covers the canvas, blends, and its pixels are translucent, but its 'VP8L' header has the alpha "
                        'hint clear: for libwebp it is a key frame and is stored unblended (alpha 128 stays 128), where the exact mode blends it '
                        'over the opaque first frame (alpha 255). Frame 3 is the same pixels with the hint set: blended over frame 2')
HP = [(255, 0, 0, 128), (0, 255, 0, 1), T0, (10, 20, 30, 200)]
ANIMS['q_hint_clear'] = (2, 2, [fr(0, 0, 2, 2, [BLUE, BLUE, GREY, WHITE], 0), fr(0, 0, 2, 2, HP, 0), fr(0, 0, 2, 2, HP, 1)])
NOTE['q_hint_set'] = 'the same file with the hint set in frame 2: no key frame, blended over the first frame by the integer formula'
ANIMS['q_hint_set'] = (2, 2, [fr(0, 0, 2, 2, [BLUE, BLUE, GREY, WHITE], 0), fr(0, 0, 2, 2, HP, 1), fr(0, 0, 2, 2, HP, 1)])

NOTE['q_key_disposed'] = ('key frames by the previous frame. 4 x 2. Frame 1 covers the canvas and is disposed to the background, so frame 2 (2 x 2 at '
                          'x = 2, blends, hint set) is a key frame: canvas cleared, pixels stored as they are, alpha 0 keeps its colour. Frame 2 '
                          'does not cover the canvas, but was a key frame and is disposed to the background: frame 3 (2 x 2 at x = 0) is a key '
                          'frame too. Frame 3 is not disposed: frame 4 (2 x 1 at (2, 1)) is no key frame and is blended over the transparent '
                          'canvas beside frame 3, where the integer blend of a colour over alpha 0 can be one less than the colour')
ANIMS['q_key_disposed'] = (4, 2, [
    fr(0, 0, 4, 2, [RED, GREEN, BLUE, WHITE, (1, 2, 3, 77), GREY, T0, BLACK], 1, dispose=True),
    fr(2, 0, 2, 2, [T0, (200, 100, 50, 128), (255, 255, 255, 3), GREEN], 1, dispose=True),
    fr(0, 0, 2, 2, [(11, 22, 33, 44), T0B, RED, (1, 1, 1, 254)], 1),
    fr(2, 1, 2, 1, [(255, 254, 253, 3), (7, 77, 177, 0)], 1)])

NOTE['q_no_blend'] = ('frames that do not blend. 4 x 2. Frame 2 covers the canvas and does not blend: a key frame, stored as it is (so is it in the '
                      'exact mode). Frame 3 (2 x 1 at (2, 0), no blend) is no key frame and overwrites its rectangle; it is disposed to the '
                      'background. Frame 4 covers the canvas, blends, hint set: no key frame (frame 3 neither covered the canvas nor was a key '
                      "frame), and blended only OUTSIDE frame 3's rectangle; inside it the pixels stay as stored (alpha 0 keeps its colour)")
ANIMS['q_no_blend'] = (4, 2, [
    fr(0, 0, 4, 2, [RED, GREEN, BLUE, WHITE, BLACK, GREY, RED, GREEN], 0),
    fr(0, 0, 4, 2, [(1, 2, 3, 4), T0, (100, 110, 120, 130), WHITE, (0, 0, 0, 0), (255, 0, 0, 254), (0, 0, 255, 1), GREY], 1, blend=False),
    fr(2, 0, 2, 1, [(50, 60, 70, 80), T0B], 1, blend=False, dispose=True),
    fr(0, 0, 4, 2, [(200, 0, 0, 100), T0, T0B, (0, 200, 0, 100), (9, 8, 7, 6), (255, 255, 255, 128), T0, (0, 0, 200, 250)], 1)])

NOTE['q_ranges'] = ("`FindBlendRangeAtRow`, both ranges. 6 x 2. Frame 2 (2 x 1 at (2, 0)) is disposed to the background. Frame 3 covers the canvas "
                    'and blends: in row 0 the columns 0..1 and 4..5 are blended and 2..3 (the cleared rectangle) stay as stored; row 1 is '
                    'blended whole')
RP = [(200, 0, 0, 100), T0, (1, 2, 3, 4), T0B, (0, 200, 0, 100), (9, 8, 7, 0),
      (255, 255, 255, 128), T0, (0, 0, 200, 250), (40, 30, 20, 10), (0, 0, 0, 0), (123, 45, 67, 89)]
ANIMS['q_ranges'] = (6, 2, [
    fr(0, 0, 6, 2, [RED, GREEN, BLUE, WHITE, BLACK, GREY, (10, 20, 30, 40), (50, 60, 70, 80), (90, 100, 110, 120), (130, 140, 150, 160), (170, 180, 190, 200), (210, 220, 230, 240)], 1),
    fr(2, 0, 2, 1, [(5, 5, 5, 5), (250, 250, 250, 250)], 1, dispose=True),
    fr(0, 0, 6, 2, RP, 1)])

NOTE['q_ranges_sides'] = ("`FindBlendRangeAtRow`, one range. 6 x 2. Frame 2 (2 x 2 at x = 2) is disposed to the background; frame 3 (4 x 2 at x = 0) "
                          'is blended in columns 0..1 only, and is disposed to the background too; frame 4 (4 x 1 at (2, 1)) is blended in '
                          'columns 4..5 only. Frame 5 (2 x 1 at (4, 0)) lies beside the cleared rectangle of frame 4 and is blended whole')
ANIMS['q_ranges_sides'] = (6, 2, [
    fr(0, 0, 6, 2, [RED, GREEN, BLUE, WHITE, BLACK, GREY, (10, 20, 30, 40), (50, 60, 70, 80), (90, 100, 110, 120), (130, 140, 150, 160), (170, 180, 190, 200), (210, 220, 230, 240)], 1),
    fr(2, 0, 2, 2, [(5, 5, 5, 5), (250, 250, 250, 250), T0, WHITE], 1, dispose=True),
    fr(0, 0, 4, 2, [(200, 0, 0, 100), T0, (1, 2, 3, 4), T0B, (0, 200, 0, 100), (9, 8, 7, 0), (255, 255, 255, 128), T0], 1, dispose=True),
    fr(2, 1, 4, 1, [(40, 30, 20, 10), T0, (0, 0, 200, 250), (123, 45, 67, 0)], 1, dispose=True),
    fr(4, 0, 2, 1, [(77, 66, 55, 44), T0B], 1)])

def diff_note(lib, exact):
    notes = []
    for i, (l, e) in enumerate(zip(lib, exact)):
        d = [k for k in range(len(l)) if l[k] != e[k]]
        if d:
            k = d[0]
            notes.append(f'frame {i + 1}: {len(d)} of {len(l)} bytes (first: pixel {k // 4} channel {k % 4}, libwebp {l[k]}, exact {e[k]})')
    return notes

out = '''-- Tests of specs/AnimQuirks.antt and specs/DecodeQuirks.antt.
-- Written by spec/testgen/gen_anim_quirks.py (see its head for how); do not edit by hand.
--
-- The libwebp mode is pinned to libwebp itself: every `lib_*` value below is what libwebp
-- computes (`tools/ref_decode anim`: `WebPAnimDecoder`'s canvases; `runs_tmp/ref_demux`: the
-- `has_alpha` of each frame; spec/testgen/lib_anim_probe.c: the static functions
-- `BlendPixelNonPremult`, `BlendPixelRowNonPremult`, `IsKeyFrame`). The exact mode on the same
-- inputs is pinned to the existing definitions: every `exact_*` value is what the Lean decoder
-- gives for the same file, stated of `decode_layout (spec_components ..)` / `Anim.compose`
-- themselves, and `same_*` says that `no_quirks` computes that same term. The comment of a test
-- says where the two modes differ.
--
-- The frames of the lossless files are decoded by the specification's own decoder inside the
-- test (`decode_layout`); the pixels of the lossy file's frames are libwebp's (`ref_decode still`).

from Prim.Native.Nat use suc, zero
from RattleGenerated.Prelude use
    Bool, List, None, Option, Some, [], false, refl, true, ℕ, ◌%◌, ◌+◌, ◌/◌, ◌≡◌, ◌∷◌
from Rattle.webp_spec.crate.proofs.ContainerTests use
    frame_data_none, frame_data_some, mk_chunk, mk_frame, mk_vp8x
from Rattle.webp_spec.specs.Alpha use alpha_defs
from Rattle.webp_spec.specs.Anim use anim_defs, blend_alpha, blend_color, compose
from Rattle.webp_spec.specs.AnimQuirks use
    anim_quirks_defs, compose_with, lib_blend_alpha, lib_blend_byte, lib_blend_color, lib_cleared,
    lib_covers, lib_key_frame, libwebp_quirks, no_quirks
from Rattle.webp_spec.specs.Basic use RGBAImage
from Rattle.webp_spec.specs.Bits use le
from Rattle.webp_spec.specs.Container use ChunkSeq, Demux, FrameInfo, Frames, Layout
from Rattle.webp_spec.specs.Core use range
from Rattle.webp_spec.specs.Decode use Decodes, Output, decode_defs, decode_layout, spec_components
from Rattle.webp_spec.specs.DecodeQuirks use
    Decodes_with, decode_layout_with, decode_quirks_defs, lib_alpha_hint, lib_has_alpha
from Rattle.webp_spec.specs.Lossless use lossless_defs
from native.List use get_or
from std.List use cons-ne-nil, map

-- No 'VP8 ' decoder is needed: the files that are decoded here have lossless frames only.
abbrev no_vp8 : List ℕ → Option RGBAImage
no_vp8 d = None

-- `width height animated has_alpha lossy loop_count background frames`
abbrev mk_output : ℕ → ℕ → Bool → Bool → Bool → ℕ → ℕ → List (ℕ × List ℕ) → Output
mk_output w h animated has_alpha lossy loops bg frames =
    record {
      width = w; height = h; animated = animated; has_alpha = has_alpha; lossy = lossy;
      loop_count = loops; background = bg; frames = frames }

abbrev frames_of : Layout → List FrameInfo
frames_of (Layout.still vp8x alph bits) = []
frames_of (Layout.animated x bg loops frames) = frames

'''

# ---- the formulas, against libwebp's static functions
alphas = [0, 1, 2, 127, 128, 138, 243, 254, 255]
pairs = [(s, d) for d in alphas for s in alphas if s != 0]
vals = probe('alpha', [v for p in pairs for v in p])
assert vals == [lib_blend_alpha(s, d) for s, d in pairs]
n = len(alphas)
out += f'''abbrev alphas : List ℕ
alphas = {antt_list(alphas)}

abbrev lib_blend_color_of : ℕ × ℕ × ℕ × ℕ → ℕ
lib_blend_color_of q = lib_blend_color q.0 q.1 q.2 q.3

abbrev lib_blend_byte_of : ℕ × ℕ × ℕ × ℕ × ℕ → ℕ
lib_blend_byte_of q = lib_blend_byte q.0 q.1 q.2 q.3 q.4

abbrev blend_color_of : ℕ × ℕ × ℕ × ℕ → ℕ
blend_color_of q = blend_color q.0 q.1 q.2 q.3

-- libwebp's `blend_a` (`BlendPixelNonPremult`): source alpha over {alphas[1:]} (never 0 there:
-- `src_a == 0` returns before), destination alpha over {alphas}.
pub lib_blend_alpha_grid :
    map (λ p. lib_blend_alpha (get_or alphas (p % {n - 1} + 1) 0) (get_or alphas (p / {n - 1}) 0)) (range {len(pairs)}) ≡
      {wrap(antt_list(vals), 6)}
unfolding anim_quirks_defs
lib_blend_alpha_grid = refl

-- the specification's `blend_alpha` on the same pairs: within 1, not always equal
pub exact_blend_alpha_grid :
    map (λ p. blend_alpha (get_or alphas (p % {n - 1} + 1) 0) (get_or alphas (p / {n - 1}) 0)) (range {len(pairs)}) ≡
      {wrap(antt_list([blend_alpha(s, d) for s, d in pairs]), 6)}
unfolding anim_defs
exact_blend_alpha_grid = refl

'''
quads = [(0, 1, 254, 1), (254, 1, 0, 1), (0, 1, 1, 255), (1, 3, 0, 0), (0, 47, 248, 22), (247, 192, 0, 252), (255, 128, 0, 255), (200, 128, 100, 255),
         (200, 128, 100, 128), (17, 1, 250, 1), (255, 254, 255, 254), (1, 127, 254, 3), (13, 64, 240, 200), (255, 1, 255, 255), (255, 254, 255, 0),
         (90, 2, 77, 0), (255, 138, 255, 243)]
vals = probe('color', [v for q in quads for v in q])
assert vals == [lib_blend_color(*q) for q in quads], (vals, [lib_blend_color(*q) for q in quads])
qs = '[ ' + ', '.join(str(q) for q in quads) + ' ]'
out += f'''-- libwebp's blended colour (`BlendPixelNonPremult`, `BlendChannelNonPremult`), for (source colour,
-- source alpha, destination colour, destination alpha); the first six are witnesses of notes/P12.md
pub lib_blend_color_values :
    map lib_blend_color_of
      {wrap(qs, 6)} ≡
      {wrap(antt_list(vals), 6)}
unfolding anim_quirks_defs
lib_blend_color_values = refl

-- the specification's `blend_color` on the same inputs
pub exact_blend_color_values :
    map blend_color_of
      {wrap(qs, 6)} ≡
      {wrap(antt_list([blend_color(*q) for q in quads]), 6)}
unfolding anim_defs
exact_blend_color_values = refl

'''
quints = [(c, sc, sa, dc, da) for c in (0, 3) for (sc, sa, dc, da) in
          [(7, 255, 200, 100), (7, 0, 200, 100), (7, 0, 200, 0), (7, 1, 200, 100), (7, 128, 200, 255), (7, 254, 200, 0), (1, 255, 0, 0), (9, 0, 9, 0)]]
quints = [(c, (sa if c == 3 else sc), sa, (da if c == 3 else dc), da) for (c, sc, sa, dc, da) in quints]
vals = probe('byte', [v for q in quints for v in q])
assert vals == [lib_blend_byte(*q) for q in quints], (vals, [lib_blend_byte(*q) for q in quints])
qs = '[ ' + ', '.join(str(q) for q in quints) + ' ]'
out += f'''-- one channel after libwebp's `BlendPixelRowNonPremult`, for (channel, source channel, source
-- alpha, destination channel, destination alpha): alpha 255 is left alone, alpha 0 takes the
-- destination (colour and alpha), anything else is the integer blend
pub lib_blend_byte_values :
    map lib_blend_byte_of
      {wrap(qs, 6)} ≡
      {wrap(antt_list(vals), 6)}
unfolding anim_quirks_defs
lib_blend_byte_values = refl

'''
keys = probe('key')
def key_model(nn):
    first, ha, nb, cov, pd, pc, pk = [(nn >> i) & 1 for i in range(7)]
    f = dict(w=4 if cov else 2, h=2, blend=not nb)
    prev = None if first else dict(w=4, h=2 if pc else 1, dispose=bool(pd))
    return int(lib_key_frame(4, 2, prev, bool(pk), f, bool(ha)))
assert keys == [key_model(nn) for nn in range(128)]
out += f'''-- libwebp's `IsKeyFrame` over its 128 cases, on a canvas of 4 x 2. The bits of `n`, from the
-- lowest: this is the first frame; `has_alpha`; the frame does not blend; it covers the canvas;
-- the previous frame is disposed to the background; it covers the canvas; it was a key frame.
abbrev key_case : ℕ → Bool
key_case n =
    lib_key_frame 4 2
      (get_or [ Some (mk_frame 0 0 4 (get_or [ 1, 2 ] (n / 32 % 2) 0) 0 true (get_or [ false, true ] (n / 16 % 2) false) None (mk_chunk 0 0 0)), None ] (n % 2) None)
      (get_or [ false, true ] (n / 64 % 2) false)
      (mk_frame 0 0 (get_or [ 2, 4 ] (n / 8 % 2) 0) 2 0 (get_or [ true, false ] (n / 4 % 2) true) false None (mk_chunk 0 0 0))
      (get_or [ false, true ] (n / 2 % 2) false)

pub lib_key_frame_cases :
    map key_case (range 128) ≡
      {wrap(antt_list([b(k) for k in keys]), 6)}
unfolding anim_quirks_defs
lib_key_frame_cases = refl

'''

UNF = 'decode_defs decode_quirks_defs alpha_defs anim_defs anim_quirks_defs lossless_defs'
summary = []
for name, (W, H, frames) in ANIMS.items():
    d = animation(W, H, frames)
    path = os.path.join(TMP, name + '.webp')
    open(path, 'wb').write(bytes(d))
    L = layout_of(d)
    assert (L['W'], L['H']) == (W, H) and len(L['frames']) == len(frames)
    # the frames' own pixels: libwebp decodes each bitstream to what it was written from
    imgs = []
    for i, f in enumerate(frames):
        sp = os.path.join(TMP, f'{name}.f{i}.webp')
        open(sp, 'wb').write(bytes(riff([chunk(b'VP8L', vp8l(f['w'], f['h'], f['pixels'], f['hint']))])))
        w, h, rgba = run_ref_still(sp)
        want = [v for p in f['pixels'] for v in p]
        assert (w, h, rgba) == (f['w'], f['h'], want), (name, i)
        imgs.append(want)
    ref = run_ref_anim(path)
    assert ref is not None, name
    cw, ch, loops, bg, got = ref
    assert (cw, ch, loops, bg, len(got)) == (W, H, L['loops'], L['bg'], len(frames)), (name, ref[:4])
    ts = 0
    for (t, _), f in zip(got, L['frames']):
        ts += f['dur']; assert t == ts
    lib = [c for _, c in got]
    flags = run_ref_demux(path, len(frames))
    assert flags == [bool(f['hint']) for f in frames], (name, flags)
    exact = run_lean(path, len(frames))
    pairs_ = list(zip(L['frames'], imgs))
    m_lib, keys_ = model(True, W, H, pairs_, flags)
    m_exact, _ = model(False, W, H, pairs_, flags)
    assert m_lib == lib, (name, 'the model of the libwebp mode differs from libwebp', diff_note(m_lib, lib))
    assert m_exact == exact, (name, 'the model of the exact mode differs from Lean', diff_note(m_exact, exact))
    dn = diff_note(lib, exact)
    summary.append((name, keys_, dn))
    durs = [f['dur'] for f in L['frames']]
    layout = (f'Layout.animated (mk_vp8x {L["flags"]} {W} {H}) {L["bg"]} {L["loops"]}\n      [ '
              + ',\n        '.join(mk_frame(f) for f in L['frames']) + ' ]')
    head = f'mk_output {W} {H} true {b(L["flags"] & 16)} false {L["loops"]} {L["bg"]}'
    out += '\n'.join('-- ' + l for l in textwrap.wrap(f'---- {name}: {NOTE[name]}.', 96)) + '\n'
    out += '-- Key frames for libwebp: ' + ', '.join(str(i + 1) for i, k in enumerate(keys_) if k) + '.\n'
    out += antt_bytes(name, d)
    out += f'abbrev layout_{name} : Layout\nlayout_{name} =\n    {layout}\n\n'
    out += f'pub demux_{name} : Demux {name} layout_{name}\nunfolding le\ndemux_{name} =\n    {derivation(d)}\n\n'
    out += (f"-- libwebp's `has_alpha` of each frame (`WebPIterator.has_alpha`)\n"
            f'pub has_alpha_{name} : map (lib_has_alpha {name}) (frames_of layout_{name}) ≡ {antt_list([b(x) for x in flags])}\n'
            f'unfolding {UNF}\nhas_alpha_{name} = refl\n\n')
    out += (f"-- libwebp's canvases (`WebPAnimDecoderGetNext`)\n"
            f'pub lib_{name} :\n    decode_layout_with libwebp_quirks no_vp8 {name} layout_{name} ≡\n      Some ({head}\n        {canvases_text(durs, lib, 10)})\n'
            f'unfolding {UNF}\nlib_{name} = refl\n\n')
    out += ('-- the existing specification on the same file (the Lean decoder\'s canvases)' + ('; the two modes differ in\n-- ' + ';\n-- '.join(dn) if dn else '; the two modes agree') + '\n'
            f'pub exact_{name} :\n    decode_layout (spec_components no_vp8) {name} layout_{name} ≡\n      Some ({head}\n        {canvases_text(durs, exact, 10)})\n'
            f'unfolding {UNF}\nexact_{name} = refl\n\n')
    out += (f'-- `no_quirks` computes the existing specification\n'
            f'pub same_{name} :\n    decode_layout_with no_quirks no_vp8 {name} layout_{name} ≡ decode_layout (spec_components no_vp8) {name} layout_{name}\n'
            f'unfolding {UNF}\nsame_{name} = refl\n\n')
    out += (f'-- the semantics in libwebp mode, end to end: the file is well formed, and libwebp\'s canvases are its frames\n'
            f'pub decodes_lib_{name} :\n    Decodes_with libwebp_quirks no_vp8 {name}\n      ({head}\n        {canvases_text(durs, lib, 10)})\n'
            f'decodes_lib_{name} = (layout_{name}, demux_{name}, lib_{name})\n\n')

# ---- a lossy animation: `has_alpha` is "the frame has an 'ALPH' chunk"
def pam(w, h, rgba):
    return b'P7\nWIDTH %d\nHEIGHT %d\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n' % (w, h) + bytes(rgba)
def cwebp_chunks(w, h, rgba, tag):
    ip, op = os.path.join(TMP, f'{tag}.pam'), os.path.join(TMP, f'{tag}.cwebp.webp')
    open(ip, 'wb').write(pam(w, h, rgba))
    subprocess.run([CWEBP, '-quiet', '-q', '60', '-alpha_q', '100', '-exact', ip, '-o', op], check=True)
    d = open(op, 'rb').read()
    cs = parse(list(d), 12, len(d))
    get = lambda t: [bytes(d[c[1]:c[1] + c[2]]) for c in cs if c[0] == TAG[t]]
    return (get('ALPH') or [None])[0], get('VP8')[0]
LW, LH = 4, 4
op_px = [v for i in range(16) for v in (40 + 12 * i, 200 - 9 * i, (i * 53) % 256, 255)]
tr_px = [v for i in range(16) for v in (250 - 11 * i, 30 + 13 * i, (i * 91) % 256, [0, 1, 64, 128, 200, 254, 255, 3][i % 8])]
_, v1 = cwebp_chunks(LW, LH, op_px, 'lossy1')
a2, v2 = cwebp_chunks(LW, LH, tr_px, 'lossy2')
assert a2 is not None
lossy_frames = [(None, v1, True, False), (a2, v2, True, False), (None, v1, True, False), (a2, v2, True, True), (a2, v2, True, False)]
subs = [anmf(0, 0, LW, LH, 20, (0 if bl else 2) | (1 if di else 0), ([chunk(b'ALPH', a)] if a else []) + [chunk(b'VP8 ', v)])
        for a, v, bl, di in lossy_frames]
name = 'q_lossy'
d = riff([vp8x(0x12, LW, LH), chunk(b'ANIM', struct.pack('<IH', 0, 0))] + subs)
path = os.path.join(TMP, name + '.webp')
open(path, 'wb').write(bytes(d))
L = layout_of(d)
imgs = []
for i, (a, v, _, _) in enumerate(lossy_frames):
    sp = os.path.join(TMP, f'{name}.f{i}.webp')
    open(sp, 'wb').write(bytes(riff([vp8x(0x10 if a else 0, LW, LH)] + ([chunk(b'ALPH', a)] if a else []) + [chunk(b'VP8 ', v)])))
    w, h, rgba = run_ref_still(sp)
    assert (w, h) == (LW, LH)
    imgs.append(rgba)
cw, ch, loops, bg, got = run_ref_anim(path)
lib = [c for _, c in got]
flags = run_ref_demux(path, len(lossy_frames))
assert flags == [a is not None for a, _, _, _ in lossy_frames], flags
pairs_ = list(zip(L['frames'], imgs))
m_lib, keys_ = model(True, LW, LH, pairs_, flags)
m_exact, _ = model(False, LW, LH, pairs_, flags)
assert m_lib == lib, (name, diff_note(m_lib, lib))
lean_ok = True
try:
    exact = run_lean(path, len(lossy_frames))
    lean_ok = (exact == m_exact)
except Exception as e:
    lean_ok = False
print('q_lossy: the Lean decoder gives the exact model\'s canvases:', lean_ok)
dn = diff_note(lib, m_exact)
summary.append((name, keys_, dn))
out += (f"-- ---- {name}: a lossy animation, 4 x 4, five frames that all cover the canvas and blend. libwebp's `has_alpha` of a\n"
        "-- lossy frame is \"it has an 'ALPH' chunk\": frames 2, 4 and 5 have one (translucent pixels) and are blended, frame 3 has\n"
        "-- none and is a key frame, frame 5 follows a frame that covered the canvas and was disposed to the background and is a\n"
        "-- key frame. The frames' pixels are libwebp's (`ref_decode still` on each frame as a still image).\n"
        '-- Key frames for libwebp: ' + ', '.join(str(i + 1) for i, k in enumerate(keys_) if k) + '.\n')
out += antt_bytes(name, d)
out += f'abbrev frames_{name} : List FrameInfo\nframes_{name} =\n    [ ' + ',\n      '.join(mk_frame(f) for f in L['frames']) + ' ]\n\n'
uniq = {}
for i, img in enumerate(imgs):
    uniq.setdefault(tuple(img), f'px_{name}_{len(uniq) + 1}')
for img, nm in uniq.items():
    out += antt_bytes(nm, list(img))
fl = '[ ' + ', '.join(f'(get_or frames_{name} {i} (mk_frame 0 0 0 0 0 false false None (mk_chunk 0 0 0)), {uniq[tuple(img)]})' for i, img in enumerate(imgs)) + ' ]'
out += (f"-- libwebp's `has_alpha` of each frame (`WebPIterator.has_alpha`)\n"
        f'pub has_alpha_{name} : map (lib_has_alpha {name}) frames_{name} ≡ {antt_list([b(x) for x in flags])}\n'
        f'unfolding {UNF}\nhas_alpha_{name} = refl\n\n')
out += (f"-- libwebp's canvases (`WebPAnimDecoderGetNext`)\n"
        f'pub lib_{name} :\n    compose_with libwebp_quirks (lib_has_alpha {name}) {LW} {LH}\n      {wrap(fl, 6)} ≡\n      {lists_text(lib, 8)}\n'
        f'unfolding {UNF}\nlib_{name} = refl\n\n')
out += ('-- the existing `Anim.compose` on the same frames' + (' (also what the Lean decoder gives for the file)' if lean_ok else '') + '; the two modes differ in\n-- ' + ';\n-- '.join(dn) + '\n'
        f'pub exact_{name} :\n    compose {LW} {LH}\n      {wrap(fl, 6)} ≡\n      {lists_text(m_exact, 8)}\n'
        f'unfolding {UNF}\nexact_{name} = refl\n\n')
out += (f'-- `no_quirks` computes the existing `Anim.compose`\n'
        f'pub same_{name} :\n    compose_with no_quirks (lib_has_alpha {name}) {LW} {LH}\n      {wrap(fl, 6)} ≡\n    compose {LW} {LH}\n      {wrap(fl, 6)}\n'
        f'unfolding {UNF}\nsame_{name} = refl\n\n')

# ---- 'ALPH' before 'VP8L' in a frame: libwebp refuses the file (FINDINGS 15); the chunk is ignored
f0 = ANIMS['q_hint_clear'][2][1]
d = riff([vp8x(0x12, 2, 2), chunk(b'ANIM', bytes(6)),
          anmf(0, 0, 2, 2, 10, 0, [chunk(b'ALPH', [0, 1, 2, 3, 4]), chunk(b'VP8L', vp8l(2, 2, f0['pixels'], 0))])])
path = os.path.join(TMP, 'q_alph_vp8l.webp')
open(path, 'wb').write(bytes(d))
assert run_ref_anim(path) is None
L = layout_of(d)
out += ("-- ---- q_alph_vp8l: a frame with 'ALPH' before 'VP8L' (hint clear). The specification accepts it and ignores the 'ALPH'\n"
        "-- chunk; libwebp's demuxer refuses the file (`ref_decode anim` gives ERR; FINDINGS 15). `lib_has_alpha` ignores the chunk\n"
        "-- too: the flag is the hint bit.\n")
out += antt_bytes('q_alph_vp8l', d)
out += (f'pub has_alpha_q_alph_vp8l : lib_has_alpha q_alph_vp8l ({mk_frame(L["frames"][0])}) ≡ false\n'
        f'unfolding {UNF}\nhas_alpha_q_alph_vp8l = refl\n\n')

# the file q_hint_clear with an 'ALPH' chunk put before every 'VP8L' chunk: its flags and canvases
# are those that libwebp gives for q_hint_clear itself
name, plain = 'q_alph_ignored', 'q_hint_clear'
W, H, frames = ANIMS[plain]
d = riff([vp8x(0x12, W, H), chunk(b'ANIM', struct.pack('<IH', 0x80402010, 2))]
         + [anmf(f['x'], f['y'], f['w'], f['h'], f['dur'], (0 if f['blend'] else 2) | (1 if f['dispose'] else 0),
                 [chunk(b'ALPH', [0, 1, 2, 3, 4]), chunk(b'VP8L', vp8l(f['w'], f['h'], f['pixels'], f['hint']))]) for f in frames])
path, ppath = os.path.join(TMP, name + '.webp'), os.path.join(TMP, plain + '.webp')
open(path, 'wb').write(bytes(d))
assert run_ref_anim(path) is None and run_ref_anim(ppath) is not None
L = layout_of(d)
assert all(f['alph'] is not None for f in L['frames']) and len(L['frames']) == len(frames)
lib = [c for _, c in run_ref_anim(ppath)[4]]
flags = run_ref_demux(ppath, len(frames))
exact = run_lean(path, len(frames))
assert exact == run_lean(ppath, len(frames)) and exact != lib and len(set(flags)) == 2
durs = [f['dur'] for f in L['frames']]
layout = (f'Layout.animated (mk_vp8x {L["flags"]} {W} {H}) {L["bg"]} {L["loops"]}\n      [ '
          + ',\n        '.join(mk_frame(f) for f in L['frames']) + ' ]')
head = f'mk_output {W} {H} true {b(L["flags"] & 16)} false {L["loops"]} {L["bg"]}'
out += (f"-- ---- {name}: the file {plain} with an 'ALPH' chunk before every 'VP8L' chunk. libwebp's demuxer refuses the\n"
        f"-- file; the flags and the canvases below are those that libwebp gives for {plain}, the file without these chunks.\n"
        "-- (A flag that counted the 'ALPH' chunk would make frame 2 no key frame, and its canvas another.)\n")
out += antt_bytes(name, d)
out += f'abbrev layout_{name} : Layout\nlayout_{name} =\n    {layout}\n\n'
out += f'pub demux_{name} : Demux {name} layout_{name}\nunfolding le\ndemux_{name} =\n    {derivation(d)}\n\n'
out += (f'pub has_alpha_{name} : map (lib_has_alpha {name}) (frames_of layout_{name}) ≡ {antt_list([b(x) for x in flags])}\n'
        f'unfolding {UNF}\nhas_alpha_{name} = refl\n\n')
out += (f'pub lib_{name} :\n    decode_layout_with libwebp_quirks no_vp8 {name} layout_{name} ≡\n      Some ({head}\n        {canvases_text(durs, lib, 10)})\n'
        f'unfolding {UNF}\nlib_{name} = refl\n\n')
out += ("-- the existing specification (the Lean decoder's canvases, which are those of the file without the chunks)\n"
        f'pub exact_{name} :\n    decode_layout (spec_components no_vp8) {name} layout_{name} ≡\n      Some ({head}\n        {canvases_text(durs, exact, 10)})\n'
        f'unfolding {UNF}\nexact_{name} = refl\n\n')
out += ('-- the hint of a payload that is no lossless header\n'
        'pub lib_alpha_hint_none : lib_alpha_hint [ 1, 2, 3 ] ≡ false\n'
        f'unfolding {UNF}\nlib_alpha_hint_none = refl\n')

open(OUT, 'w').write(out)
print('written', OUT)
for name, keys_, dn in summary:
    print(name, 'key frames', [i + 1 for i, k in enumerate(keys_) if k])
    for x in dn:
        print('   differs:', x)
