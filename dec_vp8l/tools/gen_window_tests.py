#!/usr/bin/env python3
"""Makes test files that are large enough for the sliding windows of the lossless decoder
(VP8LDecoder.pixels, more than GetWindowRows() rows) and of the alpha plane (more than
WebPGetAlphaWindowRows() rows), which the corpora hardly reach, and corrupted copies of them.

    uv run dec_vp8l/tools/gen_window_tests.py CWEBP OUT_DIR

CWEBP is libwebp's encoder (../build/libwebp-tools/cwebp). Then:

    tools/test_lossless.sh OUT_DIR

Only the standard library is used. The files are the same on every run (fixed seeds).
"""
import os
import random
import subprocess
import sys


def image(kind, w, h, seed):
    """Rows of RGBA bytes."""
    rnd = random.Random(seed)
    tile = [rnd.randbytes(64 * 4) for _ in range(16)]
    colors = [rnd.randbytes(4) for _ in range(256)]
    rows = []
    for y in range(h):
        if kind == "mixed":
            band = (y // 97) % 4
        elif kind == "patch":
            band = 4
        elif kind == "noise":
            band = 2
        else:
            band = 3
        if band == 0:  # a texture that repeats: backward references
            row = (tile[y % 16] * (w // 64 + 1))[: w * 4]
        elif band == 1:  # gradients: predictors
            row = bytearray(w * 4)
            row[0::4] = bytes((x * 255 // w) for x in range(w))
            row[1::4] = bytes([y & 255]) * w
            row[2::4] = bytes(((x + y) >> 2) & 255 for x in range(w))
            row[3::4] = bytes((255 - (x * 200 // w)) for x in range(w))
            row = bytes(row)
        elif band == 2:  # noise: literals
            row = rnd.randbytes(w * 4)
        elif band == 4:  # blocks of 32x32 with statistics of their own: many Huffman groups
            if y % 32 == 0:
                blocks = [(rnd.randbytes(4), rnd.choice((1, 3, 7, 15, 31, 63, 127, 255)), rnd.randrange(4))
                          for _ in range(w // 32 + 1)]
            parts = []
            for base, amp, style in blocks:
                noise = rnd.randbytes(32 * 4)
                if style == 0:
                    parts.append(base * 32)
                elif style == 1:
                    parts.append(bytes((base[i & 3] + (noise[i] & amp)) & 255 for i in range(32 * 4)))
                elif style == 2:
                    parts.append(bytes((base[i & 3] ^ (amp & (i >> 2))) for i in range(32 * 4)))
                else:
                    parts.append(bytes((noise[i] & amp) | 128 if (i & 3) == 1 else base[i & 3] for i in range(32 * 4)))
            row = b"".join(parts)[: w * 4]
        else:  # runs of a few colors: palette, color cache
            n = {"pal2": 2, "pal4": 4, "pal16": 16, "pal200": 200}.get(kind, 5)
            parts = []
            left = w
            while left > 0:
                run = min(left, rnd.randint(1, 40))
                parts.append(colors[rnd.randrange(n)] * run)
                left -= run
            row = b"".join(parts)
            if y > 0 and rnd.random() < 0.3:
                row = rows[y - 1]
        rows.append(row)
    return rows


def set_alpha(rows, w, kind, seed):
    """Replaces the alpha channel."""
    rnd = random.Random(seed)
    out = []
    for y, row in enumerate(rows):
        row = bytearray(row)
        if kind == "levels" or kind == "levels40":  # a few levels in runs: paletted alpha
            levels = (0, 64, 128, 255) if kind == "levels" else range(8, 248, 6)
            a = bytearray()
            while len(a) < w:
                a += bytes([rnd.choice(levels)]) * rnd.randint(1, 60)
            row[3::4] = a[:w]
        elif kind == "gradient":
            row[3::4] = bytes(((x + 2 * y) >> 2) & 255 for x in range(w))
        elif kind == "noise":
            row[3::4] = rnd.randbytes(w)
        out.append(bytes(row))
    return out


def write_pam(path, w, h, rows):
    with open(path, "wb") as f:
        f.write(b"P7\nWIDTH %d\nHEIGHT %d\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n" % (w, h))
        for row in rows:
            f.write(row)


def main():
    cwebp, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    pam = os.path.join(out, "in.pam")
    made = []

    def encode(name, args):
        path = os.path.join(out, name + ".webp")
        subprocess.run([cwebp, "-quiet"] + args + [pam, "-o", path], check=True)
        made.append(path)

    # Lossless. GetWindowRows(2048) is 1066 rows, GetWindowRows(300) is 7056 rows.
    for kind, w, h in (("mixed", 2048, 1400), ("mixed", 300, 9000), ("noise", 1500, 1600),
                       ("pal2", 3000, 900), ("pal4", 2500, 1000), ("pal16", 2048, 1300),
                       ("pal200", 2048, 1300), ("runs", 4000, 700), ("patch", 1024, 1024)):
        write_pam(pam, w, h, image(kind, w, h, 1))
        # ("patch" at -z 8 has more Huffman groups than the first segment of HuffmanTables holds)
        for z in (0, 2, 5, 8) if kind == "patch" else (0, 2, 5):
            encode("ll_%s_%dx%d_z%d" % (kind, w, h, z), ["-lossless", "-z", str(z)])
    # Lossy with alpha. WebPGetAlphaWindowRows(1000) is 98 rows. The last two are for the
    # window of the lossless decoder in its mode of one byte per pixel (paletted alpha):
    # GetWindowRows(8000) is 304 rows, and 16000 pixels with 4 levels are packed to a width of
    # 4000, for which it is 570 rows.
    for kind, w, h in (("levels", 1000, 900), ("gradient", 1200, 700), ("noise", 640, 1500),
                       ("levels", 30, 5000), ("gradient", 4000, 300), ("levels40", 8000, 700),
                       ("levels", 16000, 1000)):
        write_pam(pam, w, h, set_alpha(image("mixed", w, h, 2), w, kind, 3))
        for filt in ("none", "fast", "best"):
            for method in (0, 1):
                encode("la_%s_%dx%d_%s_m%d" % (kind, w, h, filt, method),
                       ["-q", "30", "-m", "1", "-alpha_q", "100", "-alpha_filter", filt,
                        "-alpha_method", str(method)])
        encode("la_%s_%dx%d_q40" % (kind, w, h), ["-q", "30", "-m", "1", "-alpha_q", "40"])
        encode("la_%s_%dx%d_strong" % (kind, w, h), ["-q", "30", "-m", "1", "-strong", "-f", "60"])
        encode("la_%s_%dx%d_nofilter" % (kind, w, h), ["-q", "30", "-m", "1", "-f", "0"])
    os.remove(pam)

    # Corrupted copies: one byte changed, or cut short.
    rnd = random.Random(4)
    for path in made:
        data = open(path, "rb").read()
        for i in range(12):
            copy = bytearray(data)
            if i < 9:
                # mostly near the start, where the headers and the Huffman codes are
                limit = len(copy) if i % 3 == 0 else min(len(copy), 400 if i % 3 == 1 else 4000)
                copy[rnd.randrange(12, limit)] ^= 1 << rnd.randrange(8)
            else:
                copy = copy[: rnd.randrange(30, len(copy))]
            with open(path[:-5] + "_bad%02d.webp" % i, "wb") as f:
                f.write(copy)


main()
