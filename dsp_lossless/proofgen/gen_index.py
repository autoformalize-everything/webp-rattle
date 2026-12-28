#!/usr/bin/env python3
"""Writes the goal answers of the two unpacking functions (proofs/Indexing.antt, lower part)
from the fact names in their .dev listings (runs_tmp/P5/argb.lst, alpha.lst)."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + '/'

def branches(path):
    lines = open(ROOT + path).read().split('\n')
    start = next(i for i, l in enumerate(lines) if re.match(r'      if-bits_per_pixel-eq1 : \{ ', l))
    i = start + 1
    assert lines[i] == '      | inl way', lines[i]
    out = [[], [], []]
    cur = 0
    i += 1
    while True:
        l = lines[i]
        if l == '      | inr way':
            cur = None
        elif l == '        | inl way':
            cur = 1
        elif l == '        | inr way':
            cur = 2
        elif l == '        }':
            break
        elif cur is not None:
            out[cur].append(l)
        i += 1
    res = []
    for ls in out:
        b = dict(cm=[], val=[], inside=[], dst=[], packed=[])
        for l in ls:
            m = re.match(r'\s+(element-color_map(?:-\d+)?) : ', l)
            if m: b['cm'].append(m.group(1))
            m = re.match(r'\s+(vp8_get_(?:argb_value-data|alpha_value-dst)[\w-]*) : ', l)
            if m: b['val'].append(m.group(1))
            m = re.match(r'\s+(check_bound-[\w-]+) : .*len = length (?!deref)', l)
            if m: b['inside'].append(m.group(1))
            m = re.match(r'\s+((?:dst|dst_pos)(?:-\d+)?) : \{ result', l)
            if m: b['dst'].append(m.group(1))
            m = re.match(r'\s+(packed(?:-\d+)?) : \{ result', l)
            if m: b['packed'].append(m.group(1))
        n = len(b['cm'])
        assert len(b['val']) == n and len(b['inside']) == n and len(b['dst']) == n and len(b['packed']) == n - 1, b
        res.append(b)
    assert [len(b['cm']) for b in res] == [8, 4, 2]
    return res

def gen(kind):
    A = kind == 'argb'
    name = 'lossless-color_index_inverse_transform_c' if A else 'lossless-vp8l_color_index_inverse_transform_alpha'
    SRC = 'src' if A else 'src_pos'
    DST = 'dst' if A else 'dst_pos'
    BUF = 'data' if A else 'dst'
    F = '(λ p. p)' if A else 'ch_g'
    EQ1 = 'known.if-bits_per_pixel-eq1'
    IFX = 'known.if-x-width'
    done = (lambda d, cur: f'IndexDone pal bits w y0 y1 src0 dst0 old ({d}) {cur}') if A else \
           (lambda d, cur: f'AlphaDone pal bits w y0 y1 src src0 dst0 old ({d}) {cur}')
    band = (lambda b, new: f'IndexBand pal {b} w y0 y1 src0 dst0 old {new}') if A else \
           (lambda b, new: f'AlphaBand pal {b} w y0 y1 src src0 dst0 old {new}')
    held = lambda d, cur: f'OutHeld {F} w h bits pal img y0 dst0 old ({d}) {cur}'
    ha = f'held_as {F} w h bits pal img y0 dst0 old'
    bp = f'byte_put {F} w h bits pal img y0 dst0 old'
    prelude = f'''    let w = known.args.transform.now.xsize in
    let bits = known.args.transform.now.bits in
    let pal = known.args.transform.now.data in
    let y0 = known.args.y_start in
    let y1 = known.args.y_end in
    let src0 = known.args.{SRC} in
    let dst0 = known.args.{DST} in
    let old = known.args.{BUF}.old in
    let bw = sub_sample_size w bits in
    let bpp = known.bits_per_pixel.result in
''' + ('' if A else '    let src = known.args.src.now in\n')
    loop = f'''    let ppb = known.pixels_per_byte.result in
    let y = known.rows._y in
    let cases =
        bundles bits ppb bpp le
          (subst (λ t. ppb ≡ (1 * 2 ^ bits) % t) known.wide_words.address_space known.pixels_per_byte.is)
          known.bits_per_pixel.is in
    let rows = known.rows.invariant le in
    let xb = known.bytes.{SRC} - known.rows.{SRC} in
    let ge : y0 ≤ y = known.rows.is-between.0 in
    let lt : y < y1 = known.rows-test.is in
'''
    def read(blk, eb, inrow, room_, heldv, dv, curv, i):
        """the byte read at bytes.SRC is the image's; binds v_is"""
        if A:
            return (f'{i}let v_is : known.element-data.value ≡ get_or img (y * bw + xb) 0 =\n'
                    f'{i}    index_read {F} w h bits pal img y0 y1 src0 dst0 old ({dv}) {curv} {blk} y xb known.bytes.src\n'
                    f'{i}      known.element-data.value given {heldv} {eb} ge lt {inrow}\n'
                    f'{i}      {room_} at_src known.element-data.is in\n')
        return (f'{i}let v_is : known.element-src.value ≡ ch_g (get_or img (y * bw + xb) 0) =\n'
                f'{i}    alpha_read w h bits img y0 y1 src src0 {blk} y xb known.bytes.src_pos known.element-src.value given\n'
                f'{i}      {eb} ge lt {inrow} at_src known.element-src.is in\n')
    o = []
    # ---------------- bytes-preserved
    br = branches('runs_tmp/P5/' + ('argb.lst' if A else 'alpha.lst'))
    def branch(b, W, blk, bppv, bitsv, bexpr, datais, dstis, i):
        n = blk
        mask = 2 ** bppv - 1
        if A:
            g = 'known.vp8_get_argb_index-packed.result'
            g_is = 'known.vp8_get_argb_index-packed.ensures.value ∙ ap ch_g v_is'
        else:
            g = 'known.packed.result'
            g_is = 'known.packed.is ∙ known.vp8_get_alpha_index.ensures.value ∙ v_is'
        at = [f'known.bytes.{DST}'] + [f'{W}.{d}.result' for d in b['dst']]
        P = [g] + [f'{W}.{p}.result' for p in b['packed']]
        dfacts = ', '.join(f'{W}.{d}.is' for d in b['dst'])
        s = f'{i}let b = {bexpr} in\n'
        s += f'{i}let x_is : known.bytes.x ≡ xb * {blk} = inv.0 ∙ ap (λ t. xb * t) b.1 in\n'
        s += f'{i}let two_pow : {blk} ≡ 2 ^ bits = ap (λ t. 2 ^ t) (sym b.0) in\n'
        s += f'{i}( omega ({dstis}, {dfacts}, b.1)\n'
        s += f'{i}, (λ h img given.\n'
        j = i + '    '
        s += f'{j}let held = inv.4 h img given in\n'
        s += read(blk, 'two_pow', '(omega (x_is, known.bytes-test.is, b.1))', '(omega (rows.0, inv.3, x_is))', 'held', 'd', 'cur', j)
        s += f'{j}let g = {g} in\n'
        s += f'{j}let shape : InByte w h bits img y0 {blk} {bppv} y xb g =\n'
        s += f'{j}    (two_pow, ap (λ t. 8 / 2 ^ t) (sym b.0), ge, omega (lt, given.0), {g_is}) in\n'
        s += f'{j}let cur0 = cur in\n'
        s += f'{j}let h0 : {held(f"(y - y0) * w + xb * {blk} + 0", "cur0")} =\n'
        s += f'{j}    {ha} d ((y - y0) * w + xb * {blk} + 0) cur cur0 (omega (rows.0, inv.3, x_is)) refl held in\n'
        for k in range(n):
            pf = ', '.join(f'{W}.{p}.is' for p in b['packed'][:k])
            s += f'{j}let p{k} : {P[k]} ≡ g / {2 ** (k * bppv)} = omega{" (" + pf + ")" if pf else ""} in\n'
            s += f'{j}let cur{k+1} = set cur{k} {at[k]} {W}.{b["val"][k]}.result in\n'
            s += f'{j}let h{k+1} : {held(f"(y - y0) * w + xb * {blk} + {k+1}", f"cur{k+1}")} =\n'
            s += f'{j}    {bp} cur{k} {blk} {bppv} y xb g {k} {P[k]} (bit_and {P[k]} {mask})\n'
            s += f'{j}      {W}.{b["cm"][k]}.value {W}.{b["val"][k]}.result {at[k]} shape h{k} omega\n'
            s += f'{j}      (omega (x_is, known.bytes-test.is, b.1)) p{k} refl\n'
            s += f'{j}      (subst (λ l. get_elem? l (bit_and {P[k]} {mask}) ≡ Some {W}.{b["cm"][k]}.value)\n'
            s += f'{j}         known.deref-color_map.ensures.value {W}.{b["cm"][k]}.is)\n'
            s += f'{j}      {W}.{b["val"][k]}.ensures.value (omega (rows.0, inv.3, x_is, {dfacts}))\n'
            s += f'{j}      {W}.{b["inside"][k]}.ensures.value in\n'
        s += f'{j}{ha} ((y - y0) * w + xb * {blk} + {n}) ({EQ1}.{DST} - dst0) cur{n} {EQ1}.{BUF}\n'
        s += f'{j}  (omega (rows.0, inv.3, x_is, {dstis}, {dfacts})) ({datais}) h{n})\n'
        s += f'{i})\n'
        return s
    o.append(f'''pub {name}-bytes-preserved {{𝓁}} : {name}-bytes-preserved-goal {{𝓁}}
{name}-bytes-preserved known le =
{prelude}{loop}    let inv = known.bytes.invariant le in
    let cur = known.bytes.{BUF} in
    let d = known.bytes.{DST} - dst0 in
    let at_src : known.bytes.{SRC} ≡ src0 + (y - y0) * bw + xb = omega (rows.1, inv.1) in
    let step : ({EQ1}.{DST} ≡ known.bytes.{DST} + ppb) × {done(f"{EQ1}.{DST} - dst0", f"{EQ1}.{BUF}")} =
        elim {EQ1}.branch [
          inl one ↦
{branch(br[0], 'one', 8, 1, 3, 'cases.0 one.if-bits_per_pixel-eq1.is', 'one.' + BUF + '-is', 'one.' + DST + '-is', ' ' * 12)}        | inr one ↦
            elim one.if-bits_per_pixel-eq2.branch [
              inl two ↦
{branch(br[1], 'two', 4, 2, 2, 'cases.1 two.if-bits_per_pixel-eq2.is', 'one.' + BUF + '-is ∙ two.' + BUF + '-is', 'one.' + DST + '-is, two.' + DST + '-is', ' ' * 16)}            | inr two ↦
{branch(br[2], 'two', 2, 4, 1, 'cases.2 one.if-bits_per_pixel-eq1.is two.if-bits_per_pixel-eq2.is known.if-bits_per_pixel-lt8.is', 'one.' + BUF + '-is ∙ two.' + BUF + '-is', 'one.' + DST + '-is, two.' + DST + '-is', ' ' * 16)}            ]
        ] in
    let turn : known.{SRC}.result - known.rows.{SRC} ≡ xb + 1 = omega (known.{SRC}.is, inv.1) in
    ( omega (known.x.is, inv.0, ap (λ t. t * ppb) turn, add-mul xb 1 ppb)
    , omega (known.{SRC}.is, inv.1)
    , omega (known.x.is, known.bytes-test.is)
    , omega (step.0, inv.3, known.x.is)
    , step.1
    )
''')
    # ---------------- tail-preserved
    if A:
        g = 'known.vp8_get_argb_index-packed-then-x-width.result'
        g_is = 'known.vp8_get_argb_index-packed-then-x-width.ensures.value ∙ ap ch_g v_is'
        val = 'known.vp8_get_argb_value-data-then-x-width'
    else:
        g = 'known.packed.result'
        g_is = 'known.packed.is ∙ known.vp8_get_alpha_index-then-x-width.ensures.value ∙ v_is'
        val = 'known.vp8_get_alpha_value-dst-then-x-width'
    SH = 'known.packed' if A else 'known.packed-2'
    o.append(f'''pub {name}-tail-preserved {{𝓁}} : {name}-tail-preserved-goal {{𝓁}}
{name}-tail-preserved known le =
{prelude}{loop}    let inv_b = known.bytes.invariant le in
    let inv = known.tail.invariant le in
    let t = known.tail.x - known.bytes.x in
    let cur = known.tail.{BUF} in
    let d = known.tail.{DST} - dst0 in
    let at_src : known.bytes.{SRC} ≡ src0 + (y - y0) * bw + xb = omega (rows.1, inv_b.1) in
    let x_is : known.bytes.x ≡ xb * ppb = inv_b.0 in
    let g = {g} in
    let c = {val}.result in
    let mask : known.bit_mask.result ≡ 2 ^ bpp - 1 =
        mask_is bpp known.bit_mask.result known.if-bits_per_pixel-lt8.is known.bit_mask.is in
    ( omega (known.x.is, inv.0)
    , omega (known.x.is, known.tail-test.is)
    , omega (known.{DST}.is, inv.2, known.x.is, inv.0)
    , shift_more g known.tail.packed {SH}.result t (known.x.result - known.bytes.x) bpp inv.3 {SH}.is
        (omega (known.x.is, inv.0))
    , (λ h img given.
{read('ppb', 'cases.4', '(omega (x_is, known.if-x-width.is))', '(omega (rows.0, inv_b.3, x_is))', '(inv_b.4 h img given)', f'known.bytes.{DST} - dst0', f'known.bytes.{BUF}', ' ' * 8)}        let shape : InByte w h bits img y0 ppb bpp y xb g =
            (cases.4, known.bits_per_pixel.is, ge, omega (lt, given.0), {g_is}) in
        let h0 : {held("(y - y0) * w + xb * ppb + t", "cur")} =
            {ha} d ((y - y0) * w + xb * ppb + t) cur cur (omega (rows.0, inv_b.3, x_is, inv.2, inv.0)) refl
              (inv.4 h img given) in
        let h1 : {held("(y - y0) * w + xb * ppb + (t + 1)", f"(set cur known.tail.{DST} c)")} =
            {bp} cur ppb bpp y xb g t known.tail.packed
              (bit_and known.tail.packed known.bit_mask.result) known.element-color_map.value c known.tail.{DST} shape h0
              (omega (known.tail-test.is, known.bytes-test.is, inv.0))
              (omega (x_is, inv.0, known.tail-test.is)) inv.3 (ap (λ m. bit_and known.tail.packed m) mask)
              (subst (λ l. get_elem? l (bit_and known.tail.packed known.bit_mask.result) ≡ Some known.element-color_map.value)
                 known.deref-color_map.ensures.value known.element-color_map.is)
              {val}.ensures.value (omega (rows.0, inv_b.3, x_is, inv.2, inv.0))
              known.check_bound-then-x-width-3.ensures.value in
        {ha} ((y - y0) * w + xb * ppb + (t + 1)) (known.{DST}.result - dst0)
          (set cur known.tail.{DST} c) (set cur known.tail.{DST} c)
          (omega (rows.0, inv_b.3, x_is, inv.2, inv.0, known.{DST}.is)) refl h1)
    )
''')
    # ---------------- rows-preserved
    o.append(f'''pub {name}-rows-preserved {{𝓁}} : {name}-rows-preserved-goal {{𝓁}}
{name}-rows-preserved known le =
{prelude}{loop}    let inv_b = known.bytes.invariant le in
    let next : y + 1 ≡ (y + 1) % address_space known.target =
        next_index y y1 (address_space known.target) lt known.ranges.y_end known.wide_words.address_space in
    let ends = row_end w bits ppb xb known.bytes.x cases.4 cases.5 inv_b.0 inv_b.2 known.bytes-test.is in
    let rows_w : (y + 1 - y0) * w ≡ (y - y0) * w + w = row_next w y0 y (y + 1) ge refl in
    let rows_b : (y + 1 - y0) * bw ≡ (y - y0) * bw + bw = row_next bw y0 y (y + 1) ge refl in
    let step : ({IFX}.{DST} ≡ known.rows.{DST} + w) × ({IFX}.{SRC} ≡ known.rows.{SRC} + bw)
               × {done(f"{IFX}.{DST} - dst0", f"{IFX}.{BUF}")} =
        elim {IFX}.branch [
          inl way ↦
            let inv = way.tail.invariant le in
            let full : way.tail.x ≡ w = omega (way.tail-test.is, inv.1) in
            ( omega (way.{DST}-is, inv.2, inv_b.3, full, inv.0)
            , omega (way.{SRC}-is, way.{SRC}.is, inv_b.1, ends.1 way.if-x-width.is)
            , (λ h img given.
                {ha} (way.tail.{DST} - dst0) ({IFX}.{DST} - dst0) way.tail.{BUF} {IFX}.{BUF}
                  (omega (way.{DST}-is)) way.{BUF}-is (inv.4 h img given))
            )
        | inr way ↦
            let full : known.bytes.x ≡ w = omega (way.if-x-width.is, inv_b.2) in
            ( omega (way.{DST}-is, inv_b.3, full)
            , omega (way.{SRC}-is, inv_b.1, ends.0 full)
            , (λ h img given.
                {ha} (known.bytes.{DST} - dst0) ({IFX}.{DST} - dst0) known.bytes.{BUF} {IFX}.{BUF}
                  (omega (way.{DST}-is)) way.{BUF}-is (inv_b.4 h img given))
            )
        ] in
    let dst_next : {IFX}.{DST} ≡ dst0 + (y + 1 - y0) * w = omega (step.0, rows.0, rows_w) in
    let src_next : {IFX}.{SRC} ≡ src0 + (y + 1 - y0) * bw = omega (step.1, rows.1, rows_b) in
    ( dst_next ∙ ap (λ t. dst0 + (t - y0) * w) next
    , src_next ∙ ap (λ t. src0 + (t - y0) * bw) next
    , step.2
    )
''')
    # ---------------- returns
    LT8 = 'known.if-bits_per_pixel-lt8'
    if A:
        other = (f'map_band pal bits w y0 y1 src0 dst0 old way.borrow-map_argb_c.new\n'
                 f'               (λ le. (bits_cases bits le).4 (subst (λ t. 8 ≤ t) known.bits_per_pixel.is way.if-bits_per_pixel-lt8.is))\n'
                 f'               (subst (λ l. RowMapped (palette_pixel l) old src0 ((y1 - y0) * w) dst0 way.borrow-map_argb_c.new)\n'
                 f'                  known.deref-color_map.ensures.value way.map_argb_c.ensures.value)')
    else:
        other = (f'map_alpha_band pal bits w y0 y1 src src0 dst0 old way.borrow-map_alpha_c.new\n'
                 f'               (λ le. (bits_cases bits le).4 (subst (λ t. 8 ≤ t) known.bits_per_pixel.is way.if-bits_per_pixel-lt8.is))\n'
                 f'               (subst (λ l. MapPart (palette_alpha l) src src0 old dst0 ((y1 - y0) * w) way.borrow-map_alpha_c.new)\n'
                 f'                  known.deref-color_map.ensures.value way.map_alpha_c.ensures.value)')
    o.append(f'''pub {name}-returns {{𝓁}} : {name}-returns-goal {{𝓁}}
{name}-returns known =
{prelude}    let whole : {band('bits', LT8 + '.' + BUF)} =
        elim {LT8}.branch [
          inl way ↦
            (λ h img given.
              let inv = way.rows.invariant given.1 in
              let y = way.rows._y in
              let cases : (y0 < y) ⊎ (y ≡ y0) = omega (way.rows.is-between.0) in
              let same : y - y0 ≡ y1 - y0 =
                  elim cases [
                    inl later ↦ omega (way.rows.is-between.1 later, way.rows-test.is)
                  | inr first ↦ omega (first, way.rows-test.is)
                  ] in
              let d_is : way.rows.{DST} - dst0 ≡ (y - y0) * w = omega (inv.0) in
              {ha} (way.rows.{DST} - dst0) ((y1 - y0) * w) way.rows.{BUF} {LT8}.{BUF}
                (sym (d_is ∙ ap (λ t. t * w) same)) way.{BUF}-is (inv.2 h img given))
        | inr way ↦
            subst (λ l. {band('bits', 'l')}) (sym way.{BUF}-is)
              ({other})
        ] in
    subst (λ l. {band('bits', 'l')}) (sym known.end-{BUF}) whole
''')
    return '\n'.join(o)

if __name__ == '__main__':
    p = ROOT + 'wip/dsp_lossless/proofs/Indexing.antt'
    s = open(p).read()
    mark = '-- ---- `ColorIndexInverseTransform_C` (generated by runs_tmp/P5/gen_index.py from the fact names)\n'
    if mark in s:
        s = s[:s.index(mark)]
    s = s.rstrip('\n') + '\n\n' + mark + '\n' + gen('argb')
    if len(sys.argv) > 1 and sys.argv[1] == 'both':
        s += '\n-- ---- `VP8LColorIndexInverseTransformAlpha`\n\n' + gen('alpha')
    open(p, 'w').write(s)
