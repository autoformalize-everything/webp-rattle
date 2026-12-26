# Systematic edge cases for comparing what libwebp and the port accept. For each small file named in LISTFILE:
#   every prefix of it;
#   each chunk's size field set to 0..24 and to its own value +-1, +-2, with the bytes left as they are;
#   each VP8 chunk's first partition length set to 0..3 together with a chunk size of 0..12;
#   each pair of neighbouring chunks exchanged, each chunk removed, doubled, or preceded by an unknown one.
#
# About 700 files for each input file of 500 bytes: name few and small ones.
#
#   uv run --no-project tools/edge_files.py OUTDIR LISTFILE
import os, struct, sys
out, n = sys.argv[1], 0
os.makedirs(out, exist_ok=True)

def write(d):
    global n
    open("%s/e%06d.webp" % (out, n), "wb").write(d)
    n += 1

def fix(d):
    return d[:4] + struct.pack("<I", len(d) - 8) + d[8:]

def chunks(d, pos, end):
    res = []
    while pos + 8 <= end:
        size = struct.unpack("<I", d[pos + 4:pos + 8])[0]
        res.append((pos, min(end, pos + 8 + size + (size & 1)), size))
        if d[pos:pos + 4] == b"ANMF": res += chunks(d, pos + 24, res[-1][1])
        pos = pos + 8 + size + (size & 1)
    return res

for f in open(sys.argv[2]).read().split("\n")[:-1]:
    d = open(f, "rb").read()
    for i in range(len(d)): write(d[:i])
    cs = chunks(d, 12, len(d))
    for a, b, size in cs:
        def sized(v, d=d): return d[:a + 4] + struct.pack("<I", v) + d[a + 8:]
        for v in sorted(set(range(25)) | {size - 1, size + 1, size - 2, size + 2, 0xfffffff6, 0xfffffff7}):
            if v >= 0: write(sized(v))
        if d[a:a + 4] == b"VP8 " and b - a >= 18:
            for p in range(4):
                bits = (d[a + 8] | d[a + 9] << 8 | d[a + 10] << 16) & 31 | p << 5
                e = d[:a + 8] + struct.pack("<I", bits)[:3] + d[a + 11:]
                for v in range(13): write(sized(v, e))
        write(fix(d[:a] + d[b:])); write(fix(d[:b] + d[a:b] + d[b:]))
        write(fix(d[:a] + b"FOO \4\0\0\0abcd" + d[a:]))
        for a2, b2, _ in cs:
            if a2 == b: write(fix(d[:a] + d[b:b2] + d[a:b] + d[b2:]))
print(n)
