# Container-level mutations of WebP files (RIFF size, chunk sizes and tags, chunks duplicated,
# inserted, deleted or exchanged, truncation, bytes near the start), for comparing the port with
# libwebp on more malformed containers than the corpora hold. Writes COUNT files into OUTDIR,
# each a mutation of a file named in LISTFILE (one path per line); then run
# tools/test_all.sh -m "info demux anim still" OUTDIR.
#
#   uv run --no-project tools/mutate_container.py OUTDIR COUNT SEED LISTFILE
import os, random, struct, sys

out, count, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
files = open(sys.argv[4]).read().split("\n")[:-1]
rng = random.Random(seed)
TAGS = [b"VP8 ", b"VP8L", b"VP8X", b"ALPH", b"ANIM", b"ANMF", b"ICCP", b"EXIF", b"XMP ", b"RIFF", b"WEBP", b"FOO "]

def chunks(d):
    """offsets of chunk headers found by a plain walk from offset 12, descending into ANMF"""
    res = []
    pos = 12
    while pos + 8 <= len(d):
        res.append(pos)
        tag = d[pos:pos + 4]
        size = struct.unpack("<I", d[pos + 4:pos + 8])[0]
        if tag == b"ANMF":
            pos += 8 + 16
        else:
            pos += 8 + size + (size & 1)
        if len(res) > 200:
            break
    return res

def mutate(d):
    d = bytearray(d)
    cs = chunks(d)
    for _ in range(rng.choice([1, 1, 1, 2, 2, 3])):
        k = rng.randrange(12)
        if k == 0 and len(d) > 0:  # flip a byte near the start
            i = rng.randrange(min(len(d), 64))
            d[i] = rng.randrange(256)
        elif k == 1 and len(d) > 0:  # truncate
            if rng.random() < 0.5:
                d = d[:rng.randrange(min(len(d), 200) + 1)]
            else:
                d = d[:max(0, len(d) - rng.randrange(1, 40))]
        elif k == 2 and len(d) >= 8:  # riff size
            v = struct.unpack("<I", d[4:8])[0]
            v = rng.choice([v + 1, v - 1, v + 2, v - 2, v + 8, v - 8, 0, 4, 7, 8, 12, 0xfffffff6, 0xfffffff7, 0xffffffff, len(d), len(d) - 8, len(d) - 9, rng.randrange(max(1, 2 * len(d)))]) & 0xffffffff
            d[4:8] = struct.pack("<I", v)
        elif k == 3 and cs:  # chunk size
            c = rng.choice(cs)
            v = struct.unpack("<I", d[c + 4:c + 8])[0]
            v = rng.choice([v + 1, v - 1, v + 2, v - 2, 0, 1, 5, 6, 9, 10, 11, 12, 16, 0xfffffff6, 0xfffffff7, 0xffffffff, rng.randrange(max(1, 2 * len(d)))]) & 0xffffffff
            d[c + 4:c + 8] = struct.pack("<I", v)
        elif k == 4 and cs:  # chunk tag
            c = rng.choice(cs)
            d[c:c + 4] = rng.choice(TAGS)
        elif k == 5 and cs:  # byte in a chunk's first 32 payload bytes
            c = rng.choice(cs)
            i = c + 8 + rng.randrange(32)
            if i < len(d):
                d[i] = rng.choice([0, 1, 2, 3, 0x10, 0x12, 0x20, 0xff, rng.randrange(256)])
        elif k == 6 and cs:  # duplicate a chunk
            c = rng.choice(cs)
            size = struct.unpack("<I", d[c + 4:c + 8])[0]
            blob = d[c:c + 8 + min(size + (size & 1), 5000)]
            at = rng.choice(cs + [len(d)])
            d[at:at] = blob
        elif k == 7 and cs:  # insert a small chunk
            at = rng.choice(cs + [len(d)])
            n = rng.choice([0, 1, 2, 3, 6, 7, 10, 16])
            d[at:at] = rng.choice(TAGS) + struct.pack("<I", n) + bytes(rng.randrange(256) for _ in range(n + (n & 1) * rng.randrange(2)))
        elif k == 8 and cs:  # delete a chunk
            c = rng.choice(cs)
            size = struct.unpack("<I", d[c + 4:c + 8])[0]
            del d[c:c + 8 + size + (size & 1)]
        elif k == 9:  # strip the RIFF header, or the RIFF header and the chunk header
            d = d[rng.choice([12, 20]):]
        elif k == 10 and cs:  # swap two chunks' positions (headers only: tags and sizes)
            a, b = rng.choice(cs), rng.choice(cs)
            d[a:a + 8], d[b:b + 8] = d[b:b + 8], d[a:a + 8]
        elif k == 11:  # append bytes
            d += bytes(rng.randrange(256) for _ in range(rng.choice([1, 2, 7, 8, 9, 30])))
        cs = chunks(d)
    return bytes(d)

for n in range(count):
    f = rng.choice(files)
    with open(f, "rb") as fh:
        d = fh.read()
    with open(os.path.join(out, "m%06d_%s.webp" % (n, os.path.basename(f)[:12])), "wb") as fh:
        fh.write(mutate(d))
