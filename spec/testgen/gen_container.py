#!/usr/bin/env python3
"""Writes spec/proofs/ContainerTests.antt and spec/proofs/DecodeTests.antt: values of the Lean
definitions of WebP.Spec.Container and WebP.Spec.Decode on small files, as `refl` tests, and
derivations of `Demux` and `Decodes` for the layouts that the Lean parser finds.
Run: python3 gen_container.py"""
import os, sys, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testgen import *
from vp8l_enc import *

def fourcc(s):
    return struct.unpack('<I', s)[0]
TAG = {n: fourcc(n.ljust(4).encode()) for n in ('RIFF', 'WEBP', 'VP8', 'VP8L', 'VP8X', 'ANIM', 'ANMF', 'ALPH', 'ICCP', 'EXIF', 'XMP')}

def chunk(tag, payload):
    payload = bytes(payload)
    return tag + struct.pack('<I', len(payload)) + payload + (b'\0' if len(payload) & 1 else b'')
def riff(chunks, trailing=b'', magic=b'RIFF'):
    body = b'WEBP' + b''.join(chunks)
    return list(magic + struct.pack('<I', len(body)) + body + trailing)
def le3(v):
    return v.to_bytes(3, 'little')
def vp8x(flags, w, h):
    return chunk(b'VP8X', bytes([flags, 0, 0, 0]) + le3(w - 1) + le3(h - 1))
def anmf(x, y, w, h, dur, flags, subs):
    return chunk(b'ANMF', le3(x // 2) + le3(y // 2) + le3(w - 1) + le3(h - 1) + le3(dur) + bytes([flags]) + b''.join(subs))
def fake(w, h, rgba):
    assert len(rgba) == 4 * w * h
    return bytes([w, h] + list(rgba))
def vp8l(w, h, pixels, alpha=0, sg=False):
    bw = BW(); put_header(bw, w, h, alpha=alpha)
    if sg:
        put_subtract_green(bw)
    end_transforms(bw)
    put_spatial_image(bw, w, h, [lit(p) for p in pixels])
    return bytes(bw.bytes())

L22 = vp8l(2, 2, [0xff102030, 0x7f8090a0, 0x7f8090a0, 0xff102030], alpha=1, sg=True)
L22B = vp8l(2, 2, [0x80c86432, 0xffffffff, 0x00000000, 0x80c86432])
L21 = vp8l(2, 1, [0x40112233, 0xc0445566])
L12 = vp8l(1, 2, [0xff010203, 0x00040506])
RAW9 = [250, 10, 3, 255, 128, 7, 100, 200, 90]
RGBA33 = [(i * 29 + 7) % 256 for i in range(36)]
RGBA12 = [200, 100, 50, 255, 10, 20, 30, 255]

FILES = {
    'f_lossless': riff([chunk(b'VP8L', L22), chunk(b'abcd', b'xyz')], trailing=b'\x01\x02'),
    'f_lossy': riff([chunk(b'VP8 ', fake(2, 1, [1, 2, 3, 255, 4, 5, 6, 255]))]),
    'f_still_alpha': riff([vp8x(0x10, 3, 3), chunk(b'ICCP', b'icc'), chunk(b'ANIM', bytes(6)), chunk(b'EXIF', b'ex'),
                           chunk(b'ALPH', [1 << 2] + RAW9), chunk(b'VP8 ', fake(3, 3, RGBA33)), chunk(b'XMP ', b'x')]),
    'f_still_lossless': riff([vp8x(0x00, 2, 2), chunk(b'ALPH', b'\x07'), chunk(b'VP8L', L22)]),
    'f_anim': riff([vp8x(0x12, 2, 2), chunk(b'ICCP', b'a'), chunk(b'ICCP', b'bc'),
                    chunk(b'ANIM', struct.pack('<IH', 0x11223344, 3)),
                    anmf(0, 0, 2, 2, 100, 0b01, [chunk(b'VP8L', L22B)]),
                    chunk(b'unkn', b'12345'),
                    anmf(0, 0, 1, 2, 50, 0b00, [chunk(b'zzzz', b'q'), chunk(b'ALPH', [0, 128, 255]), chunk(b'VP8 ', fake(1, 2, RGBA12))]),
                    anmf(0, 0, 2, 1, 70000, 0b10, [chunk(b'VP8L', L21)])]),
    'f_canvas_mismatch': riff([vp8x(0x00, 4, 4), chunk(b'VP8L', L22)]),
    'f_frame_mismatch': riff([vp8x(0x02, 2, 2), chunk(b'ANIM', bytes(6)), anmf(0, 0, 2, 2, 1, 0, [chunk(b'VP8L', L12)])]),
    'f_lossless_opaque': riff([chunk(b'VP8L', L21)]),
    'f_bad_magic': riff([chunk(b'VP8L', L22)], magic=b'RIFX'),
    'f_two_bitstreams': riff([chunk(b'VP8L', L22), chunk(b'VP8 ', fake(1, 1, [1, 2, 3, 255]))]),
}
COMMENT = {
    'f_lossless': "a simple lossless file: 'VP8L', an unknown chunk of odd size with its padding, and two bytes after the end",
    'f_lossy': "a simple lossy file: one 'VP8 ' chunk",
    'f_still_alpha': "an extended still image: 'VP8X', 'ICCP', an 'ANIM' chunk (ignored: the animation flag is clear), 'EXIF', 'ALPH', 'VP8 ', 'XMP '",
    'f_still_lossless': "an extended still image with 'VP8L'; the 'ALPH' chunk beside it is part of the layout",
    'f_anim': "an animation: 'VP8X', two 'ICCP', 'ANIM', three 'ANMF' with an unknown chunk between them; the second frame has an unknown subchunk, 'ALPH' and 'VP8 '",
    'f_canvas_mismatch': 'a well-formed file whose bitstream is 2 x 2 on a canvas of 4 x 4',
    'f_frame_mismatch': 'a well-formed animation whose frame of 2 x 2 holds a bitstream of 1 x 2',
    'f_lossless_opaque': "a simple lossless file whose header says that alpha is not used",
}

def parse(d, start, stop):
    out, p = [], start
    while p < stop:
        tag = int.from_bytes(bytes(d[p:p + 4]), 'little'); size = int.from_bytes(bytes(d[p + 4:p + 8]), 'little')
        out.append((tag, p + 8, size))
        p += 8 + size + (size & 1)
    assert p == stop
    return out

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

def derivation(d):
    """a term of type `Demux d L`, built along the grammar from the chunks of `d`"""
    stop = 8 + int.from_bytes(bytes(d[4:8]), 'little')
    cs = parse(d, 12, stop)
    I = '        '
    riff_rec = f'(record {{ riff = refl; webp = refl; size_max = omega; fits = omega;\n      chunks =\n{I}{seq(cs, stop, I)} }})'
    first, rest = cs[0], cs[1:]
    if is_bits(first):
        return f'Demux.simple ({mk_chunk(first)}) {paren(clist(rest))}\n      {riff_rec}\n      refl refl'
    flags = d[first[1]]
    cw = 1 + int.from_bytes(bytes(d[first[1] + 4:first[1] + 7]), 'little')
    if not flags & 2:
        recon = [c for c in rest if c[0] in RECON and c[0] != TAG['ANIM']]
        iccps = [c for c in recon if c[0] == TAG['ICCP']]
        tail = recon[len(iccps):]
        alph = tail[0] if len(tail) == 2 else None
        bits = tail[-1]
        return (f'Demux.still ({mk_chunk(first)}) {paren(clist(rest))} {paren(clist(iccps))} {paren(opt(alph))} ({mk_chunk(bits)})\n      {riff_rec}\n'
                f'      refl omega omega refl refl {forall(["refl"] * len(iccps))}\n      ({frame_data(alph, bits)})')
    recon = [c for c in rest if c[0] in RECON]
    iccps = [c for c in recon if c[0] == TAG['ICCP']]
    a = recon[len(iccps)]
    anmfs = recon[len(iccps) + 1:]
    frames, proofs = [], []
    for c in anmfs:
        off = c[1]
        sub = parse(d, off + 16, off + c[2])
        core = [s for s in sub if s[0] == TAG['ALPH'] or is_bits(s)]
        alph = core[0] if len(core) == 2 else None
        bits = core[-1]
        g = lambda o: int.from_bytes(bytes(d[off + o:off + o + 3]), 'little')
        fl = d[off + 15]
        f = (f'mk_frame {2 * g(0)} {2 * g(3)} {g(6) + 1} {g(9) + 1} {g(12)} {"true" if (fl >> 1) & 1 == 0 else "false"} '
             f'{"true" if fl & 1 else "false"} {paren(opt(alph))} ({mk_chunk(bits)})')
        frames.append(f)
        J = '            '
        proofs.append(f'(refl, omega,\n          ({clist(sub)},\n{J}{seq(sub, off + c[2], J)},\n{J}refl, {frame_data(alph, bits)}, refl))')
    fr = 'Frames.nil'
    for i in reversed(range(len(anmfs))):
        fr = (f'Frames.cons ({mk_chunk(anmfs[i])})\n        ({frames[i]})\n        {paren(clist(anmfs[i + 1:]))} {paren("[ " + ", ".join(frames[i + 1:]) + " ]" if frames[i + 1:] else "[]")}\n'
              f'        {proofs[i]}\n       ({fr})')
    return (f'Demux.animated ({mk_chunk(first)}) {paren(clist(rest))} {paren(clist(iccps))} ({mk_chunk(a)}) {paren(clist(anmfs))}\n'
            f'      [ {", ".join(frames)} ]\n      {riff_rec}\n'
            f'      refl omega omega refl refl {forall(["refl"] * len(iccps))} refl omega (cons-ne-nil _ _)\n      ({fr})\n'
            f'      {forall(["(omega, omega)"] * len(frames))}')

lean_defs = r'''
instance : A Chunk := ⟨fun c => s!"mk_chunk {c.tag} {c.off} {c.size}", fun c => s!"mk_chunk {c.tag} {c.off} {c.size}"⟩
def fVp8x (x : VP8XInfo) : String := s!"mk_vp8x {x.flags} {x.canvasWidth} {x.canvasHeight}"
instance : A VP8XInfo := ⟨fVp8x, fVp8x⟩
def fFrame (f : FrameInfo) : String :=
  s!"mk_frame {f.x} {f.y} {f.width} {f.height} {f.duration} {A.f f.blend} {A.f f.dispose} {paren (A.f f.alph)} {paren (A.f f.bits)}"
instance : A FrameInfo := ⟨fFrame, fFrame⟩
def fLayout (l : Layout) : String := match l with
  | .still v a b => s!"Layout.still {paren (A.f v)} {paren (A.f a)} {paren (A.f b)}"
  | .animated x bg lc fs => s!"Layout.animated {paren (A.f x)} {bg} {lc} {paren (A.f fs)}"
instance : A Layout := ⟨fLayout, fLayout⟩
def fOutput (o : Output) : String :=
  s!"mk_output {o.width} {o.height} {A.f o.animated} {A.f o.hasAlpha} {A.f o.lossy} {o.loopCount} {o.background} {paren (A.f o.frames)}"
instance : A Output := ⟨fOutput, fOutput⟩
def fakeVp8 (d : ByteArray) : Except String WebP.RGBAImage :=
  if d.size = 2 + 4 * (byte d 0 * byte d 1) then .ok ⟨byte d 0, byte d 1, d.extract 2 d.size⟩ else .error "fake"
def rgbaFields (r : Except String WebP.RGBAImage) : Except String (Nat × Nat × ByteArray) := r.map fun i => (i.width, i.height, i.data)
def layoutOf (d : ByteArray) : Layout := match WebP.Container.demux d with
  | .ok l => l | .error _ => .still none none ⟨0, 0, 0⟩
def framesOf (d : ByteArray) : List FrameInfo := match WebP.Container.demux d with
  | .ok (.animated _ _ _ fs) => fs | _ => []
def SC : Components := specComponents fakeVp8
def mkc (t o s : Nat) : Chunk := ⟨t, o, s⟩
def tags : List Nat := [RIFF, WEBP, VP8, VP8L, VP8X, ANIM, ANMF, ALPH, ICCP, EXIF, XMP, 0, 0x64636261]
'''
for n, bs in FILES.items():
    lean_defs += lean_bytes(n, bs)

# pass 1: the layouts that the Lean parser finds
P1 = [(f'layout_{n}', '', f'WebP.Container.demux {n}') for n in FILES]
layouts = run_lean('container_t1', ['WebP.Spec.Decode', 'WebP.Container.Demux'], 'WebP.Spec', lean_defs, P1)
for n in FILES:
    print(n, len(FILES[n]), 'bytes:', layouts[f'layout_{n}'][:110])
assert layouts['layout_f_bad_magic'] == 'None'
assert layouts['layout_f_two_bitstreams'] == 'None'
GOOD = [n for n in FILES if layouts[f'layout_{n}'] != 'None']

# ---- Container tests
TC, CC = [], {}
def tc(name, antt, lean, comment=None):
    TC.append((name, antt, lean))
    if comment:
        CC[name] = comment
tc('fourcc_values', '[ RIFF, WEBP, VP8, VP8L, VP8X, ANIM, ANMF, ALPH, ICCP, EXIF, XMP ]', '[RIFF, WEBP, VP8, VP8L, VP8X, ANIM, ANMF, ALPH, ICCP, EXIF, XMP]')
tc('is_bitstream_tags', 'map is_bitstream tags', 'tags.map isBitstream', 'over the eleven FourCCs, 0 and "abcd"')
tc('is_known_tags', 'map is_known tags', 'tags.map isKnown')
tc('is_recon_tags', 'map (λ t. is_recon (mk_chunk t 0 0)) tags', 'tags.map fun t => isRecon (mkc t 0 0)')
tc('is_still_recon_tags', 'map (λ t. is_still_recon (mk_chunk t 0 0)) tags', 'tags.map fun t => isStillRecon (mkc t 0 0)')
tc('is_frame_data_tags', 'map (λ t. is_frame_data (mk_chunk t 0 0)) tags', 'tags.map fun t => isFrameData (mkc t 0 0)')
tc('frame_sub_ok_tags', 'map (λ t. frame_sub_ok (mk_chunk t 0 0)) tags', 'tags.map fun t => frameSubOk (mkc t 0 0)')
tc('vp8x_info_values', '[ vp8x_info f_still_alpha (mk_chunk VP8X 20 10), vp8x_info f_anim (mk_chunk VP8X 20 10), vp8x_info f_anim (mk_chunk VP8X 1000 10), vp8x_info f_lossy (mk_chunk 0 0 0) ]',
  '[vp8xInfo f_still_alpha (mkc VP8X 20 10), vp8xInfo f_anim (mkc VP8X 20 10), vp8xInfo f_anim (mkc VP8X 1000 10), vp8xInfo f_lossy (mkc 0 0 0)]',
  'the flags and the canvas size, minus one in 24 bits each; past the end of the file every byte reads as 0')
tc('vp8x_animation_flags', 'map (λ f. VP8XInfo-animation (mk_vp8x f 1 1)) (range 20)', '(List.range 20).map fun f => (VP8XInfo.mk f 1 1).animation')
tc('vp8x_alpha_flags', 'map (λ f. VP8XInfo-alpha (mk_vp8x f 1 1)) (range 36)', '(List.range 36).map fun f => (VP8XInfo.mk f 1 1).alpha')
anmf_chunks = [c for c in parse(FILES['f_anim'], 12, 8 + int.from_bytes(bytes(FILES['f_anim'][4:8]), 'little')) if c[0] == TAG['ANMF']]
tc('anmf_info_values', '[ ' + ', '.join(f'anmf_info f_anim ({mk_chunk(c)}) None (mk_chunk 1 2 3)' for c in anmf_chunks) + ', anmf_info f_anim (mk_chunk 0 21 0) (Some (mk_chunk 4 5 6)) (mk_chunk 1 2 3) ]',
  '[' + ', '.join(f'anmfInfo f_anim (mkc {c[0]} {c[1]} {c[2]}) none (mkc 1 2 3)' for c in anmf_chunks) + ', anmfInfo f_anim (mkc 0 21 0) (some (mkc 4 5 6)) (mkc 1 2 3)]',
  "the header fields of the three 'ANMF' chunks of f_anim, and of 16 bytes that are no frame header")
valsC = run_lean('container_t2', ['WebP.Spec.Decode', 'WebP.Container.Demux'], 'WebP.Spec', lean_defs, TC)

# ---- Decode tests
TD, CD = [], {}
def td(name, antt, lean, comment=None):
    TD.append((name, antt, lean))
    if comment:
        CD[name] = comment
td('argb_to_rgba_values', '[ argb_to_rgba [ 0x80112233, 0xff000000, 0x01020304 ], argb_to_rgba [] ]', '[argbToRGBA #[0x80112233, 0xff000000, 0x01020304], argbToRGBA #[]]', 'A R G B in a word becomes the bytes R G B A')
td('set_alpha_values', '[ set_alpha [ 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12 ] [ 100, 200, 250 ], set_alpha [ 1, 2, 3, 4, 5, 6, 7, 8 ] [ 100 ], set_alpha [] [ 1 ] ]',
   '[setAlpha ⟨#[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]⟩ ⟨#[100, 200, 250]⟩, setAlpha ⟨#[1, 2, 3, 4, 5, 6, 7, 8]⟩ ⟨#[100]⟩, setAlpha ⟨#[]⟩ ⟨#[1]⟩]', 'a plane that is too short gives 0')
td('payload_values', '[ payload f_lossy (mk_chunk 0 20 10), payload f_lossy (mk_chunk 0 26 100), payload f_lossy (mk_chunk 0 100 4), payload f_lossy (mk_chunk 0 3 0) ]',
   '[payload f_lossy (mkc 0 20 10), payload f_lossy (mkc 0 26 100), payload f_lossy (mkc 0 100 4), payload f_lossy (mkc 0 3 0)]', 'a chunk that runs past the end of the file is cut there')
def chunks_of(n):
    d = FILES[n]
    return parse(d, 12, 8 + int.from_bytes(bytes(d[4:8]), 'little'))
def di(name, f, alph, bits, comment=None):
    td(name, f'rgba_fields (decode_image SC {f} {paren(opt(alph))} ({mk_chunk(bits)}))',
       f'rgbaFields (decodeImage SC {f} {"none" if alph is None else f"(some (mkc {alph[0]} {alph[1]} {alph[2]}))"} (mkc {bits[0]} {bits[1]} {bits[2]}))', comment)
cl = chunks_of('f_lossless'); di('decode_image_vp8l', 'f_lossless', None, cl[0], "'VP8L': the ARGB pixels as RGBA bytes")
di('decode_image_vp8l_alph', 'f_lossless', cl[1], cl[0], "an 'ALPH' chunk beside 'VP8L' is not read")
cs = chunks_of('f_still_alpha'); alph = [c for c in cs if c[0] == TAG['ALPH']][0]; bits = [c for c in cs if c[0] == TAG['VP8']][0]
di('decode_image_vp8', 'f_still_alpha', None, bits, "'VP8 ' alone: what the given function `vp8` returns")
di('decode_image_vp8_alph', 'f_still_alpha', alph, bits, "'VP8 ' with 'ALPH': the alpha plane replaces the alpha bytes")
di('decode_image_vp8_bad_alph', 'f_still_alpha', cs[0], bits, "the 'ALPH' payload is refused (here the 'VP8X' payload: no compression, but not 9 bytes)")
di('decode_image_bad_vp8', 'f_still_alpha', None, cs[0], 'any tag but VP8L goes to `vp8`, which refuses these bytes')
di('decode_image_bad_vp8l', 'f_still_alpha', None, (TAG['VP8L'], cs[0][1], cs[0][2]), 'not a lossless bitstream')
td('is_lossy_frame_values', 'map is_lossy_frame (frames_of layout_f_anim)', '(framesOf f_anim).map isLossyFrame')
td('decode_frames_f_anim', 'frames_fields (decode_frames SC f_anim (frames_of layout_f_anim))',
   '(decodeFrames SC f_anim (framesOf f_anim)).map fun l => l.map fun (f, b) => (f.duration, b)', 'the three frames of f_anim, each with its duration here')
td('decode_frames_none', 'frames_fields (decode_frames SC f_anim [])', '(decodeFrames SC f_anim []).map fun l => l.map fun (f, b) => (f.duration, b)')
td('decode_frames_mismatch', 'frames_fields (decode_frames SC f_frame_mismatch (frames_of layout_f_frame_mismatch))',
   '(decodeFrames SC f_frame_mismatch (framesOf f_frame_mismatch)).map fun l => l.map fun (f, b) => (f.duration, b)', 'the bitstream is 1 x 2 in a frame of 2 x 2')
for n in GOOD:
    td(f'decode_layout_{n}', f'decode_layout SC {n} layout_{n}', f'decodeLayout SC {n} (layoutOf {n})', COMMENT.get(n))
td('decode_layout_other_file', 'decode_layout SC f_lossy layout_f_lossless', 'decodeLayout SC f_lossy (layoutOf f_lossless)', "a layout of another file: the bytes at the chunk's place are no bitstream")
valsD = run_lean('container_t3', ['WebP.Spec.Decode', 'WebP.Container.Demux'], 'WebP.Spec', lean_defs, TD)

# ---- write ContainerTests.antt
out = '''-- Tests of specs/Container.antt and of the FourCCs of specs/Bits.antt.
-- Written by runs_tmp/S1/gen_container.py, which runs the Lean (`lake env lean --run`) and prints
-- its values here. `Demux` is a relation, so its tests are derivations: for each file below the
-- Lean parser `WebP.Container.demux` (proved there to give `L` exactly when `Demux d L`) finds
-- the layout `layout_NAME`, and `demux_NAME` derives `Demux NAME layout_NAME` along the grammar.

from Prim.Native.Nat use suc, zero
from RattleGenerated.Prelude use
    Bool, List, None, Option, Some, [], false, refl, true, ℕ, ◌≡◌, ◌∷◌
from Rattle.webp_spec.specs.Bits use
    ALPH, ANIM, ANMF, EXIF, ICCP, RIFF, VP8, VP8L, VP8X, WEBP, XMP, le
from Rattle.webp_spec.specs.Container use
    Chunk, ChunkSeq, Demux, FrameData, FrameInfo, Frames, Layout, RiffFile, VP8XInfo,
    VP8XInfo-alpha, VP8XInfo-animation, anmf_info, frame_sub_ok, is_bitstream, is_frame_data,
    is_known, is_recon, is_still_recon, vp8x_info
from Rattle.webp_spec.specs.Core use range
from Rattle.webp_spec.crate.proofs.SpecUnique use RiffFile-unique
from Rattle.webp_spec.specs.Core use filter
from std.List use cons-ne-nil, head-eq_of_cons-eq, map, tail-eq_of_cons-eq
from std.Option use none-ne-some, some-injective
from std.Path use ap, subst, sym, ◌∙◌

-- a chunk: `tag off size`
abbrev pub mk_chunk : ℕ → ℕ → ℕ → Chunk
mk_chunk tag off size = record { tag = tag; off = off; size = size }

-- `flags canvas_width canvas_height`
abbrev pub mk_vp8x : ℕ → ℕ → ℕ → VP8XInfo
mk_vp8x flags w h = record { flags = flags; canvas_width = w; canvas_height = h }

-- `x y width height duration blend dispose alph bits`
abbrev pub mk_frame : ℕ → ℕ → ℕ → ℕ → ℕ → Bool → Bool → Option Chunk → Chunk → FrameInfo
mk_frame x y w h dur blend dispose alph bits =
    record {
      x = x; y = y; width = w; height = h; duration = dur; blend = blend; dispose = dispose;
      alph = alph; bits = bits }

-- The two shapes of a frame's image data.
pub frame_data_none : (bits : Chunk) → is_bitstream bits.tag ≡ true → FrameData [ bits ] None bits
frame_data_none bits h = (refl, (λ a e. absurd (none-ne-some a e)), h)

pub frame_data_some :
    (a bits : Chunk) → a.tag ≡ ALPH → is_bitstream bits.tag ≡ true → FrameData [ a, bits ] (Some a) bits
frame_data_some a bits ha hb = (refl, (λ a' e. subst (λ c. c.tag ≡ ALPH) (some-injective a a' e) ha), hb)

abbrev tags : List ℕ
tags = [ RIFF, WEBP, VP8, VP8L, VP8X, ANIM, ANMF, ALPH, ICCP, EXIF, XMP, 0, 0x64636261 ]

'''
for n, bs in FILES.items():
    if n in COMMENT:
        out += f'-- {COMMENT[n]}\n'
    out += antt_bytes(n, bs).replace('abbrev ', 'abbrev pub ')
out += antt_tests(TC, valsC, 'le', CC)
for n in GOOD:
    out += f'abbrev pub layout_{n} : Layout\nlayout_{n} =\n    {layouts["layout_" + n][len("Some "):].strip("()") if False else layouts["layout_" + n][5:]}\n\n'
    out += f'pub demux_{n} : Demux {n} layout_{n}\nunfolding le\ndemux_{n} =\n    {derivation(FILES[n])}\n\n'
out += '''-- No layout: the file does not begin with "RIFF" (the Lean parser refuses it).
pub no_demux_f_bad_magic : (L : Layout) → Demux f_bad_magic L → ⊥
unfolding le
no_demux_f_bad_magic _ (Demux.simple c rest file _ _) = absurd (omega file.riff)
no_demux_f_bad_magic _ (Demux.still x rest iccps alph bits file _ _ _ _ _ _ _) = absurd (omega file.riff)
no_demux_f_bad_magic _ (Demux.animated x rest iccps a anmfs frames file _ _ _ _ _ _ _ _ _ _ _) =
    absurd (omega file.riff)

'''
d2 = FILES['f_two_bitstreams']
stop2 = 8 + int.from_bytes(bytes(d2[4:8]), 'little')
cs2 = parse(d2, 12, stop2)
I = '        '
out += f'''-- No layout: a simple file with a second bitstream chunk (the Lean parser refuses it). The file
-- has one chunk list (`RiffFile-unique`), and no rule of the grammar takes it: `simple` wants no
-- reconstruction chunk after the first, the two others want 'VP8X' first.
chunks_f_two_bitstreams : RiffFile f_two_bitstreams {clist(cs2)}
unfolding le
chunks_f_two_bitstreams =
    record {{ riff = refl; webp = refl; size_max = omega; fits = omega;
      chunks =
{I}{seq(cs2, stop2, I)} }}

pub no_demux_f_two_bitstreams : (L : Layout) → Demux f_two_bitstreams L → ⊥
no_demux_f_two_bitstreams _ (Demux.simple c rest file _ no_recon) =
    let same = RiffFile-unique file chunks_f_two_bitstreams in
    cons-ne-nil ({mk_chunk(cs2[1])}) []
      (sym (ap (λ r. filter is_recon r) (tail-eq_of_cons-eq same)) ∙ no_recon)
no_demux_f_two_bitstreams _ (Demux.still x rest iccps alph bits file is_vp8x _ _ _ _ _ _) =
    let same = RiffFile-unique file chunks_f_two_bitstreams in
    absurd (omega (sym (ap (λ k. k.tag) (head-eq_of_cons-eq same)) ∙ is_vp8x))
no_demux_f_two_bitstreams _ (Demux.animated x rest iccps a anmfs frames file is_vp8x _ _ _ _ _ _ _ _ _ _) =
    let same = RiffFile-unique file chunks_f_two_bitstreams in
    absurd (omega (sym (ap (λ k. k.tag) (head-eq_of_cons-eq same)) ∙ is_vp8x))
'''
open(os.path.join(HERE, '../../spec/proofs/ContainerTests.antt'), 'w').write(out)

# ---- write DecodeTests.antt
out = '''-- Tests of specs/Decode.antt: each value is what the Lean definition computes.
-- Written by runs_tmp/S1/gen_container.py, which runs the Lean (`lake env lean --run`) and prints
-- its values here. The files and their layouts are those of ContainerTests. `Decodes` takes the
-- decoder of 'VP8 ' payloads as a parameter; here it is `fake_vp8`, on both sides.

from Prim.Native.Nat use suc, zero
from RattleGenerated.Prelude use
    Bool, List, None, Option, Some, [], eqb, false, length, refl, true, ℕ, ◌*◌, ◌+◌, ◌≡◌, ◌∷◌
from Rattle.webp_spec.crate.proofs.ContainerTests use
    ''' + ', '.join(sorted(['mk_chunk', 'mk_frame', 'mk_vp8x'] + list(FILES) + [f'layout_{n}' for n in GOOD] + [f'demux_{n}' for n in GOOD])).replace(', layout_f_lossless', ',\n    layout_f_lossless').replace(', f_lossless', ',\n    f_lossless') + '''
from Rattle.webp_spec.specs.Alpha use alpha_defs
from Rattle.webp_spec.specs.Anim use anim_defs
from Rattle.webp_spec.specs.Basic use RGBAImage
from Rattle.webp_spec.specs.Bits use byte
from Rattle.webp_spec.specs.Container use FrameInfo, Layout
from Rattle.webp_spec.specs.Core use extract, if◌then◌else◌
from Rattle.webp_spec.specs.Decode use
    Components, Decodes, Output, argb_to_rgba, decode_defs, decode_frames, decode_image,
    decode_layout, is_lossy_frame, payload, set_alpha, spec_components
from Rattle.webp_spec.specs.Lossless use lossless_defs
from std.List use map

-- A stand-in for the decoder of 'VP8 ' payloads: the bytes `w h` and then `4 * w * h` bytes of
-- RGBA. (The Lean script has the same function.)
abbrev fake_vp8 : List ℕ → Option RGBAImage
fake_vp8 d =
    if eqb (length d) (2 + 4 * (byte d 0 * byte d 1)) then
      Some (record { width = byte d 0; height = byte d 1; rgba = extract d 2 (length d) })
    else None

-- the reference components over it
abbrev SC : Components
SC = spec_components fake_vp8

abbrev rgba_fields : Option RGBAImage → Option (ℕ × ℕ × List ℕ)
rgba_fields None = None
rgba_fields (Some i) = Some (i.width, i.height, i.rgba)

abbrev frames_of : Layout → List FrameInfo
frames_of (Layout.still vp8x alph bits) = []
frames_of (Layout.animated x bg loops frames) = frames

-- the duration of each frame and its bytes
abbrev frame_fields : FrameInfo × List ℕ → ℕ × List ℕ
frame_fields r = (r.0.duration, r.1)

abbrev frames_fields : Option (List (FrameInfo × List ℕ)) → Option (List (ℕ × List ℕ))
frames_fields None = None
frames_fields (Some l) = Some (map frame_fields l)

-- `width height animated has_alpha lossy loop_count background frames`
abbrev mk_output : ℕ → ℕ → Bool → Bool → Bool → ℕ → ℕ → List (ℕ × List ℕ) → Output
mk_output w h animated has_alpha lossy loops bg frames =
    record {
      width = w; height = h; animated = animated; has_alpha = has_alpha; lossy = lossy;
      loop_count = loops; background = bg; frames = frames }

'''
UNF = 'decode_defs alpha_defs anim_defs lossless_defs'
out += antt_tests(TD, valsD, UNF, CD)
out += '-- ---- The semantics, end to end: the file is well formed, and its frames are these.\n\n'
for n in GOOD:
    v = valsD[f'decode_layout_{n}']
    if v == 'None':
        continue
    out += f'pub decodes_{n} :\n    Decodes fake_vp8 {n}\n      {wrap(v[5:], 6)}\nunfolding {UNF}\ndecodes_{n} = (layout_{n}, demux_{n}, refl)\n\n'
open(os.path.join(HERE, '../../spec/proofs/DecodeTests.antt'), 'w').write(out)
print(len(TC), 'container tests,', len(TD), 'decode tests,', len(GOOD), 'derivations')
for n in GOOD:
    print(n, valsD[f'decode_layout_{n}'][:160])
