#!/usr/bin/env python3
"""Makes corrupted copies of WebP files for tools/test_lossless.sh: bytes are changed inside the
VP8L chunk (or the raw VP8L stream), or inside the ALPH chunk of a lossy image, so that the
container and the lossy part stay as they are and the lossless decoder gets the damage.

    uv run dec_vp8l/tools/mutate.py OUT_DIR COPIES FILE...

Each copy has one to three bytes changed (half of the copies in the first 64 bytes of the
payload, where the transforms and the Huffman codes are), or the payload's bytes from some point
on set to zero. Files without such a chunk are left out. Only the standard library is used; the
copies are the same on every run.
"""
import hashlib
import os
import random
import sys


def payload(data):
    """The range of the VP8L or ALPH payload in the file, or None."""
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return (0, len(data)) if len(data) > 5 and data[0] == 0x2F else None
    pos = 12
    found = None
    while pos + 8 <= len(data):
        tag = data[pos:pos + 4]
        size = int.from_bytes(data[pos + 4:pos + 8], "little")
        end = min(len(data), pos + 8 + size)
        if tag == b"VP8L":
            return (pos + 8, end)
        if tag == b"ALPH":
            found = (pos + 8, end)
        if tag == b"VP8 ":
            return found
        pos += 8 + size + (size & 1)
    return None


def main():
    out, copies = sys.argv[1], int(sys.argv[2])
    os.makedirs(out, exist_ok=True)
    for path in sys.argv[3:]:
        data = open(path, "rb").read()
        r = payload(data)
        if r is None or r[1] - r[0] < 2:
            continue
        start, end = r
        rnd = random.Random(hashlib.sha256(os.path.basename(path).encode()).digest())
        for i in range(copies):
            copy = bytearray(data)
            if i % 8 == 7:
                cut = rnd.randrange(start + 1, end)
                copy[cut:end] = bytes(end - cut)
            else:
                limit = min(end, start + 64) if i % 2 == 0 else end
                for _ in range(rnd.randint(1, 3)):
                    p = rnd.randrange(start, limit)
                    copy[p] = rnd.randrange(256) if rnd.random() < 0.5 else copy[p] ^ (1 << rnd.randrange(8))
            name = "%s_m%02d.webp" % (os.path.basename(path).replace(".webp", ""), i)
            with open(os.path.join(out, name), "wb") as f:
                f.write(copy)


main()
