# Compares what `webp::decode_webp` says of files with what the specification (the Lean decoder) says.
#
#   python3 tools/judge.py WEBP_CLI WEBP_DIFF_RUN JOBS LIST [decode] [anim]
#
# WEBP_DIFF_RUN is ../fuzz/target/release/webp-diff-run, whose oracle `lean` is the Lean decoder. Prints
# a table of (what decode_webp said, what Lean said) with an example of each, and exits with 1 if one of
# the five rules is broken:
#   1. an image without a warning, and every image of Strict, is one that the specification accepts;
#   2. an image with a warning is one that the specification refuses;
#   3. Strict gives an image exactly if Lenient gives one without a warning;
#   4. Strict does not refuse (NotConforming) a file that the specification accepts.
#   5. a frame is not that of `webp_anim_decoder_get_next`, or Strict and Lenient differ in a frame.
# If the environment variable JUDGE_CACHE names a file, what the specification says is kept there: it does not depend on the port.
# (Files over WEBP_DIFF_MAX_PIXELS are not judged, and animations only with `anim`: AnimationDecoder, all frames.)
import collections, concurrent.futures, json, os, re, shutil, subprocess, sys, tempfile
cli, run, jobs, lst = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
kinds = sys.argv[5:] or ["decode", "anim"]
files = open(lst).read().split("\n")[:-1]
tmp = tempfile.mkdtemp()
env = dict(os.environ, WEBP_DIFF_DISABLE="image-webp,libwebp-anim,libwebp", WEBP_DIFF_FINDINGS="off")

# Many small parts, `jobs` at a time: files that take long do not hold up the others.
cache = os.environ.get("JUDGE_CACHE")
spec = {}
if cache and os.path.exists(cache): spec = {k: tuple(v) for k, v in json.load(open(cache)).items()}
parts = [files[i:i + 400] for i in range(0, len(files), 400)]
def work(i):
    open(f"{tmp}/{i}.l", "w").write("\n".join(parts[i]) + "\n")
    ok = True
    for k in kinds:
        ok &= subprocess.run([cli, "judge", f"{tmp}/{i}.l", f"{tmp}/{i}.{k}", k]).returncode == 0
    new = [f for f in parts[i] if f not in spec]
    with open(f"{tmp}/{i}.s", "w") as f:
        ok &= not new or subprocess.run([run] + new, env=env, stdout=f, stderr=subprocess.DEVNULL).returncode == 0
    return ok
with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
    if not all(pool.map(work, range(len(parts)))): sys.exit("a program failed")
for i in range(len(parts)):
    name = None
    for l in open(f"{tmp}/{i}.s", errors="replace"):
        if l.startswith("== "): name = re.sub(r" \(\d+ bytes\)$", "", l[3:].rstrip("\n"))
        m = re.match(r"\s+lean\s+(\w+)(.*)", l)
        if m: spec[name] = (m[1] if m[1] == "OK" else m[1] + re.sub(r"\d+", "N", m[2]), "animated=true" in m[2])
if cache: json.dump(spec, open(cache, "w"))
failed = False
for kind in kinds:
    port = {}
    for i in range(len(parts)):
        for l in open(f"{tmp}/{i}.{kind}"):
            a, w, s, f = l.rstrip("\n").split(" ", 3)
            port[f] = (a, w, s)
    table, example, bad = collections.Counter(), {}, collections.Counter()
    for f in files:
        p, (s, animated) = port[f], spec.get(f, ("?", False))
        if kind == "decode" and animated: s = "ANIM"
        k = (p, s); table[k] += 1; example.setdefault(k, f)
        if s.startswith("SKIP") or s == "?" or s == "ANIM" and p[0] != "OK": continue
        clean = p[0] == "OK" and p[1] == "-"
        if clean and s != "OK": bad["1: no warning, but the specification refuses", s] += 1
        if p[0] == "OK" and p[1] != "-" and s == "OK": bad["2: a warning, but the specification accepts", p[1]] += 1
        if (p[2] == "OK") != clean: bad["3: Strict differs from Lenient", str(p)] += 1
        if p[2] == "REFUSED" and s == "OK": bad["4: Strict refuses, but the specification accepts", str(p)] += 1
    print("====", kind)
    for (p, s), n in table.most_common():
        if p[0] == "OK" or s == "OK" or p[2] == "REFUSED" and n > 50: print(f"{n:7} {' '.join(p):22} spec: {s[:70]:70} {example[p, s]}")
    judged = [(p, n) for (p, s), n in table.items() if p[0] == "OK" and not s.startswith("SKIP")]
    print("files", len(files), " images", sum(n for (p, _), n in table.items() if p[0] == "OK"), " judged", sum(n for _, n in judged),
          " of them without a warning", sum(n for p, n in judged if p[1] == "-"))
    for (p, _), n in table.items():
        if p[0] in ("PIXELS", "COUNT") or p[2] == "DIFFERS": bad["5: other pixels, times or number of frames than the port's animation decoder, or than Lenient", str(p)] += n
    for k, n in bad.items(): print("BROKEN", k, n)
    failed |= bool(bad)
shutil.rmtree(tmp)
sys.exit(failed)
