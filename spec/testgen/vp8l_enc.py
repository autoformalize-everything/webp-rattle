"""A small writer of VP8L bitstreams (RFC 9649 §3), for test inputs. It makes syntactically valid
streams from chosen symbols; it is no encoder of images."""
import math

class BW:
    def __init__(self):
        self.bits = []
    def put(self, v, n):
        assert 0 <= v < (1 << n) or n == 0 and v == 0, (v, n)
        for i in range(n):
            self.bits.append((v >> i) & 1)
    def pos(self):
        return len(self.bits)
    def bytes(self):
        b = self.bits + [0] * (-len(self.bits) % 8)
        return [sum(b[i + j] << j for j in range(8)) for i in range(0, len(b), 8)]

ORDER = [17, 18, 0, 1, 2, 3, 4, 5, 16, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]

def canon(lens):
    """symbol -> (codeword, length), RFC 1951 §3.2.2"""
    maxl = max(lens) if lens else 0
    bl = [0] * (maxl + 2)
    for l in lens:
        if l:
            bl[l] += 1
    nc = [0] * (maxl + 2)
    code = 0
    for b in range(1, maxl + 1):
        code = (code + bl[b - 1]) << 1
        nc[b] = code
    out = {}
    for s, l in enumerate(lens):
        if l:
            out[s] = (nc[l], l)
            nc[l] += 1
    return out

def complete_lens(used, size):
    used = sorted(set(used))
    lens = [0] * size
    n = len(used)
    if n == 1:
        lens[used[0]] = 1
        return lens
    k = math.ceil(math.log2(n))
    short = (1 << k) - n
    for j, u in enumerate(used):
        lens[u] = k - 1 if j < short else k
    return lens

class Code:
    def __init__(self, lens):
        self.lens = lens
        self.codes = canon(lens)
        self.single = sum(1 for l in lens if l) == 1
    def put(self, bw, s):
        assert s in self.codes, (s, self.lens)
        if self.single:
            return
        c, l = self.codes[s]
        for i in reversed(range(l)):
            bw.put((c >> i) & 1, 1)

def tokens_for(lens, upto):
    toks, i, prev = [], 0, 8
    while i < upto:
        l = lens[i]
        j = i
        while j < upto and lens[j] == l:
            j += 1
        run = j - i
        if l == 0 and run >= 3:
            r = min(run, 138)
            toks.append((18, r - 11, 7) if r >= 11 else (17, r - 3, 3))
            i += r
        elif l != 0 and l == prev and run >= 3:
            r = min(run, 6)
            toks.append((16, r - 3, 2))
            i += r
        else:
            toks.append((l, 0, 0))
            i += 1
            if l != 0:
                prev = l
    return toks

def put_normal(bw, lens, use_max=False):
    size = len(lens)
    upto = size
    if use_max:
        last = max(i for i, l in enumerate(lens) if l) + 1
        if len(tokens_for(lens, last)) >= 2:
            upto = last
        else:
            use_max = False
    toks = tokens_for(lens, upto)
    cl_lens = complete_lens([t[0] for t in toks], 19)
    cl = Code(cl_lens)
    ncl = max(4, 1 + max(i for i, s in enumerate(ORDER) if cl_lens[s]))
    bw.put(0, 1)
    bw.put(ncl - 4, 4)
    for i in range(ncl):
        bw.put(cl_lens[ORDER[i]], 3)
    if use_max:
        bw.put(1, 1)
        n = len(toks) - 2
        x = 0
        while n >= (1 << (2 + 2 * x)):
            x += 1
        bw.put(x, 3)
        bw.put(n, 2 + 2 * x)
    else:
        bw.put(0, 1)
    for s, ev, eb in toks:
        cl.put(bw, s)
        bw.put(ev, eb)

def put_code(bw, used, size, kind='auto', use_max=False):
    used = sorted(set(used)) or [0]
    if kind == 'auto':
        kind = 'simple' if len(used) <= 2 and all(u < 256 for u in used) else 'normal'
    if kind == 'simple':
        assert len(used) <= 2 and all(u < 256 for u in used)
        bw.put(1, 1)
        bw.put(len(used) - 1, 1)
        if used[0] < 2:
            bw.put(0, 1)
            bw.put(used[0], 1)
        else:
            bw.put(1, 1)
            bw.put(used[0], 8)
        if len(used) == 2:
            bw.put(used[1], 8)
        lens = [0] * size
        for u in used:
            lens[u] = 1
    else:
        lens = complete_lens(used, size)
        put_normal(bw, lens, use_max)
    return Code(lens)

def prefix_encode(v):
    """a length or a distance code v >= 1 -> (prefix code, extra bits, extra value)"""
    v -= 1
    if v < 4:
        return v, 0, 0
    for c in range(4, 40):
        eb = (c - 2) >> 1
        off = (2 + (c & 1)) << eb
        if off <= v < off + (1 << eb):
            return c, eb, v - off
    raise ValueError(v)

def lit(p):
    return ('lit', p)

def put_data(bw, w, h, toks, cache_bits=0, group_of=None, ngroups=1, kind='auto', use_max=False):
    """prefix codes and pixels. toks: ('lit', argb) | ('copy', length, distance code) | ('cache', index)"""
    used = [dict(g=set(), r=set(), b=set(), a=set(), d=set()) for _ in range(ngroups)]
    i = 0
    where = []
    for t in toks:
        g = group_of(i % w, i // w) if group_of else 0
        where.append(g)
        if t[0] == 'lit':
            p = t[1]
            used[g]['g'].add((p >> 8) & 255); used[g]['r'].add((p >> 16) & 255)
            used[g]['b'].add(p & 255); used[g]['a'].add(p >> 24)
            i += 1
        elif t[0] == 'copy':
            used[g]['g'].add(256 + prefix_encode(t[1])[0])
            used[g]['d'].add(prefix_encode(t[2])[0])
            i += t[1]
        else:
            used[g]['g'].add(280 + t[1])
            i += 1
    assert i == w * h, (i, w, h)
    sizes = dict(g=280 + ((1 << cache_bits) if cache_bits else 0), r=256, b=256, a=256, d=40)
    codes = []
    for g in range(ngroups):
        codes.append({k: put_code(bw, used[g][k], sizes[k], kind, use_max) for k in 'grbad'})
    for t, g in zip(toks, where):
        c = codes[g]
        if t[0] == 'lit':
            p = t[1]
            c['g'].put(bw, (p >> 8) & 255); c['r'].put(bw, (p >> 16) & 255)
            c['b'].put(bw, p & 255); c['a'].put(bw, p >> 24)
        elif t[0] == 'copy':
            lc, leb, lev = prefix_encode(t[1])
            c['g'].put(bw, 256 + lc); bw.put(lev, leb)
            dc, deb, dev = prefix_encode(t[2])
            c['d'].put(bw, dc); bw.put(dev, deb)
        else:
            c['g'].put(bw, 280 + t[1])

def put_cache_info(bw, cache_bits):
    if cache_bits:
        bw.put(1, 1); bw.put(cache_bits, 4)
    else:
        bw.put(0, 1)

def put_entropy_image(bw, w, h, toks, cache_bits=0, **kw):
    """§3.8.3 entropy-coded-image"""
    put_cache_info(bw, cache_bits)
    put_data(bw, w, h, toks, cache_bits, **kw)

def put_spatial_image(bw, w, h, toks, cache_bits=0, meta=None, **kw):
    """§3.8.3 spatially-coded-image. meta = (prefix_bits, [group index of each block])"""
    put_cache_info(bw, cache_bits)
    if meta:
        pb, groups = meta
        pw = (w + (1 << pb) - 1) >> pb
        ph = (h + (1 << pb) - 1) >> pb
        assert len(groups) == pw * ph
        bw.put(1, 1); bw.put(pb - 2, 3)
        put_entropy_image(bw, pw, ph, [lit(g << 8) for g in groups])
        put_data(bw, w, h, toks, cache_bits, group_of=lambda x, y: groups[(y >> pb) * pw + (x >> pb)],
                 ngroups=max(groups) + 1, **kw)
    else:
        bw.put(0, 1)
        put_data(bw, w, h, toks, cache_bits, **kw)

def put_header(bw, w, h, alpha=0, version=0, signature=0x2f):
    bw.put(signature, 8); bw.put(w - 1, 14); bw.put(h - 1, 14); bw.put(alpha, 1); bw.put(version, 3)

def put_transform_sub(bw, ty, w, h, bits, sub, **kw):
    """predictor (0) or color (1) transform with its sub-resolution image `sub` (argb values)"""
    bw.put(1, 1); bw.put(ty, 2); bw.put(bits - 2, 3)
    sw = (w + (1 << bits) - 1) >> bits
    sh = (h + (1 << bits) - 1) >> bits
    assert len(sub) == sw * sh
    put_entropy_image(bw, sw, sh, [lit(p) for p in sub], **kw)

def put_subtract_green(bw):
    bw.put(1, 1); bw.put(2, 2)

def put_palette(bw, raw, **kw):
    """color indexing transform; `raw` are the stored (delta-coded) entries"""
    bw.put(1, 1); bw.put(3, 2); bw.put(len(raw) - 1, 8)
    put_entropy_image(bw, len(raw), 1, [lit(p) for p in raw], **kw)

def end_transforms(bw):
    bw.put(0, 1)
