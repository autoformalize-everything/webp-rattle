# A VP8 key frame on which libwebp's "no coefficients" flag and RFC 6386's `eob_mask` differ
# (notes/P8b.md, Finding A). 32 x 16 pixels, two macroblocks:
#   0: V/DC prediction, one Y2 coefficient that makes its 4-pixel rows differ;
#   1: H_PRED, so it copies those rows; its Y2 block is sixteen DCT_0 tokens without an end of
#      block (zero-tokens.webp), or an end of block at once (control.webp); nothing else.
# More cases are described where they are written, below.
# Run: uv run --no-project make.py OUT_DIR
import re, struct, sys, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..'))
src = open(ROOT + '/libwebp/src/dec/tree_dec.c').read()
def table(name):
    i = src.index('CoeffsProba0[NUM' if name == 0 else 'CoeffsUpdateProba[NUM')
    body = re.sub(r'//.*|/\*.*?\*/', '', src[src.index('{', src.index('=', i)):src.index('};', i)])
    v = [int(x) for x in re.findall(r'\d+', body)]
    assert len(v) == 4 * 8 * 3 * 11, len(v)
    return lambda t, b, c, p: v[((t * 8 + b) * 3 + c) * 11 + p]
P0, PU = table(0), table(1)
BAND = [0, 1, 2, 3, 6, 4, 5, 6, 6, 6, 6, 6, 6, 6, 6, 7]

class Enc:                                   # the boolean encoder of RFC 6386, section 7.3
    def __init__(s): s.out, s.rng, s.bottom, s.cnt = bytearray(), 255, 0, 24
    def carry(s):
        i = len(s.out) - 1
        while s.out[i] == 255: s.out[i] = 0; i -= 1
        s.out[i] += 1
    def bit(s, b, p=128):
        split = 1 + (((s.rng - 1) * p) >> 8)
        if b: s.bottom += split; s.rng -= split
        else: s.rng = split
        while s.rng < 128:
            s.rng <<= 1
            if s.bottom >> 31 & 1: s.carry()
            s.bottom = s.bottom << 1 & 0xffffffff
            s.cnt -= 1
            if s.cnt == 0:
                s.out.append(s.bottom >> 24); s.bottom &= 0xffffff; s.cnt = 8
        # a carry out of 32 bits cannot happen before the shift above
    def uint(s, v, n):
        for i in reversed(range(n)): s.bit(v >> i & 1)
    def done(s):
        for _ in range(40): s.bit(0)
        return bytes(s.out)

def header(level, q, modes, log2parts=0, probs={}):
    """`modes`: per macroblock 'DC', 'H' or 'V' (chroma DC); `probs`: {(t, b, c, p): new value}."""
    e = Enc()
    e.uint(0, 2)                             # color space, clamping type
    e.bit(0)                                 # no segmentation
    e.bit(0); e.uint(level, 6); e.uint(0, 3); e.bit(0)   # normal filter, level, sharpness, no deltas
    e.uint(log2parts, 2)
    e.uint(q, 7)
    for _ in range(5): e.bit(0)
    e.bit(0)                                 # refresh entropy
    for t in range(4):
        for b in range(8):
            for c in range(3):
                for p in range(11):
                    new = probs.get((t, b, c, p))
                    e.bit(new is not None, PU(t, b, c, p))
                    if new is not None: e.uint(new, 8)
    e.bit(0)                                 # no mb_skip_coeff
    for m in modes:
        e.bit(1, 145)
        if m == 'H': e.bit(1, 156); e.bit(0, 128)
        else: e.bit(0, 156); e.bit(m == 'V', 163)
        e.bit(0, 142)
    return e.done()

CAT6 = [254, 254, 243, 230, 196, 177, 153, 140, 133, 130, 129]

class Tokens:
    """One token partition. `left` and `top` are the non-zero contexts (Y2, 4 Y, 2 U, 2 V)."""
    def __init__(s, probs={}): s.e, s.probs, s.left, s.top = Enc(), probs, [0] * 9, {}
    def block(s, t, ctx, first, coeffs):
        e, after_zero = s.e, False
        for n, v in enumerate(coeffs, first):
            pr = lambda p: s.probs.get((t, BAND[n], ctx, p), P0(t, BAND[n], ctx, p))
            if not after_zero: e.bit(1, pr(0))
            if v == 0: e.bit(0, pr(1)); ctx, after_zero = 0, True; continue
            e.bit(1, pr(1))
            if abs(v) == 1: e.bit(0, pr(2)); nctx = 1
            else:
                assert abs(v) >= 67
                for p in (2, 3, 6, 8, 10): e.bit(1, pr(p))
                for i, p in enumerate(CAT6): e.bit((abs(v) - 67) >> (10 - i) & 1, p)
                nctx = 2
            e.bit(v < 0); ctx, after_zero = nctx, False
        n = first + len(coeffs)
        if n < 16:
            assert not after_zero
            e.bit(0, s.probs.get((t, BAND[n], ctx, 0), P0(t, BAND[n], ctx, 0)))
        return int(bool(coeffs))
    def mb(s, x, y2=[], y={}, u={}, v={}, b_pred=False):
        """A macroblock; `y`, `u`, `v`: {block index: coefficients}. B_PRED has no Y2 block."""
        top = s.top.setdefault(x, [0] * 9)
        if not b_pred: s.left[0] = top[0] = s.block(1, s.left[0] + top[0], 0, y2)
        for t, base, side, first, coeffs in ((3, 1, 4, 0, y) if b_pred else (0, 1, 4, 1, y), (2, 5, 2, 0, u), (2, 7, 2, 0, v)):
            for i in range(side * side):
                r, c = base + i // side, base + i % side
                s.left[r] = top[c] = s.block(t, s.left[r] + top[c], first, coeffs.get(i, []))

def write(name, w, h, p0, parts):
    sizes = b''.join(struct.pack('<I', len(p))[:3] for p in parts[:-1])
    vp8 = struct.pack('<I', 1 << 4 | len(p0) << 5)[:3] + b'\x9d\x01\x2a' + struct.pack('<HH', w, h) + p0 + sizes + b''.join(parts)
    body = b'WEBPVP8 ' + struct.pack('<I', len(vp8)) + vp8 + b'\0' * (len(vp8) & 1)
    open(f'{out}/{name}.vp8', 'wb').write(vp8)
    open(f'{out}/{name}.webp', 'wb').write(b'RIFF' + struct.pack('<I', len(body)) + body)

out = sys.argv[1]
ROWS, COLS = [0, 0, 1], [0, 1]               # a Y2 coefficient: rows, or columns, of blocks differ

# The first two, and two more second macroblocks in the same place. `lone-dc`: one chroma DC
# coefficient 512 at quantizer 128: 65536, which is 0 in 16 bits. `uv-zero-run`: the sixteen zero
# tokens are in a chroma block, where libwebp does count them: all decoders agree on this one.
quant = open(ROOT + '/libwebp/src/dec/quant_dec.c').read()
dc = [int(x) for x in re.findall(r'\d+', quant[quant.index('{', quant.index('kDcTable[128]')):quant.index('};')])]
for name, q, second in (('zero-tokens', 127, dict(y2=[0] * 16)), ('control', 127, {}),
                        ('lone-dc', dc.index(128), dict(u={0: [512]})), ('uv-zero-run', 127, dict(u={0: [0] * 16}))):
    t = Tokens(); t.mb(0, y2=ROWS); t.mb(1, **second)
    write(name, 32, 16, header(40, q, ['DC', 'H']), [t.e.done()])

# One-byte partition: 16 x 32, two partitions; the second macroblock (V_PRED) has the partition
# 0x80 (or 0x00, the control). RFC 6386's reference decoder starts a partition of one byte at
# value 0 and reads zeros; libwebp loads the byte. With the probabilities below libwebp reads a
# zero run in chroma blocks from 0x80, so it filters the inner edges; the RFC's reads no token.
probs = {(1, 0, c, 0): 255 for c in range(3)}
probs |= {(0, 1, c, 0): 255 for c in range(3)}
probs |= {(2, 0, 0, 0): 1, (2, 0, 1, 0): 255, (2, 0, 2, 0): 255}
probs |= {(2, b, c, 1): 255 for b in range(8) for c in range(3)}
t = Tokens(probs); t.mb(0, y2=COLS)
# The chunk of the control has an odd size (each `done` adds bytes), and libwebp counts the padding
# byte to the last partition: there it has two bytes, 00 00, and ends too early. In `-00` and `-ff`
# the size is even, and the last partition is the one byte.
p0 = header(40, 127, ['DC', 'V'], 1, probs)
first = t.e.done()
for name, parts in (('one-byte-partition', [first, b'\x80']), ('one-byte-partition-control', [t.e.done(), b'\0']),
                    ('one-byte-partition-00', [first, b'\0']), ('one-byte-partition-ff', [first, b'\xff'])):
    write(name, 16, 32, p0, parts)

# The first partition has one byte: 16 x 16. The RFC's decoder reads every header bit and mode as
# zero (quantizer 0, no filter, default probabilities, B_PRED with B_DC_PRED); libwebp reads the
# byte and then reports the end of the partition (or refuses 0xff at once).
t = Tokens(); t.mb(0, y={0: [100], 5: [-200, 90], 10: [300]}, u={1: [150]}, b_pred=True)
only = t.e.done()
for name, byte in (('one-byte-first', b'\x80'), ('one-byte-first-00', b'\0'), ('one-byte-first-ff', b'\xff')):
    write(name, 16, 16, byte, [only])
