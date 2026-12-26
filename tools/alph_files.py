# Makes files with every value of the 'ALPH' header byte: alph_files.py OUT_DIR LIST_OF_FILES OUT_LIST
import sys, os, struct
out, src, names = sys.argv[1:]
os.makedirs(out, exist_ok=True)
def alphs(d, a, b, found):
    """Offsets of the header bytes of the 'ALPH' chunks that have a 'VP8 ' chunk after them."""
    prev = None
    while a + 8 <= b:
        tag, n = d[a:a+4], struct.unpack('<I', d[a+4:a+8])[0]
        if tag == b'ANMF': alphs(d, a + 24, min(b, a + 8 + n), found)
        if tag == b'ALPH' and n > 1: prev = a + 8
        if tag == b'VP8 ' and prev: found.append(prev); prev = None
        a += 8 + n + n % 2
want = {(k, m): 8 for k in ('still', 'anim') for m in (0, 1)}
made = []; used = 0
for p in open(src).read().split('\n'):
    if not p or os.path.getsize(p) > 60000: continue
    d = open(p, 'rb').read()
    if d[:4] != b'RIFF' or d[12:16] != b'VP8X' or len(d) < 40: continue
    at = []; alphs(d, 12, len(d), at)
    if not at: continue
    key = ('anim' if d[20] & 2 else 'still', d[at[0]] & 3)
    if want.get(key, 0) <= 0: continue
    want[key] -= 1; used += 1
    for v in range(256):
        for which in ([at[0]], [at[-1]], at) if len(at) > 1 else (at,):
            e = bytearray(d)
            for i in which: e[i] = v
            q = os.path.abspath(f'{out}/{len(made):06}.webp'); open(q, 'wb').write(e); made.append(q)
open(names, 'w').write('\n'.join(made) + '\n'); print(used, 'files,', len(made), 'made; not found:', want)
