# Mutations of the ANMF headers (dispose and blend bits, offsets, duration, whole headers
# exchanged) and of the VP8X header (canvas size, flags) of animated files, for comparing the
# port's WebPAnimDecoder with libwebp's. Writes COUNT files into OUTDIR, each a mutation of a
# file named in LISTFILE (one path per line; files with ANMF chunks); then run
# tools/test_all.sh -m "info demux anim still" OUTDIR.
#
#   uv run --no-project tools/mutate_anim.py OUTDIR COUNT SEED LISTFILE
import os, random, struct, sys

out, count, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
files = open(sys.argv[4]).read().split("\n")[:-1]
rng = random.Random(seed)

def chunks(d):
    res = []
    pos = 12
    while pos + 8 <= len(d):
        tag = bytes(d[pos:pos + 4])
        size = struct.unpack("<I", d[pos + 4:pos + 8])[0]
        res.append((pos, tag, size))
        pos += 8 + 16 if tag == b"ANMF" else 8 + size + (size & 1)
        if len(res) > 300:
            break
    return res

def put24(d, at, v):
    d[at:at + 3] = struct.pack("<I", v & 0xffffff)[:3]

def get24(d, at):
    return d[at] | d[at + 1] << 8 | d[at + 2] << 16

def mutate(d):
    d = bytearray(d)
    cs = chunks(d)
    anmf = [c for c in cs if c[1] == b"ANMF" and c[0] + 24 <= len(d)]
    vp8x = [c for c in cs if c[1] == b"VP8X" and c[0] + 18 <= len(d)]
    for _ in range(rng.choice([1, 2, 3, 4, 6])):
        k = rng.randrange(8)
        if k <= 2 and anmf:  # dispose / blend bits
            c = rng.choice(anmf)[0]
            d[c + 8 + 15] = rng.choice([0, 1, 2, 3, d[c + 8 + 15] ^ 1, d[c + 8 + 15] ^ 2])
        elif k == 3 and anmf:  # offsets
            c = rng.choice(anmf)[0]
            put24(d, c + 8 + rng.choice([0, 3]), rng.choice([0, 1, 2, 3, 5, 8, 20]))
        elif k == 4 and anmf:  # duration
            c = rng.choice(anmf)[0]
            put24(d, c + 8 + 12, rng.choice([0, 1, 0xffffff, rng.randrange(1 << 24)]))
        elif k == 5 and vp8x:  # canvas size
            c = vp8x[0][0]
            at = c + 8 + rng.choice([4, 7])
            put24(d, at, max(0, get24(d, at) + rng.choice([-3, -2, -1, 1, 2, 3, 7, 16, 40])))
        elif k == 6 and vp8x:  # flags
            c = vp8x[0][0]
            d[c + 8] ^= rng.choice([0x02, 0x10, 0x10, 0x20, 0x01])
        elif k == 7 and len(anmf) >= 2:  # exchange the headers of two frames
            a, b = rng.choice(anmf)[0], rng.choice(anmf)[0]
            d[a + 8:a + 24], d[b + 8:b + 24] = d[b + 8:b + 24], d[a + 8:a + 24]
    return bytes(d)

for n in range(count):
    f = rng.choice(files)
    with open(f, "rb") as fh:
        d = fh.read()
    with open(os.path.join(out, "a%06d_%s.webp" % (n, os.path.basename(f)[:12])), "wb") as fh:
        fh.write(mutate(d))
