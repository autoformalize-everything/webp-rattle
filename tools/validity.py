# Compares only the verdicts of libwebp and the port: does each accept a file? For every file and each of
#   info    WebPGetFeatures gives OK
#   still   WebPDecode gives OK
#   open    WebPAnimDecoderNew gives a decoder
#   anim    ... and all frames that it announces are decoded
#   demux   WebPDemux gives a demuxer
# prints the files on which one accepts and the other refuses, and a table of the counts.
#
#   uv run --no-project tools/validity.py CLI REF REF_DEMUX JOBS LISTFILE > out
import subprocess, sys, collections
from concurrent.futures import ThreadPoolExecutor
cli, ref, refd, jobs = sys.argv[1:4] + [int(sys.argv[4])]
files = open(sys.argv[5]).read().split("\n")[:-1]

def run(cmd):
    p = subprocess.run(["timeout", "60"] + cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return p.returncode, p.stdout

def anim(rc, o):
    if rc: return ("crash%d" % rc,) * 2
    if not o.startswith(b"OK "): return "no", "no"
    line = o[:o.index(b"\n")].split()
    w, h, n = int(line[1]), int(line[2]), int(line[5])
    pos, shown = o.index(b"\n") + 1, 0
    while pos < len(o) and o[pos:pos + 6] == b"FRAME ":
        pos = o.index(b"\n", pos) + 1 + w * h * 4
        shown += 1
    return "yes", "yes" if o[pos:] == b"" and shown == n else "no"

def plain(rc, o, good=b"OK "):
    if rc: return "crash%d" % rc
    return "yes" if o.startswith(good) else "no"

def one(f):
    rc, o = run([ref, "info", f, "/dev/stdout"])
    big = False
    if o.startswith(b"OK "):
        l = o.split()
        big = int(l[1]) * int(l[2]) > 1 << 22
    res = {"info": (plain(rc, o), plain(*run([cli, "info", f, "/dev/stdout"])))}
    res["demux"] = tuple(plain(*run(c), good=b"full OK") for c in ([refd, f, "/dev/stdout"], [cli, "demux", f, "/dev/stdout"]))
    if not big:
        a = run([ref, "still", f, "/dev/stdout"]); b = run([cli, "still", f, "/dev/stdout"])
        res["still"] = (plain(*a), plain(*b))
        a = anim(*run([ref, "anim", f, "/dev/stdout"])); b = anim(*run([cli, "anim", f, "/dev/stdout"]))
        res["open"] = (a[0], b[0]); res["anim"] = (a[1], b[1])
    return f, res

n = collections.Counter()
with ThreadPoolExecutor(jobs) as ex:
    for f, res in ex.map(one, files):
        for k, (a, b) in res.items():
            n[k, a, b] += 1
            if a != b: print("DIFFER %s libwebp=%s port=%s %s" % (k, a, b, f))
print("--- %d files" % len(files))
for k in ("info", "still", "demux", "open", "anim"):
    print("%-6s" % k, "  ".join("libwebp=%s port=%s: %d" % (a, b, c) for (m, a, b), c in sorted(n.items()) if m == k))
