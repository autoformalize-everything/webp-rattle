# Makes files with every value of the 'VP8X' flags byte: flag_files.py OUT_DIR LIST_OF_FILES OUT_LIST
import sys, os
out, src, names = sys.argv[1:]
os.makedirs(out, exist_ok=True)
want = {(anim, kind): 5 for anim in (0, 2) for kind in (b'VP8 ', b'VP8L', b'ALPH')}
made = []; used = 0
for p in open(src).read().split('\n'):
    if not p or os.path.getsize(p) > 60000: continue
    d = open(p, 'rb').read()
    if d[:4] != b'RIFF' or d[12:16] != b'VP8X' or len(d) < 40: continue
    key = (d[20] & 2, next((k for k in (b'ALPH', b'VP8L', b'VP8 ') if k in d[30:]), None))
    if want.get(key, 0) <= 0: continue
    want[key] -= 1; used += 1
    for v in range(256):
        e = bytearray(d); e[20] = v
        q = os.path.abspath(f'{out}/{len(made):06}.webp'); open(q, 'wb').write(e); made.append(q)
open(names, 'w').write('\n'.join(made) + '\n'); print(used, 'files,', len(made), 'made; not found:', {k: n for k, n in want.items() if n})
