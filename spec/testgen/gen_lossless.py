#!/usr/bin/env python3
"""Writes spec/proofs/LosslessTests.antt: values of the Lean `WebP.Spec.VP8L` definitions, as `refl`
tests of specs/Lossless.antt. Run: python3 gen_lossless.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testgen import *
from vp8l_enc import *

T = []          # (name, antt, lean)
C = {}          # comments
data = {}       # name -> bytes
def t(name, antt, lean, comment=None):
    T.append((name, antt, lean))
    if comment:
        C[name] = comment

PX8 = [0x80ff7f01, 0x12fe80ff, 0xff0a14c8, 0x00000000, 0xffffffff, 0x7f808182, 0x01020304, 0xc8641e0a]
PX16 = [(0x9e3779b1 * (i + 1) * (i + 7)) & 0xffffffff for i in range(16)]
PX12 = PX16[:12]
A_, B_, C_ = '0x80ff7f01', '0x12fe80ff', '0xff0a14c8'

lean_defs = r'''
def px8 : Array UInt32 := #[%s]
def px16 : Array UInt32 := #[%s]
def px12 : Array UInt32 := #[%s]
def channels (p : UInt32) : List UInt32 := [chA p, chR p, chG p, chB p]
def codeOrFail (r : Except String Code) : Code := match r with
  | .ok c => c | .error _ => ⟨fun _ => .error ""⟩
def codeProbe (r : Except String (Code × Nat)) (ps : List Nat) :
    Except String (List (Except String (Nat × Nat)) × Nat) :=
  r.map fun (c, p) => (ps.map c.decode, p)
def groupProbe (g : Group) (p : Nat) : List (Except String (Nat × Nat)) :=
  [g.green.decode p, g.red.decode p, g.blue.decode p, g.alpha.decode p, g.dist.decode p]
def groupsProbe (r : Except String (Array Group × Nat)) (p : Nat) :
    Except String (List (List (Except String (Nat × Nat))) × Nat) :=
  r.map fun (gs, q) => (gs.toList.map (groupProbe · p), q)
def imageFields (r : Except String Image) : Except String (Nat × Nat × Bool × Array UInt32) :=
  r.map fun i => (i.width, i.height, i.alphaHint, i.pixels)
def fTransform (t : Transform) : String := match t with
  | .predictor w bits sub => s!"predictor {w} {bits} {A.f sub}"
  | .color w bits sub => s!"color {w} {bits} {A.f sub}"
  | .subtractGreen => "subtract_green"
  | .colorIndexing w bits pal => s!"color_indexing {w} {bits} {A.f pal}"
instance : A Transform := ⟨fTransform, fTransform⟩
def sub16 : Array UInt32 := Array.ofFn (n := 16) fun i => (i.val.toUInt32 <<< 8) ||| 0xab0000cd
def sub4 : Array UInt32 := #[0xff000b00, 0x00000c11, 0x12340d56, 0xffff05ff]
def cte4 : Array UInt32 := #[0xff20f00d, 0x007f8081, 0x12ff01fe, 0x00000000]
def pal3 : Array UInt32 := #[0xff102030, 0x00f0e0d0, 0x80808080]
''' % (', '.join(map(str, PX8)), ', '.join(map(str, PX16)), ', '.join(map(str, PX12)))

antt_defs = (antt_bytes('px8', PX8) + antt_bytes('px16', PX16) + antt_bytes('px12', PX12) + r'''abbrev channels : ℕ → List ℕ
channels p = [ ch_a p, ch_r p, ch_g p, ch_b p ]

-- a code that fails everywhere, where none was built
abbrev code_or_fail : Option Code → Code
code_or_fail None = record { decode = λ at. None }
code_or_fail (Some c) = c

-- what the code that was read decodes at the positions `ps`, and where its reading ended
abbrev code_probe : Option (Code × ℕ) → List ℕ → Option (List (Option (ℕ × ℕ)) × ℕ)
code_probe None ps = None
code_probe (Some r) ps = Some (map r.0.decode ps, r.1)

abbrev group_probe : ℕ → Group → List (Option (ℕ × ℕ))
group_probe p g = [ g.green.decode p, g.red.decode p, g.blue.decode p, g.alpha.decode p, g.dist.decode p ]

abbrev groups_probe : Option (List Group × ℕ) → ℕ → Option (List (List (Option (ℕ × ℕ))) × ℕ)
groups_probe None p = None
groups_probe (Some r) p = Some (map (group_probe p) r.0, r.1)

abbrev image_fields : Option Image → Option (ℕ × ℕ × Bool × List ℕ)
image_fields None = None
image_fields (Some i) = Some (i.width, i.height, i.alpha_hint, i.pixels)

abbrev predict_at : ℕ → ℕ → ℕ → ℕ → ℕ → ℕ
predict_at l t tr tl mode = predict mode l t tr tl

abbrev ctd : ℕ × ℕ → ℤ
ctd tc = color_transform_delta tc.0 tc.1

''' + antt_bytes('sub16', [(i << 8) | 0xab0000cd for i in range(16)])
    + antt_bytes('sub4', [0xff000b00, 0x00000c11, 0x12340d56, 0xffff05ff])
    + antt_bytes('cte4', [0xff20f00d, 0x007f8081, 0x12ff01fe, 0x00000000])
    + antt_bytes('pal3', [0xff102030, 0x00f0e0d0, 0x80808080]))

def D(name, bs):
    global lean_defs, antt_defs
    data[name] = bs
    lean_defs += lean_bytes(name, bs)
    antt_defs += antt_bytes(name, bs)

# ---- pixels and transforms
t('channels_px8', 'map channels px8', 'px8.toList.map channels')
t('argb_values', '[ argb 0x12 0x34 0x56 0x78, argb 0x180 0x1ff 0x100 0x7f, argb 0 0 0 0, argb 255 255 255 255 ]',
  '[argb 0x12 0x34 0x56 0x78, argb 0x180 0x1ff 0x100 0x7f, argb 0 0 0 0, argb 255 255 255 255]',
  'only the low 8 bits of each argument count')
t('add_pixels_px8', f'map (add_pixels {A_}) px8', f'px8.map (addPixels {A_})')
t('sub_sample_size_values',
  '[ sub_sample_size 1 0, sub_sample_size 5 2, sub_sample_size 4 2, sub_sample_size 17 3, sub_sample_size 16384 9, sub_sample_size 1 9 ]',
  '[subSampleSize 1 0, subSampleSize 5 2, subSampleSize 4 2, subSampleSize 17 3, subSampleSize 16384 9, subSampleSize 1 9]')
t('average2_px8', f'map (average2 {A_}) px8', f'px8.map (average2 {A_})')
t('select_tl', f'map (select {A_} {B_}) px8', f'px8.map (select {A_} {B_})')
t('select_t', f'map (λ t. select {C_} t {B_}) px8', f'px8.map (fun t => select {C_} t {B_})')
t('clamp_values', 'map clamp [ pos 0, pos 255, pos 256, pos 1000, negsuc 0, negsuc 300, pos 17 ]',
  '([0, 255, 256, 1000, -1, -301, 17] : List Int).map clamp')
t('clamp_add_subtract_full_c', f'map (clamp_add_subtract_full {A_} {B_}) px8', f'px8.map (clampAddSubtractFull {A_} {B_})')
t('clamp_add_subtract_full_b', f'map (λ b. clamp_add_subtract_full {C_} b {A_}) px8', f'px8.map (fun b => clampAddSubtractFull {C_} b {A_})')
t('clamp_add_subtract_half_b', f'map (clamp_add_subtract_half {A_}) px8', f'px8.map (clampAddSubtractHalf {A_})')
t('clamp_add_subtract_half_a', f'map (λ a. clamp_add_subtract_half a {B_}) px8', f'px8.map (fun a => clampAddSubtractHalf a {B_})')
t('predict_modes_1', f'map (predict_at {A_} {B_} {C_} 0x7f808182) (range 17)',
  f'(List.range 17).map fun m => predict m {A_} {B_} {C_} 0x7f808182', 'modes 0 to 16: 0, 14, 15 and 16 give 0xff000000')
t('predict_modes_2', f'map (predict_at 0x01020304 0xc8641e0a 0xffffffff {B_}) (range 17)',
  f'(List.range 17).map fun m => predict m 0x01020304 0xc8641e0a 0xffffffff {B_}')
t('inverse_predictor_all_modes', 'inverse_predictor 4 4 0 sub16 px16', 'inversePredictor 4 4 0 sub16 px16',
  'with 0 bits each pixel has its own mode: pixel i has mode i')
t('inverse_predictor_blocks', 'inverse_predictor 4 3 1 sub4 px12', 'inversePredictor 4 3 1 sub4 px12',
  'blocks of 2 x 2, with modes 11, 12, 13, 5')
t('to_int8_values', 'map to_int8 [ 0, 1, 127, 128, 255, 200 ]', '([0, 1, 127, 128, 255, 200] : List UInt32).map toInt8')
t('color_transform_delta_values',
  'map ctd [ (0, 0), (255, 255), (128, 127), (127, 127), (128, 128), (3, 200), (200, 3), (31, 1), (1, 255), (32, 255) ]',
  '([(0, 0), (255, 255), (128, 127), (127, 127), (128, 128), (3, 200), (200, 3), (31, 1), (1, 255), (32, 255)] : List (UInt32 × UInt32)).map fun (a, b) => colorTransformDelta a b')
t('inverse_color_pixel_1', 'map (inverse_color_pixel 0xff20f00d) px8', 'px8.map (inverseColorPixel 0xff20f00d)')
t('inverse_color_pixel_2', 'map (inverse_color_pixel 0x007f8081) px8', 'px8.map (inverseColorPixel 0x007f8081)')
t('inverse_color_blocks', 'inverse_color 4 3 1 cte4 px12', 'inverseColor 4 3 1 cte4 px12')
t('add_green_pixel_px8', 'map add_green_pixel px8', 'px8.map addGreenPixel')
t('inverse_subtract_green_px8', 'inverse_subtract_green px8', 'inverseSubtractGreen px8')
t('width_bits_values', 'map width_bits [ 0, 1, 2, 3, 4, 5, 16, 17, 256 ]', '[0, 1, 2, 3, 4, 5, 16, 17, 256].map widthBits')
t('inverse_color_indexing_bits3', 'inverse_color_indexing 5 2 3 [ 0xff102030, 0x00f0e0d0 ] [ 0xff00b500, 0xff001a00 ]',
  'inverseColorIndexing 5 2 3 #[0xff102030, 0x00f0e0d0] #[0xff00b500, 0xff001a00]', '8 pixels in one, 1 bit each')
t('inverse_color_indexing_bits2', 'inverse_color_indexing 5 2 2 pal3 [ 0xff00e400, 0xff000200, 0xff001b00, 0xff000100 ]',
  'inverseColorIndexing 5 2 2 pal3 #[0xff00e400, 0xff000200, 0xff001b00, 0xff000100]', '4 pixels in one, 2 bits each; index 3 is past the 3 colors and gives 0')
t('inverse_color_indexing_bits1', 'inverse_color_indexing 3 2 1 pal3 [ 0xff002100, 0xff000200, 0xff00f000, 0xff000100 ]',
  'inverseColorIndexing 3 2 1 pal3 #[0xff002100, 0xff000200, 0xff00f000, 0xff000100]')
t('inverse_color_indexing_bits0', 'inverse_color_indexing 2 2 0 pal3 [ 0xff000200, 0x00000100, 0x12340056, 0xff000300 ]',
  'inverseColorIndexing 2 2 0 pal3 #[0xff000200, 0x00000100, 0x12340056, 0xff000300]')
t('delta_decode_palette_values', '[ delta_decode_palette px8, delta_decode_palette [ 7 ], delta_decode_palette [] ]',
  '[deltaDecodePalette px8, deltaDecodePalette #[7], deltaDecodePalette #[]]')
t('inverse_each', '[ Transform-inverse 3 (predictor 4 1 sub4) px12, Transform-inverse 3 (color 4 1 cte4) px12, Transform-inverse 3 subtract_green px12, Transform-inverse 2 (color_indexing 5 2 pal3) [ 0xff00e400, 0xff000200, 0xff001b00, 0xff000100 ] ]',
  '[Transform.inverse 3 (.predictor 4 1 sub4) px12, Transform.inverse 3 (.color 4 1 cte4) px12, Transform.inverse 3 .subtractGreen px12, Transform.inverse 2 (.colorIndexing 5 2 pal3) #[0xff00e400, 0xff000200, 0xff001b00, 0xff000100]]')
t('apply_inverse_transforms_order', 'apply_inverse_transforms 3 [ predictor 4 1 sub4, color 4 1 cte4, subtract_green ] px12',
  'applyInverseTransforms 3 [.predictor 4 1 sub4, .color 4 1 cte4, .subtractGreen] px12', 'the last transform read is undone first')
t('apply_inverse_transforms_none', 'apply_inverse_transforms 3 [] px12', 'applyInverseTransforms 3 [] px12')

# ---- LZ77 and color cache
t('distance_map_whole', 'distance_map', 'distanceMap', 'the whole of Figure 20')
t('distance_map_length', 'length distance_map', 'distanceMap.size')
for w in (1, 4, 100):
    t(f'plane_code_to_distance_w{w}', f'map (plane_code_to_distance {w}) (range 125)', f'(List.range 125).map (planeCodeToDistance {w})',
      'codes 0 to 124' if w == 1 else None)
t('cache_size_values', 'map cache_size [ 0, 1, 2, 11 ]', '[0, 1, 2, 11].map cacheSize')
for b in (0, 1, 4, 11, 40):
    t(f'cache_index_bits{b}', f'map (cache_index {b}) px8', f'px8.toList.map (cacheIndex {b})',
      {0: 'a shift by 32 is a shift by 0', 40: 'so is one by 32 - 40'}.get(b))
t('cache_insert_values', f'[ cache_insert 2 [ 1, 2, 3, 4 ] {A_}, cache_insert 2 (cache_insert 2 [ 1, 2, 3, 4 ] {A_}) {B_}, cache_insert 0 [] {A_}, cache_insert 0 [ 5 ] {A_} ]',
  f'[cacheInsert 2 #[1, 2, 3, 4] {A_}, cacheInsert 2 (cacheInsert 2 #[1, 2, 3, 4] {A_}) {B_}, cacheInsert 0 #[] {A_}, cacheInsert 0 #[5] {A_}]')

# ---- reading
D('bits4', [0xb5, 0x1c, 0x6e, 0xa7])
t('rb_values', '[ rb spec_prims bits4 3 5, rb spec_prims bits4 0 32, rb spec_prims bits4 14 9, rb spec_prims bits4 1 32, rb spec_prims bits4 32 0 ]',
  '[(rb specPrims bits4 3).run 5, (rb specPrims bits4 0).run 32, (rb specPrims bits4 14).run 9, (rb specPrims bits4 1).run 32, (rb specPrims bits4 32).run 0]')
t('read_sym_values', '[ read_sym (code_or_fail (Prefix.build bits4 [ 2, 1, 3, 3 ])) 4, read_sym (code_or_fail (Prefix.build bits4 [ 2, 1, 3, 3 ])) 31, read_sym (code_or_fail (Prefix.build bits4 [ 0, 3 ])) 99 ]',
  '[(readSym (codeOrFail (Prefix.build bits4 #[2, 1, 3, 3]))).run 4, (readSym (codeOrFail (Prefix.build bits4 #[2, 1, 3, 3]))).run 31, (readSym (codeOrFail (Prefix.build bits4 #[0, 3]))).run 99]')
t('build_code_values', '[ code_probe (build_code spec_prims bits4 [ 2, 1, 3, 3 ] 7) [ 0, 4 ], code_probe (build_code spec_prims bits4 [ 2, 1, 3 ] 7) [ 0, 4 ] ]',
  '[codeProbe ((buildCode specPrims bits4 #[2, 1, 3, 3]).run 7) [0, 4], codeProbe ((buildCode specPrims bits4 #[2, 1, 3]).run 7) [0, 4]]',
  'building reads no bit; an incomplete code is refused')
t('prefix_value_minus_one_codes', 'map (λ c. prefix_value_minus_one spec_prims bits4 c 3) (range 40)',
  '(List.range 40).map fun c => (prefixValueMinusOne specPrims bits4 c).run 3', 'prefix codes 0 to 39 at bit 3 of 32: the last ones need more bits than there are')
t('k_code_length_code_order_whole', 'k_code_length_code_order', 'kCodeLengthCodeOrder')

# readCodeLengths: a code-length code over 0, 3, 4, 16, 17, 18
CL = [0] * 19
for s, l in ((0, 2), (3, 2), (4, 3), (16, 3), (17, 3), (18, 3)):
    CL[s] = l
clc = Code(CL)
def cl_stream(toks):
    bw = BW()
    for s, ev, eb in toks:
        clc.put(bw, s); bw.put(ev, eb)
    return bw.bytes()
lean_defs += 'def clLens : Array Nat := #[%s]\n' % ', '.join(map(str, CL))
antt_defs += antt_bytes('cl_lens', CL)
D('rcl1', cl_stream([(3, 0, 0), (4, 0, 0), (16, 1, 2), (0, 0, 0), (17, 2, 3), (18, 1, 7), (3, 0, 0), (16, 3, 2)]))
D('rcl2', cl_stream([(16, 0, 2), (3, 0, 0), (16, 3, 2)]))
def rcl(d, n, m, prev='8', lens='[]', at=0):
    ll = lens.replace('[ ', '#[').replace(' ]', ']').replace('[]', '#[]')
    return (f'read_code_lengths spec_prims {d} (code_or_fail (Prefix.build {d} cl_lens)) {n} {m} {prev} {lens} {at}',
            f'(readCodeLengths specPrims {d} (codeOrFail (Prefix.build {d} clLens)) {n} {m} {prev} {ll}).run {at}')
t('read_code_lengths_all', *rcl('rcl1', 31, 31), 'literals, 16 (repeat the last nonzero length), 17 and 18 (zeros), up to 31 lengths')
t('read_code_lengths_max_sym', *rcl('rcl1', 30, 3), 'max_sym counts codes, not lengths: three codes give five lengths')
t('read_code_lengths_max_sym_0', *rcl('rcl1', 30, 0))
t('read_code_lengths_overflow', *rcl('rcl1', 20, 30), 'the run of 12 zeros would pass 20 symbols')
t('read_code_lengths_exact', *rcl('rcl1', 24, 30), 'the run of 12 zeros ends at 24 symbols exactly')
t('read_code_lengths_first_16', *rcl('rcl2', 10, 30), 'a first code 16 repeats the initial length 8')
t('read_code_lengths_prev', *rcl('rcl2', 12, 30, prev='5', lens='[ 1, 2 ]'), 'from two lengths that are there, with 5 as the length to repeat')
t('read_code_lengths_full', *rcl('rcl1', 2, 30, lens='[ 1, 2 ]'), 'nothing is read when the lengths are all there')
t('read_code_lengths_eof', *rcl('rcl2', 30, 30), 'the data ends')

# readPrefixCode
def pc_stream(f):
    bw = BW(); f(bw); n = bw.pos(); return bw.bytes(), n
def pc(name, f, alphabet, probes, comment=None, at=0):
    bs, n = pc_stream(f)
    D(name + '_d', bs)
    ps = antt_list(probes)
    t(name, f'code_probe (read_prefix_code spec_prims {name}_d {alphabet} {at}) {ps}',
      f'codeProbe ((readPrefixCode specPrims {name}_d {alphabet}).run {at}) {ps.replace("[ ", "[").replace(" ]", "]")}', comment)
pc('rpc_simple_1bit', lambda bw: (put_code(bw, [1], 256), bw.put(0x5a5, 12)), 256, [4, 9], 'simple, one symbol of 1 bit: no bit is read for it')
pc('rpc_simple_8bit', lambda bw: (put_code(bw, [200], 256), bw.put(0x5a5, 12)), 256, [11, 12])
pc('rpc_simple_two', lambda bw: (put_code(bw, [7, 200], 256), bw.put(0x5a5, 12)), 256, [19, 20, 21, 30, 31], 'simple, two symbols: one bit each; then the data ends')
pc('rpc_simple_dropped', lambda bw: (put_code(bw, [7, 200], 256), bw.put(0x5a5, 12)), 40, [19, 20], 'symbol 200 is past the alphabet of 40 and is dropped: one symbol is left')
pc('rpc_simple_none', lambda bw: (put_code(bw, [200], 256), bw.put(0x5a5, 12)), 40, [11], 'no symbol is left: refused')
def normal1(bw, use_max):
    lens = [0] * 40
    for s, l in ((0, 2), (1, 3), (2, 3), (9, 3), (10, 3), (11, 3), (30, 4), (39, 4)):
        lens[s] = l
    put_normal(bw, lens, use_max)
    bw.put(0xb5c3a, 20)
    return bw.pos() - 20
n1 = BW(); p1 = normal1(n1, False)
pc('rpc_normal', lambda bw: normal1(bw, False), 40, list(range(p1, p1 + 12)), 'normal: code lengths read with the code-length code, all 40 of them')
n2 = BW(); p2 = normal1(n2, True)
pc('rpc_normal_max', lambda bw: normal1(bw, True), 40, list(range(p2, p2 + 12)), 'normal with max_symbol: the lengths after the last code are 0')
def too_many(bw):
    bw.put(0, 1); bw.put(0, 4)
    for l in (0, 0, 1, 1):
        bw.put(l, 3)
    bw.put(1, 1); bw.put(7, 3); bw.put(65535, 16)
pc('rpc_max_too_large', too_many, 40, [0], 'max_symbol is 65537')
def cl_incomplete(bw):
    bw.put(0, 1); bw.put(0, 4)
    for l in (0, 0, 1, 2):
        bw.put(l, 3)
    bw.put(0, 1); bw.put(0xffff, 16)
pc('rpc_cl_incomplete', cl_incomplete, 40, [0], 'the code-length code is incomplete')
D('rpc_short_d', [0x00])
t('rpc_short', 'code_probe (read_prefix_code spec_prims rpc_short_d 40 0) [ 0 ]', 'codeProbe ((readPrefixCode specPrims rpc_short_d 40).run 0) [0]', 'the data ends')

# readGroup, readGroups
def grp(bw, g, r, b, a, d, cache=0):
    for used, size in ((g, 280 + cache), (r, 256), (b, 256), (a, 256), (d, 40)):
        put_code(bw, used, size)
bw = BW(); grp(bw, [3, 9], [1], [200, 201], [255], [0, 1]); pg1 = bw.pos(); grp(bw, [280, 283], [0], [5], [6, 7], [39], cache=4); pg2 = bw.pos(); bw.put(0x2d, 8)
D('groups_d', bw.bytes())
t('read_group_one', f'groups_probe (and_then (read_group spec_prims groups_d 0 0) (λ g. pure [ g ])) {pg2}',
  f'groupsProbe (((readGroup specPrims groups_d 0).run 0).map fun (g, p) => (#[g], p)) {pg2}', 'five simple codes; each is probed after the second group')
t('read_groups_two', f'groups_probe (and_then (read_group spec_prims groups_d 0 0) (λ g. read_groups spec_prims groups_d 2 1 [ g ])) {pg2}',
  f'groupsProbe ((do let g ← readGroup specPrims groups_d 0; readGroups specPrims groups_d 2 1 #[g]).run 0) {pg2}', 'the second group is read with a color cache of 2 bits: its green alphabet has 284 symbols')
t('read_groups_cache', f'groups_probe (read_groups spec_prims groups_d 2 1 [] {pg1}) {pg2}',
  f'groupsProbe ((readGroups specPrims groups_d 2 1 #[]).run {pg1}) {pg2}')
t('read_groups_zero', f'groups_probe (read_groups spec_prims groups_d 0 0 [] 3) 0', 'groupsProbe ((readGroups specPrims groups_d 0 0 #[]).run 3) 0')
t('read_groups_eof', f'groups_probe (read_groups spec_prims groups_d 0 3 [] 0) 0', 'groupsProbe ((readGroups specPrims groups_d 0 3 #[]).run 0) 0')

# readColorCacheInfo
t('read_color_cache_info_values', 'map (λ b. read_color_cache_info spec_prims [ b ] 0) [ 0, 0x0b, 0x17, 0x03, 0x01, 0x19, 0x1f ]',
  '[0, 0x0b, 0x17, 0x03, 0x01, 0x19, 0x1f].map fun (b : UInt8) => (readColorCacheInfo specPrims ⟨#[b]⟩).run 0',
  'no cache; 5 bits; 11 bits; 1 bit; 0 bits, 12 bits and 15 bits are refused')
t('read_color_cache_info_eof', '[ read_color_cache_info spec_prims [ 0x0b ] 4, read_color_cache_info spec_prims [] 0 ]',
  '[(readColorCacheInfo specPrims ⟨#[0x0b]⟩).run 4, (readColorCacheInfo specPrims ⟨#[]⟩).run 0]')

# groupIndex, copyPixels
t('group_index_values', '[ group_index None 3 4, group_index (Some (record { bits = 2; width = 2; image = [ 0xff000100, 0x00020034, 0x12ffff56, 7 ] })) 3 3, group_index (Some (record { bits = 2; width = 2; image = [ 0xff000100, 0x00020034, 0x12ffff56, 7 ] })) 4 3, group_index (Some (record { bits = 2; width = 2; image = [ 0xff000100, 0x00020034, 0x12ffff56, 7 ] })) 3 4, group_index (Some (record { bits = 2; width = 2; image = [ 0xff000100, 0x00020034, 0x12ffff56, 7 ] })) 7 7, group_index (Some (record { bits = 2; width = 2; image = [ 0xff000100, 0x00020034, 0x12ffff56, 7 ] })) 8 8 ]',
  '[groupIndex none 3 4, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 3 3, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 4 3, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 3 4, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 7 7, groupIndex (some ⟨2, 2, #[0xff000100, 0x00020034, 0x12ffff56, 7]⟩) 8 8]',
  'bits 8 to 23 of the entropy image pixel of the block')
t('copy_pixels_run', 'copy_pixels 2 1 5 3 [ 10, 20, 30, 0, 0, 0, 0, 0, 0 ] [ 1, 2, 3, 4 ]', 'copyPixels 2 1 5 3 #[10, 20, 30, 0, 0, 0, 0, 0, 0] #[1, 2, 3, 4]',
  'distance 1: the copy reads what it has just written')
t('copy_pixels_far', f'copy_pixels 0 4 2 4 [ {A_}, {B_}, {C_}, 4, 0, 0, 0 ] []', f'copyPixels 0 4 2 4 #[{A_}, {B_}, {C_}, 4, 0, 0, 0] #[]')
t('copy_pixels_cache', f'copy_pixels 3 2 3 2 [ {A_}, {B_}, 0, 0, 0, 0 ] (replicate 8 0)', f'copyPixels 3 2 3 2 #[{A_}, {B_}, 0, 0, 0, 0] (Array.replicate 8 0)')
t('copy_pixels_none', 'copy_pixels 2 1 0 3 [ 10, 20, 30 ] [ 1, 2, 3, 4 ]', 'copyPixels 2 1 0 3 #[10, 20, 30] #[1, 2, 3, 4]')

# ---- streams
def stream(name, f, comment=None, stages=False, w=None, h=None, decode=True):
    bw = BW(); f(bw)
    D(name, bw.bytes())
    if decode:
        t(f'decode_{name}', f'image_fields (decode {name})', f'imageFields (decode {name})', comment)

P4 = [0xff102030, 0xff405060, 0x80708090, 0x00a0b0c0, 0xffd0e0f0]
def s_1x1(bw):
    put_header(bw, 1, 1, alpha=1); end_transforms(bw)
    put_spatial_image(bw, 1, 1, [lit(0x80123456)])
stream('s_1x1', s_1x1, '1 x 1, no transform, five simple codes of one symbol: the pixel takes no bit')

def s_2x2_sg(bw):
    put_header(bw, 2, 2); put_subtract_green(bw); end_transforms(bw)
    a, b = 0xff102030, 0x7f8090a0
    put_spatial_image(bw, 2, 2, [lit(a), lit(b), lit(b), lit(a)])
stream('s_2x2_sg', s_2x2_sg, '2 x 2, subtract green, simple codes of two symbols')

def s_4x4_pred(bw):
    put_header(bw, 4, 4, alpha=1)
    put_transform_sub(bw, 0, 4, 4, 2, [0xff000b00]); end_transforms(bw)
    px = [P4[(i * 7 + i // 3) % 5] for i in range(16)]
    put_spatial_image(bw, 4, 4, [lit(p) for p in px], kind='normal', use_max=True)
stream('s_4x4_pred', s_4x4_pred, '4 x 4, predictor transform (mode 11, Select), normal codes with max_symbol')

def s_4x4_color(bw):
    put_header(bw, 4, 4)
    put_transform_sub(bw, 1, 4, 4, 2, [0xff20f00d]); end_transforms(bw)
    px = [P4[(i * 3 + i // 5) % 5] for i in range(16)]
    put_spatial_image(bw, 4, 4, [lit(p) for p in px], kind='normal')
stream('s_4x4_color', s_4x4_color, '4 x 4, color transform, normal codes without max_symbol')

def s_pal2(bw):
    put_header(bw, 5, 2)
    put_palette(bw, [0xff102030, 0x00f0e0d0]); end_transforms(bw)
    put_spatial_image(bw, 1, 2, [lit(0xff00b500), lit(0xff001a00)])
stream('s_5x2_pal2', s_pal2, '5 x 2, color indexing with 2 colors: 8 pixels in one, the index image is 1 x 2')

def s_pal3(bw):
    put_header(bw, 5, 2)
    put_palette(bw, [0xff102030, 0x00f0e0d0, 0x80808080]); put_subtract_green(bw); end_transforms(bw)
    put_spatial_image(bw, 2, 2, [lit(0xff00e400), lit(0xff000200), lit(0xff001b00), lit(0xff000100)])
stream('s_5x2_pal3_sg', s_pal3, '5 x 2, color indexing with 3 colors (4 pixels in one), then subtract green on the 2 x 2 index image')

def s_pal5(bw):
    put_header(bw, 3, 2)
    put_palette(bw, [0xff102030, 0x00f0e0d0, 0x80808080, 0x01010101, 0x7f000000]); end_transforms(bw)
    put_spatial_image(bw, 2, 2, [lit(0xff002100), lit(0xff000400), lit(0xff003000), lit(0xff000100)])
stream('s_3x2_pal5', s_pal5, '3 x 2, color indexing with 5 colors: 2 pixels in one')

def s_pal17(bw):
    put_header(bw, 2, 2)
    put_palette(bw, [0xff000000 + 3 * (i % 5) if i else 0xff102030 for i in range(17)]); end_transforms(bw)
    put_spatial_image(bw, 2, 2, [lit(0xff001000), lit(0xff000000), lit(0xff001400), lit(0xff000900)])
stream('s_2x2_pal17', s_pal17, '2 x 2, color indexing with 17 colors: one index each; index 20 is past the table and gives 0')

def cidx(bits, c):
    return ((0x1e35a7bd * c) & 0xffffffff) >> (32 - bits)
CA, CB, CC, CD = 0xff102030, 0xff405060, 0x80708090, 0x00a0b0c0
def s_cache(bw):
    put_header(bw, 4, 4); end_transforms(bw)
    toks = [lit(CA), lit(CB), ('cache', cidx(3, CA)), lit(CC), ('copy', 3, 1), ('cache', cidx(3, CC)),
            ('copy', 4, 2), ('copy', 2, 124), lit(CD), ('cache', cidx(3, CB))]
    put_spatial_image(bw, 4, 4, toks, cache_bits=3)
assert len({cidx(3, c) for c in (CA, CB, CC)}) == 3
stream('s_4x4_cache', s_cache, '4 x 4, color cache of 3 bits, cache codes, backward references: 3 pixels from the row above (distance code 1), 4 from the left (code 2, overlapping), 2 at distance 4 (code 124)')

def s_meta(bw):
    put_header(bw, 8, 1); end_transforms(bw)
    px = [CA, CB, CA, CC, CD, CD, CB, CD]
    put_spatial_image(bw, 8, 1, [lit(p) for p in px], meta=(2, [1, 0]))
stream('s_8x1_meta', s_meta, '8 x 1, entropy image of 2 x 1 blocks with prefix code groups 1 and 0')

def s_all(bw):
    put_header(bw, 4, 4)
    put_transform_sub(bw, 0, 4, 4, 2, [0xff000d00])
    put_transform_sub(bw, 1, 4, 4, 2, [0xff7f8081])
    put_subtract_green(bw); end_transforms(bw)
    px = [P4[(i * 2 + i // 4) % 5] for i in range(16)]
    toks = [lit(p) for p in px[:6]] + [('copy', 6, 3)] + [lit(p) for p in px[12:]]
    put_spatial_image(bw, 4, 4, toks, cache_bits=1)
stream('s_4x4_three', s_all, '4 x 4, predictor (mode 13), color and subtract green transforms, a cache of 1 bit, a backward reference with distance code 3 (one up, one left: distance 5)')

# errors
def e_twice(bw):
    put_header(bw, 2, 2); put_subtract_green(bw); put_subtract_green(bw); end_transforms(bw)
    put_spatial_image(bw, 2, 2, [lit(1)] * 4)
stream('e_transform_twice', e_twice, 'a transform is used twice')
def e_sig(bw):
    put_header(bw, 1, 1, signature=0x2e); end_transforms(bw); put_spatial_image(bw, 1, 1, [lit(1)])
stream('e_signature', e_sig, 'bad signature')
def e_ver(bw):
    put_header(bw, 1, 1, version=1); end_transforms(bw); put_spatial_image(bw, 1, 1, [lit(1)])
stream('e_version', e_ver, 'bad version')
def e_cache0(bw):
    put_header(bw, 1, 1); end_transforms(bw); bw.put(1, 1); bw.put(0, 4); bw.put(0, 1); put_data(bw, 1, 1, [lit(1)])
stream('e_cache_bits_0', e_cache0, 'a color cache of 0 bits')
def e_cache12(bw):
    put_header(bw, 1, 1); end_transforms(bw); bw.put(1, 1); bw.put(12, 4); bw.put(0, 1); put_data(bw, 1, 1, [lit(1)])
stream('e_cache_bits_12', e_cache12, 'a color cache of 12 bits')
def e_before(bw):
    put_header(bw, 2, 1); end_transforms(bw); put_spatial_image(bw, 2, 1, [('copy', 2, 2)])
stream('e_copy_before_start', e_before, 'a backward reference at the first pixel')
def e_past(bw):
    put_header(bw, 2, 1); end_transforms(bw); put_spatial_image(bw, 3, 1, [lit(5), ('copy', 2, 2)])
stream('e_copy_past_end', e_past, 'a backward reference of 2 pixels with 1 left')
D('e_truncated', data['s_4x4_pred'][:len(data['s_4x4_pred']) // 2])
t('decode_e_truncated', 'image_fields (decode e_truncated)', 'imageFields (decode e_truncated)', 'the first half of s_4x4_pred')
t('decode_empty', 'image_fields (decode [])', 'imageFields (decode ⟨#[]⟩)')
t('decode_pixels_no_group', 'decode_pixels spec_prims bits4 1 1 0 [] None 0 [ 0 ] [] 0', '(decodePixels specPrims bits4 1 1 0 #[] none 0 #[0] #[]).run 0', 'no prefix code group for the pixel')
t('decode_pixels_done', 'decode_pixels spec_prims bits4 2 1 0 [] None 2 [ 5, 6 ] [] 7', '(decodePixels specPrims bits4 2 1 0 #[] none 2 #[5, 6] #[]).run 7', 'no pixel is left: nothing is read')

# stages of one stream
t('read_header_s_4x4_pred', 'read_header spec_prims s_4x4_pred 0', '(readHeader specPrims s_4x4_pred).run 0')
t('read_header_only_values', '[ read_header_only s_4x4_pred, read_header_only s_1x1, read_header_only e_signature, read_header_only e_version, read_header_only [ 0x2f, 0, 0, 0 ] ]',
  '[readHeaderOnly s_4x4_pred, readHeaderOnly s_1x1, readHeaderOnly e_signature, readHeaderOnly e_version, readHeaderOnly ⟨#[0x2f, 0, 0, 0]⟩]')
for s, h, w in (('s_4x4_pred', 4, 4), ('s_4x4_three', 4, 4), ('s_5x2_pal3_sg', 2, 5), ('s_1x1', 1, 1)):
    t(f'read_transforms_{s}', f'read_transforms spec_prims {s} {h} 5 [] {w} [] 40', f'(readTransforms specPrims {s} {h} 5 [] {w} []).run 40',
      'the transforms in bitstream order, the width that is left, and the bit position' if s == 's_4x4_pred' else None)
t('read_transforms_no_fuel', 'read_transforms spec_prims s_4x4_three 4 0 [] 4 [] 40', '(readTransforms specPrims s_4x4_three 4 0 [] 4 []).run 40')
t('decode_image_stream_s_4x4_pred', 'decode_image_stream spec_prims s_4x4_pred 4 4 40', '(decodeImageStream specPrims s_4x4_pred 4 4).run 40')
D('s_4x4_pred_tail', data['s_4x4_pred'][5:])
t('decode_stream_tail', 'decode_stream s_4x4_pred_tail 4 4', 'decodeStream s_4x4_pred_tail 4 4', 's_4x4_pred without its 5 bytes of header, as an image stream of given size')
t('decode_stream_with_tail', 'decode_stream_with spec_prims s_4x4_pred_tail 4 4', 'decodeStreamWith specPrims s_4x4_pred_tail 4 4')
t('decode_stream_wrong_size', 'decode_stream s_4x4_pred_tail 5 5', 'decodeStream s_4x4_pred_tail 5 5', 'the same bytes read as 5 x 5')
t('decode_with_s_1x1', 'image_fields (decode_with spec_prims s_1x1)', 'imageFields (decodeWith specPrims s_1x1)')
bw = BW(); put_cache_info(bw, 0); put_data(bw, 2, 2, [lit(CA), lit(CB), lit(CB), lit(CA)]); D('data_2x2', bw.bytes())
t('decode_data_2x2', 'decode_data spec_prims data_2x2 2 2 0 None 1 1', '(decodeData specPrims data_2x2 2 2 0 none 1).run 1')
t('decode_entropy_coded_image_2x2', 'decode_entropy_coded_image spec_prims data_2x2 2 2 0', '(decodeEntropyCodedImage specPrims data_2x2 2 2).run 0')
t('decode_spatially_coded_image_meta', 'decode_spatially_coded_image spec_prims s_8x1_meta 8 1 41', '(decodeSpatiallyCodedImage specPrims s_8x1_meta 8 1).run 41')
t('decode_pixels_from_2', f'and_then (read_groups spec_prims data_2x2 0 1 [] 1) (λ gs. decode_pixels spec_prims data_2x2 2 2 0 gs None 2 [ 7, 8, 0, 0 ] [])',
  '(do let gs ← readGroups specPrims data_2x2 0 1 #[]; decodePixels specPrims data_2x2 2 2 0 gs none 2 #[7, 8, 0, 0] #[]).run 1', 'from pixel 2 on')


# ---- images made by libwebp's encoder (cwebp -lossless), and two of libwebp's test vectors
import struct, subprocess, tempfile, hashlib
CWEBP = '/var/data/diff-fuzz/webp/build/libwebp-tools/cwebp'
DWEBP = '/var/data/diff-fuzz/webp/build/libwebp-tools/dwebp'
def vp8l_payload(webp):
    assert webp[:4] == b'RIFF' and webp[8:12] == b'WEBP'
    p = 12
    while p < len(webp):
        tag, size = webp[p:p + 4], struct.unpack('<I', webp[p + 4:p + 8])[0]
        if tag == b'VP8L':
            return list(webp[p + 8:p + 8 + size])
        p += 8 + size + (size & 1)
    raise ValueError('no VP8L chunk')
def pam(w, h, rgba):
    return b'P7\nWIDTH %d\nHEIGHT %d\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n' % (w, h) + bytes(rgba)
def cwebp(w, h, rgba, *flags):
    with tempfile.TemporaryDirectory() as d:
        open(d + '/in.pam', 'wb').write(pam(w, h, rgba))
        subprocess.run([CWEBP, '-quiet', '-lossless', *flags, d + '/in.pam', '-o', d + '/out.webp'], check=True)
        return vp8l_payload(open(d + '/out.webp', 'rb').read())
IMGS = {
    '1x1': (1, 1, [0x12, 0x34, 0x56, 0x80]),
    '2x2': (2, 2, [255, 0, 0, 255, 0, 255, 0, 255, 0, 0, 255, 128, 10, 20, 30, 0]),
    '4x4_gradient': (4, 4, [v for i in range(16) for v in (16 * i, 255 - 9 * i, (i * i) % 256, 255)]),
    '4x4_noise': (4, 4, [(i * 97 + 13 * (i // 4)) % 251 for i in range(64)]),
    '4x4_two_colors': (4, 4, [v for i in range(16) for v in ((10, 200, 30, 255) if (i // 2 + i // 4) % 2 else (240, 16, 99, 255))]),
    '4x4_alpha': (4, 4, [v for i in range(16) for v in (i * 15, 255 - i * 15, 128, (i * 37) % 256)]),
}
seen = set()
for iname, (w, h, rgba) in IMGS.items():
    for flags in (('-z', '0'), ('-z', '3'), ('-z', '6'), ('-z', '9'), ('-z', '9', '-exact'), ('-z', '0', '-exact')):
        bs = cwebp(w, h, rgba, *flags)
        key = hashlib.sha1(bytes(bs)).hexdigest()
        if key in seen:
            continue
        seen.add(key)
        name = 'c_' + iname + '_' + ''.join(f.strip('-') for f in flags)
        D(name, bs)
        t(f'decode_{name}', f'image_fields (decode {name})', f'imageFields (decode {name})',
          f'cwebp -lossless {" ".join(flags)} on a {w} x {h} image')
        t(f'transforms_{name}', f'and_then (read_header spec_prims {name} 0) (λ hd. read_transforms spec_prims {name} hd.1 5 [] hd.0 [])',
          f'(do let (w, h, _) ← readHeader specPrims {name}; readTransforms specPrims {name} h 5 [] w []).run 0')
for f in ('lossless_vec_1_0.webp', 'one_color_no_palette.webp'):
    bs = vp8l_payload(open('/var/data/diff-fuzz/webp/corpus-src/libwebp-test-data/' + f, 'rb').read())
    hdr = bs[1] | bs[2] << 8 | bs[3] << 16 | bs[4] << 24
    print(f, 'is', (hdr & 0x3fff) + 1, 'x', ((hdr >> 14) & 0x3fff) + 1, len(bs), 'bytes')

vals = run_lean('lossless_t', ['WebP.Spec.Lossless'], 'WebP.Spec WebP.Spec.VP8L', lean_defs, T)

header = '''-- Tests of specs/Lossless.antt: each value is what the Lean definition computes.
-- Written by runs_tmp/S1/gen_lossless.py, which runs the Lean (`lake env lean --run`) and prints
-- its values here; the bitstreams are made by runs_tmp/S1/vp8l_enc.py.

from Prim.Native.Nat use suc, zero
from RattleGenerated.Prelude use
    Bool, List, None, Option, Some, [], false, length, pos, refl, true, ℕ, ℤ, ◌≡◌, ◌∷◌
from RattleIntegers.Integer use negsuc
from Rattle.webp_spec.specs.Core use range
use Rattle.webp_spec.specs.Prefix
from Rattle.webp_spec.specs.Prefix use Code
from Rattle.webp_spec.specs.Lossless use
    Group, Image, Transform-inverse, add_green_pixel, add_pixels, and_then, apply_inverse_transforms, argb, average2,
    build_code, cache_index, cache_insert, cache_size, ch_a, ch_b, ch_g, ch_r, clamp,
    clamp_add_subtract_full, clamp_add_subtract_half, color, color_indexing, color_transform_delta,
    copy_pixels, decode, decode_data, decode_entropy_coded_image, decode_image_stream, decode_pixels,
    decode_spatially_coded_image, decode_stream, decode_stream_with, decode_with,
    delta_decode_palette, distance_map, group_index, inverse_color, inverse_color_indexing,
    inverse_color_pixel, inverse_predictor, inverse_subtract_green, k_code_length_code_order,
    lossless_defs, plane_code_to_distance, predict, predictor, prefix_value_minus_one, pure, rb,
    read_code_lengths, read_color_cache_info, read_group, read_groups, read_header, read_header_only,
    read_prefix_code, read_sym, read_transforms, select, spec_prims, sub_sample_size, subtract_green,
    to_int8, width_bits
from native.List use replicate
from std.List use map

'''
out = header + antt_defs + antt_tests(T, vals, 'lossless_defs', C)
open(os.path.join(HERE, '../../spec/proofs/LosslessTests.antt'), 'w').write(out)
print(len(T), 'tests')
for k in ('decode_s_1x1', 'decode_s_4x4_cache', 'decode_s_4x4_three', 'decode_e_copy_past_end'):
    print(k, vals[k][:150])
print({k: len(v) for k, v in data.items()})
# libwebp on the same streams: its pixels must be the Lean's (a check of the inputs and of the Lean, not of the AnTT)
import re
def riff(payload):
    body = b'WEBP' + b'VP8L' + struct.pack('<I', len(payload)) + bytes(payload) + (b'\0' if len(payload) & 1 else b'')
    return b'RIFF' + struct.pack('<I', len(body)) + body
ok = bad = 0
for name, bs in data.items():
    key = 'decode_' + name
    if key not in vals or name[:2] not in ('s_', 'e_', 'c_'):
        continue
    with tempfile.TemporaryDirectory() as d:
        open(d + '/x.webp', 'wb').write(riff(bs))
        r = subprocess.run([DWEBP, '-quiet', '-pam', d + '/x.webp', '-o', d + '/x.pam'], capture_output=True)
        lean = vals[key]
        if r.returncode != 0:
            agree = lean == 'None'
        else:
            raw = open(d + '/x.pam', 'rb').read()
            body = raw[raw.index(b'ENDHDR\n') + 7:]
            argb = [body[i + 3] << 24 | body[i] << 16 | body[i + 1] << 8 | body[i + 2] for i in range(0, len(body), 4)]
            m = re.match(r'Some \((\d+), (\d+), (true|false), (.*)\)$', lean)
            agree = bool(m) and m.group(4) == antt_list(argb)
        ok += agree; bad += not agree
        if not agree:
            print('libwebp DIFFERS on', name, 'dwebp exit', r.returncode, 'lean', lean[:80])
print('libwebp agrees with the Lean on', ok, 'streams; differs on', bad)
