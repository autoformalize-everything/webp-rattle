#!/usr/bin/env python3
"""Generates the lookup tables of the lossy (VP8) decoder crates from libwebp's C sources.

    python3 tools/gen_vp8_tables.py            # rewrites the three tables.rt files
    python3 tools/gen_vp8_tables.py --check    # exits 1 if a file on disk differs

Each table is read from its C initializer, so that no value is typed by hand:

    utils_vp8/src/tables.rt   kVP8Log2Range, kVP8NewRange            (utils/bit_reader_utils.c)
    dsp_dec/src/tables.rt     abs0, sclip1, sclip2, clip1            (dsp/dec_clip_tables.c)
    dec_vp8/src/tables.rt     kCat3..6, kZigzag                      (dec/vp8_dec.c)
                              kYModesIntra4, CoeffsProba0, kBModesProba,
                              CoeffsUpdateProba, kBands              (dec/tree_dec.c)
                              kDcTable, kAcTable                     (dec/quant_dec.c)
                              kScan, kFilterExtraRows                (dec/frame_dec.c)

The initializers hold numbers, the enum constants of dec/common_dec.h (B_DC_PRED and so on) and
BPS of dsp/dsp.h, combined with + - * and unary minus; `eval_item` computes those.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(os.path.dirname(ROOT), "libwebp", "src")

# Constants that initializers name. BPS is read from dsp/dsp.h and the prediction modes from
# dec/common_dec.h, below.
CONSTANTS = {}


def read(path):
    with open(os.path.join(SRC, path)) as f:
        return f.read()


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def load_constants():
    dsp = strip_comments(read("dsp/dsp.h"))
    m = re.search(r"#define\s+BPS\s+(\d+)", dsp)
    CONSTANTS["BPS"] = int(m.group(1))
    common = strip_comments(read("dec/common_dec.h"))
    # The two anonymous enums of common_dec.h: `NAME = expr,` or `NAME,` in order.
    for body in re.findall(r"enum\s*\{(.*?)\}", common, flags=re.S):
        value = -1
        for item in body.split(","):
            item = item.strip()
            if not item:
                continue
            if "=" in item:
                name, expr = [s.strip() for s in item.split("=", 1)]
                value = eval_item(expr)
            else:
                name = item
                value += 1
            CONSTANTS[name] = value


def eval_item(expr):
    """Evaluates one initializer item: integers, known constants, + - * and parentheses."""
    expr = expr.strip()
    tokens = re.findall(r"0[xX][0-9a-fA-F]+[uU]?|\d+[uU]?|[A-Za-z_]\w*|[-+*()]", expr)
    if "".join(tokens) != re.sub(r"\s+", "", expr):
        raise ValueError("cannot read initializer item %r" % expr)
    out = []
    for t in tokens:
        if re.match(r"0[xX]", t):
            out.append(str(int(t.rstrip("uU"), 16)))
        elif t[0].isdigit():
            out.append(str(int(t.rstrip("uU"), 10)))
        elif t[0].isalpha() or t[0] == "_":
            if t not in CONSTANTS:
                raise ValueError("unknown constant %s in %r" % (t, expr))
            out.append(str(CONSTANTS[t]))
        else:
            out.append(t)
    return int(eval(" ".join(out), {"__builtins__": {}}, {}))


def initializer(text, name):
    """The brace-balanced initializer of the array `name` in C source `text` (comments removed)."""
    m = re.search(r"\b%s\s*(\[[^\]=;]*\]\s*)+=\s*\{" % re.escape(name), text)
    if m is None:
        raise ValueError("array %s not found" % name)
    start = m.end() - 1
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    raise ValueError("unbalanced initializer of %s" % name)


def parse(init):
    """Turns a C initializer `{..}` into nested Python lists of ints."""
    pos = 0

    def node():
        nonlocal pos
        assert init[pos] == "{"
        pos += 1
        items = []
        current = ""
        while True:
            c = init[pos]
            if c == "{":
                items.append(node())
            elif c == "}":
                if current.strip():
                    items.append(eval_item(current))
                pos += 1
                return items
            elif c == ",":
                if current.strip():
                    items.append(eval_item(current))
                current = ""
                pos += 1
            else:
                current += c
                pos += 1

    return node()


def shape(value):
    dims = []
    while isinstance(value, list):
        dims.append(len(value))
        value = value[0]
    return dims


def check_rect(value, dims):
    if not dims:
        assert isinstance(value, int)
        return
    assert isinstance(value, list) and len(value) == dims[0], (len(value), dims)
    for v in value:
        check_rect(v, dims[1:])


def render(value, indent):
    pad = "    " * indent
    if isinstance(value[0], int):
        lines = []
        line = pad
        for v in value:
            s = "%d," % v
            if len(line) + len(s) + 1 > 100:
                lines.append(line.rstrip())
                line = pad
            line += s + " "
        lines.append(line.rstrip())
        return "\n".join(lines)
    return "\n".join("%s[\n%s\n%s]," % (pad, render(v, indent + 1), pad) for v in value)


def table(c_file, c_name, rt_name, elem, doc, expect_dims=None):
    text = strip_comments(read(c_file))
    value = parse(initializer(text, c_name))
    dims = shape(value)
    check_rect(value, dims)
    if expect_dims is not None and dims != expect_dims:
        raise ValueError("%s: dimensions %s, expected %s" % (c_name, dims, expect_dims))
    lo, hi = {
        "u8": (0, 255),
        "i8": (-128, 127),
        "u16": (0, 65535),
    }[elem]

    def flat(v):
        if isinstance(v, int):
            yield v
        else:
            for x in v:
                yield from flat(x)

    for v in flat(value):
        if not lo <= v <= hi:
            raise ValueError("%s: %d does not fit %s" % (c_name, v, elem))
    ty = elem
    for d in reversed(dims):
        ty = "[%s; %d]" % (ty, d)
    out = "/// `%s` of `src/%s`%s\n" % (c_name, c_file, (": " + doc) if doc else ".")
    out += "pub static %s: %s = [\n%s\n];\n" % (rt_name, ty, render(value, 1))
    return out


HEADER = """// GENERATED by tools/gen_vp8_tables.py from libwebp's C sources. Do not edit: change the
// script and run it again.

//! %s
"""


def utils_vp8():
    f = "utils/bit_reader_utils.c"
    parts = [
        HEADER % "The tables of the boolean decoder (`src/utils/bit_reader_utils.c`).",
        table(f, "kVP8Log2Range", "K_VP8_LOG2_RANGE", "u8", "", [128]),
        table(f, "kVP8NewRange", "K_VP8_NEW_RANGE", "u8",
              "`range = ((range + 1) << kVP8Log2Range[range]) - 1`.", [128]),
    ]
    return "\n".join(parts)


def dsp_dec():
    f = "dsp/dec_clip_tables.c"
    parts = [
        HEADER % ("The clipping tables for filtering (`src/dsp/dec_clip_tables.c`, with\n"
                  "//! `USE_STATIC_TABLES == 1`). The C reaches each through a pointer to its middle\n"
                  "//! (`VP8kabs0 = &abs0[255]` and so on); the accessors in `dec_clip_tables.rt` add that offset."),
        table(f, "abs0", "ABS0", "u8", "`abs(x)` for `x` in [-255, 255].", [255 + 255 + 1]),
        table(f, "sclip1", "SCLIP1", "u8", "clips [-893, 892] to [-128, 127]. The C stores the "
              "bytes as `uint8_t` and reads them as `int8_t` (`VP8ksclip1`).", [893 + 892 + 1]),
        table(f, "sclip2", "SCLIP2", "u8", "clips [-112, 112] to [-16, 15]. Stored as `uint8_t` "
              "and read as `int8_t` (`VP8ksclip2`).", [112 + 112 + 1]),
        table(f, "clip1", "CLIP1", "u8", "clips [-255, 511] to [0, 255].", [255 + 511 + 1]),
    ]
    return "\n".join(parts)


def dec_vp8():
    v, t, q, fr = "dec/vp8_dec.c", "dec/tree_dec.c", "dec/quant_dec.c", "dec/frame_dec.c"
    nb = CONSTANTS["NUM_BMODES"]
    types, bands, ctx, probas = (CONSTANTS[k] for k in ("NUM_TYPES", "NUM_BANDS", "NUM_CTX", "NUM_PROBAS"))
    parts = [
        HEADER % "The tables of `src/dec/vp8_dec.c`, `tree_dec.c`, `quant_dec.c` and `frame_dec.c`.",
        "// ---- src/dec/vp8_dec.c: residual decoding (Paragraph 13.2 / 13.3)\n",
        table(v, "kCat3", "K_CAT3", "u8", "ends with the C's 0 sentinel."),
        table(v, "kCat4", "K_CAT4", "u8", "ends with the C's 0 sentinel."),
        table(v, "kCat5", "K_CAT5", "u8", "ends with the C's 0 sentinel."),
        table(v, "kCat6", "K_CAT6", "u8", "ends with the C's 0 sentinel."),
        table(v, "kZigzag", "K_ZIGZAG", "u8", "", [16]),
        "// ---- src/dec/tree_dec.c\n",
        table(t, "kYModesIntra4", "K_Y_MODES_INTRA4", "i8",
              "the tree of the 4x4 modes (`USE_GENERIC_TREE == 1`, as on x86-64).", [18]),
        table(t, "CoeffsProba0", "COEFFS_PROBA0", "u8", "default probabilities, Paragraph 13.5.",
              [types, bands, ctx, probas]),
        table(t, "kBModesProba", "K_B_MODES_PROBA", "u8", "Paragraph 11.5.", [nb, nb, nb - 1]),
        table(t, "CoeffsUpdateProba", "COEFFS_UPDATE_PROBA", "u8", "Paragraph 13.",
              [types, bands, ctx, probas]),
        table(t, "kBands", "K_BANDS", "u8", "Paragraph 9.9, with an extra entry as sentinel.", [16 + 1]),
        "// ---- src/dec/quant_dec.c: Paragraph 14.1\n",
        table(q, "kDcTable", "K_DC_TABLE", "u8", "", [128]),
        table(q, "kAcTable", "K_AC_TABLE", "u16", "", [128]),
        "// ---- src/dec/frame_dec.c\n",
        table(fr, "kScan", "K_SCAN", "u16", "the offset in `yuv_b` of each 4x4 luma block, with "
              "`BPS` = %d." % CONSTANTS["BPS"], [16]),
        table(fr, "kFilterExtraRows", "K_FILTER_EXTRA_ROWS", "u8",
              "how many extra lines are needed on the MB boundary for caching, given a filtering "
              "level.", [3]),
    ]
    return "\n".join(parts)


def main():
    check = "--check" in sys.argv[1:]
    load_constants()
    outputs = {
        "utils_vp8/src/tables.rt": utils_vp8(),
        "dsp_dec/src/tables.rt": dsp_dec(),
        "dec_vp8/src/tables.rt": dec_vp8(),
    }
    bad = 0
    for rel, text in outputs.items():
        path = os.path.join(ROOT, rel)
        if check:
            old = open(path).read() if os.path.exists(path) else None
            if old != text:
                print("differs: " + rel)
                bad = 1
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as f:
                f.write(text)
            print("wrote " + rel)
    sys.exit(bad)


if __name__ == "__main__":
    main()
