# Runs libwebp (plain C), the port, the RFC 6386 reference decoder (dixie) and the Lean
# specification on the files of make.py and compares the planes.
# Run: uv run --no-project run.py   (needs tools/ref_decode and bazel-bin/cli/webp_cli)
import glob, os, subprocess, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(H + '/../../..'); W = R + '/webp-rattle'
def run(*cmd): return subprocess.run(cmd, capture_output=True, text=True)
with tempfile.TemporaryDirectory() as T:
    o = T + '/o'
    def out(*cmd):
        if os.path.exists(o): os.remove(o)
        r = run(*cmd)
        return (open(o, 'rb').read() if os.path.exists(o) else b''), r
    for f in sorted(glob.glob(H + '/*.vp8')):
        b = f[:-4]
        lib = out(W + '/tools/ref_decode', 'yuv', b + '.webp', o)[0]
        head, lib = lib.split(b'\n', 1)
        rgba = [out(x, 'still', b + '.webp', o)[0] for x in (W + '/tools/ref_decode', os.environ.get('WEBP_CLI', W + '/bazel-bin/cli/webp_cli'))]
        spec, dixie = out(R + '/webp-lean/.lake/build/bin/vp8-check', f, 'yuv', o, 'spec')[0], out(R + '/build/dixie/dixie_dec', f, o)[0]
        n = len(spec); dixie = dixie[-n:] if n else dixie
        d = [abs(x - y) for x, y in zip(lib, spec) if x != y]
        print(f'{os.path.basename(b):28} libwebp {head.decode():9} port=libwebp {rgba[0] == rgba[1]}  dixie=spec {dixie == spec and n > 0}'
              f'  libwebp against spec: {len(d)} of {n} samples differ, by at most {max(d or [0])}')
