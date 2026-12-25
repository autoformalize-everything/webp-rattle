#!/usr/bin/env python3
"""Writes spec/proofs/BitsTests.antt: values of the Lean `WebP.Spec` definitions of Bits.lean, as
`refl` tests of specs/Bits.antt. Run: python3 gen_bits.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testgen import *

T, C = [], {}
def t(name, antt, lean, comment=None):
    T.append((name, antt, lean))
    if comment:
        C[name] = comment
BS = [0x2f, 0x01, 0xb5, 0x1c, 0x6e, 0xff, 0x80]
lean_defs = lean_bytes('bs', BS)
antt_defs = antt_bytes('bs', BS)
t('byte_values', 'map (byte bs) (range 9)', '(List.range 9).map (byte bs)', 'past the end a byte reads as 0')
t('le_values', '[ le bs 0 0, le bs 0 1, le bs 1 2, le bs 2 3, le bs 3 4, le bs 5 4, le bs 9 4, le bs 0 7 ]',
  '[le bs 0 0, le bs 0 1, le bs 1 2, le bs 2 3, le bs 3 4, le bs 5 4, le bs 9 4, le bs 0 7]')
t('u16_values', 'map (u16 bs) (range 8)', '(List.range 8).map (u16 bs)')
t('u24_values', 'map (u24 bs) (range 8)', '(List.range 8).map (u24 bs)')
t('u32_values', 'map (u32 bs) (range 8)', '(List.range 8).map (u32 bs)')
t('fourcc_values', "[ fourcc b'a' b'b' b'c' b'd', fourcc b'R' b'I' b'F' b'F', fourcc 0 0 0 1, fourcc 255 255 255 255 ]",
  "[fourcc 'a' 'b' 'c' 'd', fourcc 'R' 'I' 'F' 'F', fourcc (Char.ofNat 0) (Char.ofNat 0) (Char.ofNat 0) (Char.ofNat 1), fourcc (Char.ofNat 255) (Char.ofNat 255) (Char.ofNat 255) (Char.ofNat 255)]",
  'a character is its code')
t('fourcc_constants', '[ RIFF, WEBP, VP8, VP8L, VP8X, ANIM, ANMF, ALPH, ICCP, EXIF, XMP ]', '[RIFF, WEBP, VP8, VP8L, VP8X, ANIM, ANMF, ALPH, ICCP, EXIF, XMP]')
t('bit_values', 'map (bit bs) (range 60)', '(List.range 60).map (bit bs)', 'the least significant bit of each byte comes first; past the end the bits are 0')
t('read_bits_val_values', '[ read_bits_val bs 0 8, read_bits_val bs 0 0, read_bits_val bs 3 14, read_bits_val bs 16 32, read_bits_val bs 50 10, read_bits_val bs 7 1, read_bits_val bs 100 5 ]',
  '[readBitsVal bs 0 8, readBitsVal bs 0 0, readBitsVal bs 3 14, readBitsVal bs 16 32, readBitsVal bs 50 10, readBitsVal bs 7 1, readBitsVal bs 100 5]')
t('read_bits_values', '[ read_bits bs 0 8, read_bits bs 3 14, read_bits bs 24 32, read_bits bs 25 32, read_bits bs 56 0, read_bits bs 56 1, read_bits bs 57 0, read_bits [] 0 0 ]',
  '[readBits bs 0 8, readBits bs 3 14, readBits bs 24 32, readBits bs 25 32, readBits bs 56 0, readBits bs 56 1, readBits bs 57 0, readBits ⟨#[]⟩ 0 0]',
  'up to the last bit; one bit more is an error, and so is a position past the end')
vals = run_lean('bits_t', ['WebP.Spec.Bits'], 'WebP.Spec', lean_defs, T)
header = '''-- Tests of specs/Bits.antt: each value is what the Lean definition computes.
-- Written by runs_tmp/S1/gen_bits.py, which runs the Lean (`lake env lean --run`) and prints its
-- values here.

from Prim.Native.Nat use suc, zero
from RattleGenerated.Prelude use List, None, Option, Some, [], refl, ℕ, ◌≡◌, ◌∷◌
from Rattle.webp_spec.specs.Bits use
    ALPH, ANIM, ANMF, EXIF, ICCP, RIFF, VP8, VP8L, VP8X, WEBP, XMP, bit, byte, fourcc, le, read_bits,
    read_bits_val, u16, u24, u32
from Rattle.webp_spec.specs.Core use range
from std.List use map

'''
tail = '''-- The two examples that came with Bits.antt.
pub read_bits_example : read_bits [ 0x2f, 0x01 ] 0 8 ≡ Some (47, 8)
unfolding read_bits_val
read_bits_example = refl

pub read_bits_past_end : read_bits [ 0x2f, 0x01 ] 9 8 ≡ None
read_bits_past_end = refl
'''
open(os.path.join(HERE, '../../spec/proofs/BitsTests.antt'), 'w').write(header + antt_defs + antt_tests(T, vals, 'le read_bits_val', C) + tail)
print(len(T), 'tests')
