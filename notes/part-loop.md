# DecodeImageData for a part of the file: design (step 2 of the pieces proof)

t = dec0.br.buf.now (the data that have come), d = S.d (the file), S.e = 8 * length t.
1. utils_vp8l: `Full n br = (eos ≡ true) ⊎ (bit_pos + n ≤ 64) ⊎ (pos ≡ length buf)`. New clauses `full`: ShiftBytes (bit_pos < 8 ⊎ pos ≡ len),
   DoFill / FillBitWindow (Full 0 old → Full 32 new), ReadBits (Full 0 new). dec_vp8l: get_copy_length/distance (Full 0 → Full 0),
   decode_literals (Full 17 old → Full 0 new), read_symbol(_at): `onward { old.bit_pos ≤ new.bit_pos }`.
   Then `is_end_of_stream b ≡ false`, Full 0 b, pos ≤ len give Fresh (8*len) b.
2. PartMode: Way t d = (t ≡ d) ⊎ (Begins t d × 8 ≤ length t); mode_checked (from 1); mode_back (Mode new, Past old → Past new => Mode old);
   over_back (Loaded (over br d) → pos ≤ len t → Loaded br); *_mode versions giving SymbolOn / FilledOn / PrefixOn / PrefixRoomTo of `over` readers.
3. Pixels: RunGiven without `Whole`; LiteralsRun = e d.. → e ≡ 8*len br0.buf → Bytes d → Way → RunGiven (over br0 d) → Mode t d br → RunDone (over br d).
   RunLoop likewise (RunAt only under Mode of lbr: the peeked symbol is not checked before the next round). run_peek: the symbol's contract
   becomes a hypothesis of its first half only.
4. Main: ONLY the reader in `At` changes: MainAt and ReadAt use `over dec.br S.d`; everything else stays about the real `dec`.
   HeaderWith P S hdr (last component P): HeaderHeld = HeaderWith (Whole ..), loop uses HeaderWith ⊤. ImageWith P r S .. (r = reader in PixelsAt):
   ImageFrom = ImageWith (Whole ..) dec0.br, ImageOpen = ImageWith ⊤ (over dec0.br S.d). LeftWith r; ImageLeft = LeftWith dec.br.
   PartFrom S .. = (S.e ≡ 8*length t) × Bytes S.d × Way t S.d × ImageOpen S ..
   ImagePart = S px0 cache0 → PartFrom → Mode t S.d dec.br → LeftWith (over dec.br S.d) ..   (no claim once eos)
   MainLoop = S px0 cache0 → PartFrom → MainAt ..;  ImageAdvanced follows from ImagePart (Mode = inl, over_same, Carried).
   fetch_any, packed_fetch, copy_read, literal_run take real readers + Mode of the last one.
5. Breaks: is_end true and Mode of the final reader => t ≡ d, then as before (Loaded (over b d) refutes is_end).
