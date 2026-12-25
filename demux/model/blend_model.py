# /// script
# dependencies = ["numpy"]
# ///
"""libwebp's BlendPixelNonPremult against the specification's blend_alpha / blend_color.

Both formulas are computed for every source alpha, destination alpha, source channel and
destination channel (256^4 inputs). Run: uv run wip/demux/model/blend_model.py

lib_*  : src/demux/anim_decode.c (BlendPixelNonPremult, BlendChannelNonPremult), as ported.
spec_* : spec/specs/Anim.antt (round_div, blend_alpha, blend_color).
"""
import sys
import numpy as np


def lib_dst_factor(sa, da):
    return (da * (256 - sa)) >> 8


def lib_alpha(sa, da):
    """Alpha that blend_pixel_non_premult returns (sa == 0: the destination's)."""
    return np.where(sa == 0, da, sa + lib_dst_factor(sa, da))


def lib_channel(sc, sa, dc, da):
    """One channel of blend_pixel_non_premult (sa == 0: the destination's)."""
    dfa = lib_dst_factor(sa, da)
    ba = sa + dfa
    scale = (1 << 24) // np.maximum(ba, 1)
    out = ((sc * sa + dc * dfa) * scale) >> 24
    return np.where(sa == 0, dc, out)


def round_div(n, d):
    return (2 * n + d) // (2 * d)


def spec_alpha(sa, da):
    return round_div(255 * sa + da * (255 - sa), 255)


def spec_channel(sc, sa, dc, da):
    den = 255 * sa + da * (255 - sa)
    out = round_div(255 * sc * sa + dc * da * (255 - sa), np.maximum(den, 1))
    return np.where(den == 0, 0, out)


def main():
    A = np.arange(256, dtype=np.int64)
    # ---- alpha: all 65536 pairs
    sa, da = np.meshgrid(A, A, indexing="ij")
    la, pa = lib_alpha(sa, da), spec_alpha(sa, da)
    diff = la - pa
    print("alpha: pairs", diff.size, "equal", int((diff == 0).sum()),
          "lib-spec min", int(diff.min()), "max", int(diff.max()))
    for v in sorted(set(diff.ravel().tolist())):
        idx = np.argwhere(diff == v)[0]
        print(f"  lib-spec = {v:+d}: {int((diff == v).sum())} pairs, first (sa,da)={tuple(int(t) for t in idx)}"
              f" lib={int(la[tuple(idx)])} spec={int(pa[tuple(idx)])}")
    for name, mask in [("sa=0", sa == 0), ("sa=255", sa == 255), ("da=0", da == 0), ("da=255", da == 255)]:
        d = diff[mask]
        print(f"  alpha where {name}: min {int(d.min())} max {int(d.max())}")
    # the overflow guard of the port: blend_unscaled * scale < 2^32, result < 256
    # ---- channels: all 256^4
    sc, dc = np.meshgrid(A, A, indexing="ij")
    stats = {}
    worst = {}

    def note(key, d, s_a, d_a):
        lo, hi = int(d.min()), int(d.max())
        ne = int((d != 0).sum())
        cur = stats.get(key, [0, 0, 0, 0])
        cur[2] += ne
        cur[3] += d.size
        if lo < cur[0]:
            cur[0] = lo
            i = np.argwhere(d == lo)[0]
            worst[(key, "min")] = (int(i[0]), s_a, int(i[1]), d_a)
        if hi > cur[1]:
            cur[1] = hi
            i = np.argwhere(d == hi)[0]
            worst[(key, "max")] = (int(i[0]), s_a, int(i[1]), d_a)
        stats[key] = cur

    max_prod = 0
    max_out = 0
    per_sa = np.zeros((256, 256, 2), dtype=np.int64)  # [sa][da] -> (min, max) of lib-spec
    for s_a in range(256):
        for d_a in range(256):
            lc = lib_channel(sc, s_a, dc, d_a)
            pc = spec_channel(sc, s_a, dc, d_a)
            d = lc - pc
            per_sa[s_a, d_a] = (d.min(), d.max())
            if s_a != 0:
                dfa = (d_a * (256 - s_a)) >> 8
                ba = s_a + dfa
                scale = (1 << 24) // ba
                prod = (sc * s_a + dc * dfa) * scale
                max_prod = max(max_prod, int(prod.max()))
                max_out = max(max_out, int((prod >> 24).max()))
                assert ba < 256
            note("all", d, s_a, d_a)
            if s_a == 0:
                note("sa=0", d, s_a, d_a)
                note("sa=0,da>0", d, s_a, d_a) if d_a > 0 else note("sa=0,da=0", d, s_a, d_a)
            elif s_a == 255:
                note("sa=255 (pixel function; the row loop never calls it)", d, s_a, d_a)
            else:
                note("0<sa<255", d, s_a, d_a)
                if d_a == 0:
                    note("0<sa<255,da=0", d, s_a, d_a)
                elif d_a == 255:
                    note("0<sa<255,da=255", d, s_a, d_a)
                else:
                    note("0<sa<255,0<da<255", d, s_a, d_a)
        if s_a % 32 == 0:
            print("  .. sa", s_a, file=sys.stderr, flush=True)
    print("largest blend_unscaled * scale:", max_prod, "< 2^32:", max_prod < 2 ** 32, " largest channel:", max_out)
    print("channels (lib - spec): min, max, inputs that differ, inputs")
    for k, v in stats.items():
        print(f"  {k}: min {v[0]:+d} max {v[1]:+d} differ {v[2]} of {v[3]}")
        for w in ("min", "max"):
            if (k, w) in worst:
                s_c, s_a, d_c, d_a = worst[(k, w)]
                l = int(lib_channel(np.int64(s_c), np.int64(s_a), np.int64(d_c), np.int64(d_a)))
                p = int(spec_channel(np.int64(s_c), np.int64(s_a), np.int64(d_c), np.int64(d_a)))
                print(f"     {w}: (sc,sa,dc,da)=({s_c},{s_a},{d_c},{d_a}) lib={l} spec={p}")
    # (sa, da) pairs on which every channel value agrees
    eq_pairs = (per_sa[:, :, 0] == 0) & (per_sa[:, :, 1] == 0)
    print("alpha pairs (sa,da) with all 65536 channel inputs equal:", int(eq_pairs.sum()))
    tr = eq_pairs[1:255]
    print("  of them translucent (0<sa<255):", int(tr.sum()), [(int(a) + 1, int(b)) for a, b in np.argwhere(tr)][:40])
    np.save(sys.argv[1], per_sa) if len(sys.argv) > 1 else None


if __name__ == "__main__":
    main()
