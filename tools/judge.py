# Compares what `webp::decode_webp` says of files with what the specification (the Lean decoder) says.
#
#   python3 tools/judge.py WEBP_CLI WEBP_DIFF_RUN JOBS LIST
#
# WEBP_DIFF_RUN is ../fuzz/target/release/webp-diff-run, whose oracle `lean` is the Lean decoder. Prints
# a table of (what decode_webp said, what Lean said) with an example of each, and exits with 1 if one of
# the three rules is broken:
#   1. an image without a warning, and every image of Strict, is one that the specification accepts;
#   2. an image with a warning is one that the specification refuses;
#   3. Strict gives an image exactly if Lenient gives one without a warning.
# (Files over WEBP_DIFF_MAX_PIXELS and animations are not judged.)
import collections, os, re, subprocess, sys, tempfile
cli, run, jobs, lst = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
files = open(lst).read().split("\n")[:-1]
tmp = tempfile.mkdtemp()
env = dict(os.environ, WEBP_DIFF_DISABLE="image-webp,libwebp-anim,libwebp", WEBP_DIFF_FINDINGS="off")
procs = []
for i in range(jobs):
    part = files[i::jobs]
    if not part: continue
    open(f"{tmp}/{i}.l", "w").write("\n".join(part) + "\n")
    procs.append(subprocess.Popen([cli, "judge", f"{tmp}/{i}.l", f"{tmp}/{i}.p"]))
    procs.append(subprocess.Popen(["xargs", "-d", "\n", "-n", "500", "-a", f"{tmp}/{i}.l", run], env=env,
                                  stdout=open(f"{tmp}/{i}.s", "w"), stderr=subprocess.DEVNULL))
if any([p.wait() for p in procs]): sys.exit("a program failed")
spec, port = {}, {}
for i in range(min(jobs, len(files))):
    name = None
    for l in open(f"{tmp}/{i}.s", errors="replace"):
        if l.startswith("== "): name = re.sub(r" \(\d+ bytes\)$", "", l[3:].rstrip("\n"))
        m = re.match(r"\s+lean\s+(\w+)(.*)", l)
        if m:
            animated = "animated=true" in m[2]
            spec[name] = "OK" if m[1] == "OK" and not animated else "ANIM" if animated else m[1] + re.sub(r"\d+", "N", m[2])
    for l in open(f"{tmp}/{i}.p"):
        a, w, s, f = l.rstrip("\n").split(" ", 3)
        port[f] = (a, w, s)
table, example, bad = collections.Counter(), {}, collections.Counter()
for f in files:
    p, s = port[f], spec.get(f, "?")
    k = (p, s); table[k] += 1; example.setdefault(k, f)
    if s.startswith("SKIP") or s in ("?", "ANIM") and p[0] != "OK": continue
    clean = p[0] == "OK" and p[1] == "-"
    if clean and s != "OK": bad["1: no warning, but the specification refuses", s] += 1
    if p[0] == "OK" and p[1] != "-" and s == "OK": bad["2: a warning, but the specification accepts", p[1]] += 1
    if (p[2] == "OK") != clean: bad["3: Strict differs from Lenient", str(p)] += 1
for (p, s), n in table.most_common():
    if p[0] == "OK" or s == "OK" or p[2] == "REFUSED" and n > 50: print(f"{n:7} {' '.join(p):22} spec: {s[:70]:70} {example[p, s]}")
print("files", len(files), " images", sum(n for (p, _), n in table.items() if p[0] == "OK"),
      " without a warning", sum(n for (p, _), n in table.items() if p[:2] == ("OK", "-")))
for k, n in bad.items(): print("BROKEN", k, n)
sys.exit(bool(bad))
