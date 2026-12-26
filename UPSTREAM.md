# To be sent to libwebp

Places where libwebp's `main` (`7dbad401`, 2026-12-23) breaks a specification and the port does not follow it. Nothing here has been
sent yet. `tools/chosen.patch` has all of them as changes to libwebp's C; it is for testing, not in the form of a contribution.
libwebp takes patches through Gerrit (chromium-review.googlesource.com, `webm/libwebp`), not GitHub.

## 1. `ParseVP8X` refuses a 'VP8X' chunk of more than ten bytes

* **Where:** `src/dec/webp_dec.c:127`, `chunk_size != VP8X_CHUNK_SIZE`.
* **Why it is wrong:** RFC 9649 §2.7: "Future specifications may add more fields. Unknown fields MUST be ignored." libwebp's own demuxer
  accepts such a chunk (`ParseVP8X` in `src/demux/demux.c`). `WebPAnimDecoderNew` calls `WebPGetFeatures` first, so it fails too.
* **Effect:** if the header ever gets another field, the decoders of today refuse the new files.
* **Sample:** `findings/container/vp8x-12-bytes.webp` (16x16, lossless, two more zero bytes). `WebPDecode` gives `VP8_STATUS_BITSTREAM_ERROR`.
* **Fix:** accept sizes from ten up to `MAX_CHUNK_PAYLOAD` and skip the whole chunk with its padding. `ParseOptionalChunks` has to
  count that size too: it starts `total_size` at 22, which would let chunks run past the RIFF payload.
* **State:** in the patch and in the port. `../FINDINGS.md` 11. No public report was found on 2026-12-26.
* **Still to do:** a test; the incremental decoder uses the same function and was not tested here.

## 2. `ALPHInit` refuses an image whose 'ALPH' header has a reserved bit set

* **Where:** `src/dec/alpha_dec.c:85`, `rsrv != 0`.
* **Why it is wrong:** RFC 9649 §2.7.1.2 on this field: "MUST be 0. Readers MUST ignore this field." image-webp ignores it (its #109).
* **Sample:** `../fuzz/repro/alph-reserved-bits/clean-rsrv-only.webp`. `WebPDecode` gives `VP8_STATUS_BITSTREAM_ERROR`.
* **Fix:** drop the test and the variable.
* **State:** in the patch and in the port. `../FINDINGS.md` 10.
* **Not part of it:** the same `if` refuses a preprocessing of 2 or 3. That breaks no rule: the values are undefined, and the RFC does not
  say what a reader does with them. Do not mix the two in a report (image-webp's #207 did, and was closed for it).

## 3. The demuxer refuses a file with a reserved 'VP8X' flag set

* **Where:** `IsValidExtendedFormat`, `src/demux/demux.c:686`, `feature_flags & ~ALL_VALID_FLAGS`. It affects `WebPDemux` and `WebPAnimDecoder`.
* **Why it is wrong:** RFC 9649 §2.7 on both reserved fields of the byte (0xc0 and 0x01): "MUST be 0. Readers MUST ignore this field." libwebp's
  own `WebPGetFeatures` and `WebPDecode` ignore them.
* **Effect:** if one of the flags ever gets a meaning, the demuxers of today refuse the new files.
* **Sample:** `../fuzz/repro/libwebp-demux-reserved-flags/` (`anim-control.webp` has the bits clear).
* **Fix:** drop the test.
* **State:** in the patch and in the port. `../FINDINGS.md` 17. An open change (9013943, "DO NOT SUBMIT") adds such a refusal to the muxer.

## 4. The demuxer refuses an 'ALPH' chunk before 'VP8L'

* **Where:** `StoreFrame` in `src/demux/demux.c`, "VP8L has its own alpha".
* **Why:** RFC 9649 §2.7.1.2 says such a frame SHOULD NOT have the chunk; `WebPDecode` ignores it, the demuxer refuses the file.
* **Sample:** `../fuzz/repro/libwebp-alph-before-vp8l/`. `../FINDINGS.md` 15.
* **State:** in the patch and in the port. Weaker than 1 to 3: a SHOULD, and an open change goes the other way for the muxer (9013943).

## 5. A VP8 partition of one byte

* **Where:** `src/utils/bit_reader_utils.c`.
* **Why:** RFC 6386's reference decoder ignores the byte and reads zeros; libwebp reads it and then reports the end of the data.
* **Sample:** `../fuzz/repro/libwebp-vp8-one-byte-partition/`. `../FINDINGS.md`, VP8 table, 12.
* **State:** in the patch and in the port. Only of interest for files made by hand.
