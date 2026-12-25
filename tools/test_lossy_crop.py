#!/usr/bin/env python3
"""Compares dec_vp8_cli's mode `crop` with runs_tmp/ref_yuv_crop (libwebp, tools/ref_yuv_crop.c)
on the cropping and no-filter paths of the lossy decoder, which `ref_decode yuv` does not reach.

    uv run tools/test_lossy_crop.py [RESULTS [CLI [REF]]]

RESULTS is a result list of tools/test_lossy.sh (default runs_tmp/test_lossy.results): every
file that libwebp decodes there ("[OK w h]") is decoded again with five option sets: no crop
without the in-loop filter, and four crop windows drawn from the file's name (odd and even
corners, down to one pixel), two of them without the filter. Prints every case that differs or
aborts, then totals. Build runs_tmp/ref_yuv_crop with tools/build_ref_yuv_crop.sh first.
"""
import concurrent.futures as cf
import hashlib
import os
import random
import re
import subprocess
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
results = sys.argv[1] if len(sys.argv) > 1 else os.path.join(root, "runs_tmp/test_lossy.results")
cli = sys.argv[2] if len(sys.argv) > 2 else os.path.join(root, ".out-V/bin/dec_vp8_cli/dec_vp8_cli")
ref = sys.argv[3] if len(sys.argv) > 3 else os.path.join(root, "runs_tmp/ref_yuv_crop")

cases = []
for line in open(results):
    m = re.match(r"(SAME|DIFF) (\S+) .*\[OK (\d+) (\d+)\]", line)
    if not m:
        continue
    f, w, h = m.group(2), int(m.group(3)), int(m.group(4))
    rnd = random.Random(hashlib.sha256(os.path.basename(f).encode()).digest())
    cases.append((f, 0, 0, 0, 0, 1))
    for i in range(4):
        cw = rnd.randint(1, w) if i < 3 else 1
        ch = rnd.randint(1, h) if i < 3 else 1
        x = rnd.randint(0, w - cw)
        y = rnd.randint(0, h - ch)
        # libwebp snaps the corner to even coordinates and then wants the window inside.
        if (x & ~1) + cw > w or (y & ~1) + ch > h:
            continue
        cases.append((f, x, y, cw, ch, i & 1))


def run(prog, mode, case):
    f, x, y, w, h, bypass = case
    r = subprocess.run([prog] + mode + [str(x), str(y), str(w), str(h), str(bypass), f, "/dev/stdout"],
                       capture_output=True, timeout=300)
    return r.returncode, r.stdout


def one(case):
    rrc, r = run(ref, [], case)
    prc, p = run(cli, ["crop"], case)
    rh = r.split(b"\n", 1)[0][:40].decode("latin-1")
    ph = p.split(b"\n", 1)[0][:40].decode("latin-1")
    if rrc != 0:
        return "REFFAIL", case, rh, ph
    if prc != 0:
        return "ABORT", case, rh, ph
    return ("SAME" if p == r else "DIFF"), case, rh, ph


with cf.ThreadPoolExecutor(32) as ex:
    res = list(ex.map(one, cases))
count = {}
for kind, case, rh, ph in res:
    count[kind] = count.get(kind, 0) + 1
    if kind != "SAME":
        print(kind, *case, f"ref=[{rh}] port=[{ph}]")
print("--- totals: cases %d  identical %d  different %d  aborted %d  ref-failed %d" % (
    len(res), count.get("SAME", 0), count.get("DIFF", 0), count.get("ABORT", 0), count.get("REFFAIL", 0)))
