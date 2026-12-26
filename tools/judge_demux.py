# Compares `webp::demux_webp` with the demuxer of the specification in Lean: whether it accepts the file, and every field of every frame.
#
#   python3 tools/judge_demux.py WEBP_CLI WEBP_LEAN JOBS LIST
#
# WEBP_LEAN is ../webp-lean/.lake/build/bin/webp-lean. Exits with 1 if
#   1. demux_webp gives a result without a warning for a file that the specification refuses, or another result than it;
#   2. there is a warning about the chunks (not only about image data: `a`, `c`, `s`) and the specification accepts the file.
import collections, concurrent.futures, json, os, re, shutil, subprocess, sys, tempfile
cli, lean, jobs, lst = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
files = open(lst).read().split("\n")[:-1]
tmp = tempfile.mkdtemp()
cache = os.environ.get("JUDGE_DEMUX_CACHE")    # a file: what Lean says does not depend on the port
known = json.load(open(cache)) if cache and os.path.exists(cache) else {}
VP8L = int.from_bytes(b"VP8L", "little")

def layout(f):
    if f in known: return known[f]
    out = subprocess.run([lean, "layout", f], capture_output=True, text=True).stdout
    known[f] = out if out.startswith(("still", "animated")) else ""
    return known[f]

def spec(f):
    out = layout(f)
    if not out.startswith(("still", "animated")): return None
    pick = lambda name: int(re.search(rf"^{name}: (\d+)", out, re.M)[1])
    frames = []
    for part in ([out] if out.startswith("still") else re.findall(r"^frame \d+: .*", out, re.M)):
        a = re.search(r"alph\s*:=?\s*(?:some )?\(?(?:\{ tag := (\d+), off := (\d+), size := (\d+)|none)", part)
        b = re.search(r"bits\s*:=?\s*\{ tag := (\d+), off := (\d+), size := (\d+)", part)
        start = int(a[2]) if a[1] and int(b[1]) != VP8L else int(b[2])    # 'ALPH' beside 'VP8L' is ignored
        data = (start - 8, int(b[2]) + int(b[3]) + int(b[3]) % 2 - start + 8)
        if out.startswith("still"): frames.append(data)
        else:
            g = lambda n: re.search(rf"\b{n} := (\w+)", part)[1]
            frames.append((g("x"), g("y"), g("width"), g("height"), g("duration"), g("blend"), g("dispose")) + data)
    if out.startswith("still"): return ("still", frames)
    c = re.search(r"canvasWidth := (\d+), canvasHeight := (\d+)", out)
    return ("animated", c[1], c[2], pick("loopCount"), pick("background"), frames)

def port(line):
    m = re.match(r"  (\d+) (\d+) (\d+) (\d+) \[(.*?)\] ", line)
    frames = [tuple(x) for x in re.findall(r"x: (\d+), y: (\d+), width: (\d+), height: (\d+), duration: (\d+), blend: (\w+), dispose: (\w+), "
                                            r"has_alpha: \w+, data: Span \{ offset: (\d+), size: (\d+)", m[5])]
    return (m[1], m[2], int(m[3]), int(m[4]), [f[:7] + (int(f[7]), int(f[8])) for f in frames])

def work(i):
    part = files[i:i + 400]
    open(f"{tmp}/{i}.l", "w").write("\n".join(part) + "\n")
    subprocess.run([cli, "judge", f"{tmp}/{i}.l", f"{tmp}/{i}.o", "demux"], check=True)
    count, bad, last = collections.Counter(), [], None
    for l in open(f"{tmp}/{i}.o"):
        if not l.startswith("  "):
            last = l.rstrip("\n").split(" ", 3); s = spec(last[3])
            count[(last[0], last[1], s and s[0])] += 1
            if s and set(last[1]) - set("-acs"): bad.append(("2: a warning, but the specification accepts", last))
            if s and last[2] == "REFUSED" and last[1] == "-" and last[0] == "OK": bad.append(("Strict differs", last))
        elif last[1] == "-":
            p = port(l)
            if s is None: bad.append(("1: no warning, but the specification refuses", last))
            elif s[0] == "still" and [f[7:] for f in p[4]] != s[1] or s[0] == "animated" and p != s[1:]: bad.append(("1: another result", last))
    return count, bad
total, bad = collections.Counter(), []
with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
    for c, b in pool.map(work, range(0, len(files), 400)): total += c; bad += b
shutil.rmtree(tmp)
if cache: json.dump(known, open(cache, "w"))
for (p, w, s), n in total.most_common(40):
    if p == "OK" or s: print(f"{n:7} {p} {w:6} spec: {s}")
print("files", len(files))
for b in bad[:20]: print("BROKEN", *b)
print("broken", len(bad)); sys.exit(bool(bad))
