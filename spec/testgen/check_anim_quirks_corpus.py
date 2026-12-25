#!/usr/bin/env python3
"""Compares the libwebp mode of specs/AnimQuirks.antt (the Python model of gen_anim_quirks.py,
repeated here) with libwebp itself on every file of the given directories that libwebp's
WebPAnimDecoder decodes: the canvases of `tools/ref_decode anim` against the model's composition
of the frames, where each frame's pixels are `tools/ref_decode still` on the frame's fragment
(the bytes `WebPAnimDecoderGetNext` hands to `WebPDecode`: `runs_tmp/ref_demux` gives their
offset and size, with the frame's rectangle, methods and libwebp's `has_alpha`).

So this checks the composition only (key frames, blending, disposal), on libwebp's own reading of
the container; it does not check `lib_has_alpha` or the specification's demuxer.

    uv run --no-project spec/testgen/check_anim_quirks_corpus.py [DIR...]

Prints every file that differs, and totals. Files of more than MAXPX canvas pixels times frames
are skipped (the model is slow)."""
import os, subprocess, sys, tempfile
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '../..'))
REF_DECODE = os.path.join(ROOT, 'tools/ref_decode')
REF_DEMUX = os.path.join(ROOT, 'runs_tmp/ref_demux')
MAXPX = 3_000_000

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
def lib_step(W, canvas, prev, prev_key, key, f, img):
    """AnimQuirks.step_with libwebp_quirks, with the key-frame decision given"""
    disposed = canvas
    if prev is not None and prev['dispose']:
        disposed = [0 if in_rect(prev, (k // 4) % W, (k // 4) // W) else canvas[k] for k in range(len(canvas))]
    shown = [0] * len(disposed) if key else list(disposed)
    for y in range(f['y'], f['y'] + f['h']):
        for x in range(f['x'], f['x'] + f['w']):
            p = y * W + x
            if 4 * p + 3 >= len(disposed): continue
            q = (y - f['y']) * f['w'] + (x - f['x'])
            s = [byte(img, 4 * q + ch) % 256 for ch in range(4)]
            cleared = prev is not None and prev['dispose'] and in_rect(prev, x, y)
            if not key and f['blend'] and not cleared:
                t = disposed[4 * p:4 * p + 4]
                s = [lib_blend_byte(c, s[c], s[3], t[c], t[3]) for c in range(4)]
            shown[4 * p:4 * p + 4] = s
    return shown

def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=120).returncode
    except subprocess.TimeoutExpired:
        return -1

def check(path):
    with tempfile.TemporaryDirectory(dir=os.path.join(ROOT, 'runs_tmp/P13')) as tmp:
        out = os.path.join(tmp, 'anim')
        if run([REF_DECODE, 'anim', path, out]) != 0: return ('norun', path)
        b = open(out, 'rb').read()
        if not b.startswith(b'OK '): return ('refused', path)
        nl = b.index(b'\n'); head = b[:nl].split(); p = nl + 1
        cw, ch, loops, bg, n = (int(v) for v in head[1:])
        if cw * ch * n > MAXPX: return ('big', path)
        want = []
        for _ in range(n):
            nl = b.index(b'\n', p)
            if b[p:nl] == b'FAIL': break  # a frame did not decode: the canvases before it are compared
            p = nl + 1
            want.append(list(b[p:p + cw * ch * 4])); p += cw * ch * 4
        dm = os.path.join(tmp, 'demux')
        if run([REF_DEMUX, path, dm]) != 0: return ('nodemux', path)
        frames = []
        for line in open(dm, errors='replace').read().splitlines():
            if line == 'backwards': break
            if line.startswith('frame '):
                kv = dict(x.split('=') for x in line.split()[2:])
                frames.append(kv)
        if len(frames) != n: return ('count', path, len(frames), n)
        frames = frames[:len(want)]
        d = open(path, 'rb').read()
        canvas, prev, prev_key, keys = [0] * (cw * ch * 4), None, False, []
        for i, kv in enumerate(frames):
            f = dict(x=int(kv['x']), y=int(kv['y']), w=int(kv['w']), h=int(kv['h']),
                     blend=kv['blend'] == '0', dispose=kv['dispose'] == '1')
            frag = os.path.join(tmp, 'frag'); st = os.path.join(tmp, 'still')
            open(frag, 'wb').write(d[int(kv['off']):int(kv['off']) + int(kv['size'])])
            if run([REF_DECODE, 'still', frag, st]) != 0: return ('nostill', path, i + 1)
            sb = open(st, 'rb').read()
            if not sb.startswith(b'OK '): return ('stillrefused', path, i + 1)
            nl = sb.index(b'\n'); sh = sb[:nl].split()
            if (int(sh[1]), int(sh[2])) != (f['w'], f['h']): return ('stillsize', path, i + 1)
            img = list(sb[nl + 1:])
            key = lib_key_frame(cw, ch, prev, prev_key, f, kv['alpha'] == '1')
            shown = lib_step(cw, canvas, prev, prev_key, key, f, img)
            if shown != want[i]:
                k = next(j for j in range(len(shown)) if shown[j] != want[i][j])
                return ('DIFF', path, f'frame {i + 1} byte {k}: model {shown[k]} libwebp {want[i][k]} key={key}')
            keys.append(key)
            canvas, prev, prev_key = shown, f, key
        blended = sum(1 for kv, k in zip(frames, keys) if not k and kv['blend'] == '0')
        return ('same', path, len(want), sum(keys), blended)

if __name__ == '__main__':
    dirs = sys.argv[1:] or [os.path.join(ROOT, '..', d) for d in ('corpus-src/libwebp-test-data', 'fuzz/corpus/diff', 'fuzz/repro')]
    files = []
    for d in dirs:
        for base, _, names in os.walk(d):
            if '/.git' in base: continue
            files += [os.path.join(base, x) for x in names if not x.endswith(('.md', '.txt', '.json', '.bmp', '.md5', '.pam', '.pgm', '.png', '.ppm', '.sh', '.tiff')) and not x.startswith('.git')]
    files.sort()
    tot = {}
    frames = keyf = blended = multi = 0
    with Pool(24) as pool:
        for r in pool.imap_unordered(check, files, chunksize=8):
            tot[r[0]] = tot.get(r[0], 0) + 1
            if r[0] == 'same':
                frames += r[2]; keyf += r[3]; blended += r[4]; multi += r[2] > 1
            elif r[0] not in ('refused', 'big'):
                print(*r, flush=True)
    print('files', len(files), tot)
    print('same: frames', frames, 'key frames', keyf, 'blended (not key, blend on) frames', blended, 'files with more than one frame', multi)
