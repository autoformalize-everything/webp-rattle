cs=["c%d"%i for i in range(9)]
L="[ "+", ".join(cs)+" ]"
def num(k):
    s="zero"
    for _ in range(k): s="(suc %s)"%s
    return s
bs=" ".join("b%d"%i for i in range(8))
bt="(" + ", ".join("b%d"%i for i in range(8)) + ", sv)"
import os
R=os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))+'/'
imports = open(R+'runs_tmp/P8/imports.txt').read()
hdr = open(R+'runs_tmp/P8/gen/res1_hdr.txt').read()
body = open(R+'runs_tmp/P8/gen/res1_a.txt').read()
for n in range(9):
    pat = " ∷ ".join(cs[:n]+["[]"])
    body += "nine (%s) len = absurd (omega (len))\n" % pat
body += "nine (%s) len = refl\n" % " ∷ ".join(cs+["[]"])
body += "nine (%s) len = absurd (omega (len))\n" % " ∷ ".join(cs+["c9","rest"])
body += open(R+'runs_tmp/P8/gen/res1_b.txt').read().replace("@CS@"," ".join(cs)).replace("@L@",L)
for k in range(8):
    body += "pack_lit %s %s v lt %s sv =\n    (omega %s, omega %s, refl, omega %s, omega %s)\n" % (" ".join(cs), num(k), bs, bt, bt, bt, bt)
body += "pack_lit %s (suc %s) v lt %s sv = absurd (omega (lt))\n" % (" ".join(cs), num(7).replace("zero","k"), bs)
body += open(R+'runs_tmp/P8/gen/res1_c.txt').read()
open(R+'runs_tmp/P8/gen/Residuals.part1','w').write(hdr+imports+body)
