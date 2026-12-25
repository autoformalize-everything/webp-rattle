import sys
sys.path.insert(0, '/tmp/claude-1000/s/923691727737/scratchpad')
from model import Spec, Port, position
# 1. One-byte partition [0x80]: first read at probability 0x80.
buf=[0x80]; d=Spec(buf,0,1); b=Port(buf)
print("N=1 [0x80]: port", b.get_bit(0x80), "spec", int(d.get(0x80)))
# 2. get_signed right after init: [0x00,0x80], then get_bit(prob=1).
buf=[0x00,0x80]; d=Spec(buf,0,2); b=Port(buf)
r=b.get_signed(5); s=d.get(128)
print("sign after init: port result", r, "spec bit", int(s), "port range+1", b.range+1, "spec range", d.range)
print("  next get_bit(1): port", b.get_bit(1), "spec", int(d.get(1)))
# 3. Past Within: [219,255], read at prob 128 until the first divergence.
buf=[219,255]; d=Spec(buf,0,2); b=Port(buf)
for i in range(200):
    n=position(b); eof=b.eof
    x=b.get_bit(128); y=int(d.get(128))
    if x!=y:
        print("past the end [219,255]: step", i, "position before", n, "8N", 8*len(buf), "eof before", eof, "port", x, "spec", y); break
else: print("no divergence")
