#!/usr/bin/env python3
"""Writes spec/proofs/AnimTests.antt: values of the Lean `WebP.Spec.Anim` definitions, as `refl`
tests of specs/Anim.antt. Run: python3 gen_anim.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testgen import *

T, C = [], {}
lean_defs = '''
def frame (x y w h dur : Nat) (blend dispose : Bool) : FrameInfo := ⟨x, y, w, h, dur, blend, dispose, none, ⟨0, 0, 0⟩⟩
def alphas : List Nat := [0, 1, 127, 128, 254, 255]
'''
antt_defs = '''-- a frame with no chunks: `x y width height duration blend dispose`
abbrev frame : ℕ → ℕ → ℕ → ℕ → ℕ → Bool → Bool → FrameInfo
frame x y w h dur blend dispose =
    record {
      x = x; y = y; width = w; height = h; duration = dur; blend = blend; dispose = dispose;
      alph = None; bits = record { tag = 0; off = 0; size = 0 } }

abbrev alphas : List ℕ
alphas = [ 0, 1, 127, 128, 254, 255 ]

abbrev blend_color_of : ℕ × ℕ × ℕ × ℕ → ℕ
blend_color_of q = blend_color q.0 q.1 q.2 q.3

'''
def t(name, antt, lean, comment=None):
    T.append((name, antt, lean))
    if comment:
        C[name] = comment
def D(name, bs):
    global lean_defs, antt_defs
    lean_defs += lean_bytes(name, bs)
    antt_defs += antt_bytes(name, bs)

def px(*argb_like):
    return [b for p in argb_like for b in p]
R, G, B_, W_, T0 = (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 128), (250, 251, 252, 253), (9, 9, 9, 0)
H1, H2 = (200, 100, 50, 128), (10, 20, 30, 64)
canvas42 = px(R, G, B_, W_, T0, H1, H2, R)          # 4 x 2
D('canvas42', canvas42)
D('img22', px(H1, T0, G, H2))                        # 2 x 2
D('img21', px(H2, B_))                               # 2 x 1
D('img12', px(H1, R))                                # 1 x 2

t('round_div_values', '[ round_div 0 255, round_div 127 255, round_div 128 255, round_div 7 2, round_div 5 2, round_div 9 0, round_div 65025 255 ]',
  '[roundDiv 0 255, roundDiv 127 255, roundDiv 128 255, roundDiv 7 2, roundDiv 5 2, roundDiv 9 0, roundDiv 65025 255]', 'halves go up; a division by 0 gives 0')
t('blend_alpha_grid', 'map (λ p. blend_alpha (get_or alphas (p % 6) 0) (get_or alphas (p / 6) 0)) (range 36)',
  '(List.range 36).map fun p => blendAlpha (alphas.getD (p % 6) 0) (alphas.getD (p / 6) 0)', 'source alpha and destination alpha over 0, 1, 127, 128, 254, 255')
quads = [(255, 255, 0, 0), (255, 0, 100, 255), (200, 128, 100, 255), (200, 128, 100, 128), (17, 1, 250, 1), (0, 0, 0, 0), (90, 0, 77, 0),
         (255, 254, 255, 254), (1, 127, 254, 3), (100, 255, 200, 255), (13, 64, 240, 200)]
t('blend_color_values', 'map blend_color_of ' + antt_list(quads).replace('[ ', '[ ').replace("'", ''),
  '(' + str([list(q) for q in quads]).replace('[[', '[(').replace(']]', ')]').replace('], [', '), (') + ' : List (Nat × Nat × Nat × Nat)).map fun (a, b, c, d) => blendColor a b c d',
  '(source color, source alpha, destination color, destination alpha); 0 where both alphas are 0')
t('in_rect_grid', 'map (λ p. in_rect (frame 2 1 2 2 0 true false) (p % 5) (p / 5)) (range 20)',
  '(List.range 20).map fun p => inRect (frame 2 1 2 2 0 true false) (p % 5) (p / 5)', 'a 2 x 2 frame at (2, 1) on a 5 x 4 grid')
t('render_frame_blend', 'render_frame 4 canvas42 (frame 2 0 2 2 0 true false) img22', 'renderFrame 4 canvas42 (frame 2 0 2 2 0 true false) img22',
  'alpha-blending a 2 x 2 frame at (2, 0) onto a 4 x 2 canvas')
t('render_frame_no_blend', 'render_frame 4 canvas42 (frame 2 0 2 2 0 false false) img22', 'renderFrame 4 canvas42 (frame 2 0 2 2 0 false false) img22', 'the same frame, overwriting')
t('render_frame_blend_left', 'render_frame 4 canvas42 (frame 0 1 2 1 0 true true) img21', 'renderFrame 4 canvas42 (frame 0 1 2 1 0 true true) img21')
t('render_frame_short_image', 'render_frame 4 canvas42 (frame 0 0 2 2 0 false false) img21', 'renderFrame 4 canvas42 (frame 0 0 2 2 0 false false) img21',
  'an image shorter than its frame reads as 0 past its end')
t('render_frame_outside', 'render_frame 4 canvas42 (frame 4 0 2 2 0 false false) img22', 'renderFrame 4 canvas42 (frame 4 0 2 2 0 false false) img22', 'a frame beside the canvas changes nothing')
t('dispose_frame_values', '[ dispose_frame 4 canvas42 (frame 2 0 2 2 0 true true), dispose_frame 4 canvas42 (frame 0 1 1 1 0 true false), dispose_frame 4 canvas42 (frame 0 0 4 2 0 true true) ]',
  '[disposeFrame 4 canvas42 (frame 2 0 2 2 0 true true), disposeFrame 4 canvas42 (frame 0 1 1 1 0 true false), disposeFrame 4 canvas42 (frame 0 0 4 2 0 true true)]',
  'the rectangle becomes transparent black, whatever the frame\'s own disposal bit says')
t('compose_two_frames', 'compose 2 2 [ (frame 0 0 2 2 100 true false, img22), (frame 0 0 1 2 50 true false, img12) ]',
  'compose 2 2 [(frame 0 0 2 2 100 true false, img22), (frame 0 0 1 2 50 true false, img12)]',
  'a 2 x 2 canvas: a 2 x 2 frame, then a 1 x 2 frame blended over it')
t('compose_dispose', 'compose 2 2 [ (frame 0 0 2 2 100 true true, img22), (frame 0 0 1 2 50 true false, img12), (frame 0 0 2 1 50 false true, img21), (frame 0 0 2 2 1 true false, img22) ]',
  'compose 2 2 [(frame 0 0 2 2 100 true true, img22), (frame 0 0 1 2 50 true false, img12), (frame 0 0 2 1 50 false true, img21), (frame 0 0 2 2 1 true false, img22)]',
  'the first frame is disposed of before the second is drawn; the third overwrites and is disposed of before the fourth')
t('compose_4x2', 'compose 4 2 [ (frame 2 0 2 2 7 false true, img22), (frame 0 0 2 1 7 true false, img21) ]',
  'compose 4 2 [(frame 2 0 2 2 7 false true, img22), (frame 0 0 2 1 7 true false, img21)]')
t('compose_none', 'compose 2 2 []', 'compose 2 2 []')
t('compose_go_from', 'compose_go 4 canvas42 (Some (frame 0 0 2 1 0 true true)) [ (frame 2 0 2 2 7 true false, img22) ]',
  'compose.go 4 canvas42 (some (frame 0 0 2 1 0 true true)) [(frame 2 0 2 2 7 true false, img22)]', 'from a given canvas and a previous frame to dispose of')

vals = run_lean('anim_t', ['WebP.Spec.Anim'], 'WebP.Spec WebP.Spec.Anim', lean_defs, T)
header = '''-- Tests of specs/Anim.antt: each value is what the Lean definition computes.
-- Written by runs_tmp/S1/gen_anim.py, which runs the Lean (`lake env lean --run`) and prints its
-- values here.

from Prim.Native.Nat use suc, zero
from RattleGenerated.Prelude use
    Bool, List, None, Option, Some, [], false, refl, true, ℕ, ◌%◌, ◌/◌, ◌≡◌, ◌∷◌
from Rattle.webp_spec.specs.Anim use
    anim_defs, blend_alpha, blend_color, compose, compose_go, dispose_frame, in_rect, render_frame,
    round_div
from Rattle.webp_spec.specs.Container use FrameInfo
from Rattle.webp_spec.specs.Core use range
from native.List use get_or
from std.List use map

'''
open(os.path.join(HERE, '../../spec/proofs/AnimTests.antt'), 'w').write(header + antt_defs + antt_tests(T, vals, 'anim_defs', C))
print(len(T), 'tests')
