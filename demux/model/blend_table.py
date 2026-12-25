# /// script
# dependencies = ["numpy"]
# ///
# The table of measured differences between libwebp's blend and the specification's, from the
# array that blend_model.py writes (lib - spec, min and max over all colours, per alpha pair):
#   uv run --no-project wip/demux/model/blend_model.py runs_tmp/P12/per_sa.npy
#   uv run --no-project wip/demux/model/blend_table.py runs_tmp/P12/per_sa.npy
import numpy as np, sys
per = np.load(sys.argv[1] if len(sys.argv) > 1 else 'runs_tmp/P12/per_sa.npy')  # [sa][da] -> (min,max) lib-spec over all (sc,dc)
mx = np.maximum(-per[:, :, 0], per[:, :, 1])
sa, da = np.meshgrid(np.arange(256), np.arange(256), indexing='ij')
tr = (sa > 0) & (sa < 255)
la = sa + ((da * (256 - sa)) >> 8)
print("translucent pairs:", int(tr.sum()))
for lo, hi in [(1, 1), (2, 3), (4, 7), (8, 15), (16, 31), (32, 63), (64, 127), (128, 191), (192, 254), (255, 255)]:
    m = tr & (la >= lo) & (la <= hi)
    if m.any():
        w = np.argwhere(m & (mx == mx[m].max()))[0]
        print(f"lib alpha {lo}..{hi}: pairs {int(m.sum())} max|diff| {int(mx[m].max())} at (sa,da)=({w[0]},{w[1]})")
for d in [0, 1, 2, 3, 4, 8]:
    m = tr & (mx <= d)
    print(f"pairs with max|diff| <= {d}: {int(m.sum())}")
# by destination alpha
for dlo, dhi in [(0, 0), (1, 1), (2, 3), (4, 7), (8, 15), (16, 31), (32, 63), (64, 127), (128, 191), (192, 254), (255, 255)]:
    m = tr & (da >= dlo) & (da <= dhi)
    w = np.argwhere(m & (mx == mx[m].max()))[0]
    print(f"da {dlo}..{dhi}: max|diff| {int(mx[m].max())} at (sa,da)=({w[0]},{w[1]})")
# max |diff| * lib alpha (how visible)
print("max over translucent pairs of max|diff| * lib_alpha:", int((mx * la)[tr].max()), "at", np.argwhere(tr & ((mx * la) == (mx * la)[tr].max()))[0])
# is |diff| bounded by something like 255/la ?
import math
viol = 0
worst = 0
for s in range(1, 255):
    for d in range(256):
        a = int(la[s, d]); m_ = int(mx[s, d])
        worst = max(worst, m_ * a)
print("worst mx*la", worst)
for lo in [1, 2, 4, 8, 16, 32, 64, 128]:
    m = tr & (da >= lo)
    print(f"da >= {lo}: max|diff| {int(mx[m].max())}")
    m = tr & (da >= lo) & (sa >= lo)
    print(f"  and sa >= {lo}: max|diff| {int(mx[m].max())}")
