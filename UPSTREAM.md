# To be sent to libwebp

Bugs of libwebp's `main` (`7dbad401`, 2026-12-23). Nothing here has been sent yet. 1 to 5 are places where it breaks a specification and the
port does not follow it; `tools/chosen.patch` has those five as changes to libwebp's C, for testing, not in the form of a contribution. 6 is
in code that the port does not have, 7 an assertion that is stricter than the format.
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
* **Still to do:** a test for libwebp's own suite. The incremental decoder uses the same function; with the patch it gives
  what the port gives, call by call, on the files of `PROOFS-STATUS.md`, "The incremental decoder".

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

## 6. An incremental decoder that scales to YUV reports rows whose U and V are not written

* **Where:** `EmitRescaledYUV`, `src/dec/io_dec.c`. It calls `Rescale` for Y, U and V and returns the number of rows of Y alone; `CustomPut` adds
  that to `last_y`. The rescalers of U and V can be behind that of Y. `ExportRGB` in the same file takes care of it ("Hence the double test").
* **Why it is wrong:** `src/webp/decode.h` describes `last_y` as the last decoded row, and says that this part of the picture can be shown after
  each `WebPIAppend`. `WebPIDecodedArea` gives the same number as the height of the "visible rectangular area so far".
* **Effect:** a caller that draws the partial picture draws chroma rows that were not written: with a buffer from libwebp, uninitialised memory.
  Nothing is read or written out of bounds, Y is right, and so is the finished picture.
* **How often:** `tools/uv_rows.c` counts only chroma rows whose luma rows are all below `last_y`. Of 99 lossy files that decode, scaled in height, 16 bytes at
  a time: 3 at 0.9x, 66 at 1.3x, 90 at 3x, 91 at 6x (up to 3 rows of chroma); none at 1/3, 2x or one row more or less.
* **Sample:** `uv_rows ../corpus-src/libwebp-test-data/vp80-00-comprehensive-016.webp 176 187 16`.
* **Fix (tried on a copy):** `tools/uv_rows_fix.patch`. `EmitRescaledYUV` returns the rows that Y, U and V all have, from the `dst_y` of the
  scalers; `EmitRescaledAlphaYUV` takes the row to write to from the scaler of alpha instead of `last_y`. libwebp's still test images, YUV and YUVA,
  8 scales (2,064 runs): MSan finds nothing in the reported rows (528,478 of 1,493,856 calls before), finished pictures are the same, ASan and UBSan
  are clean. Not run against libwebp's own tests.
  `tools/uv_rows_fix_uv_lag.patch` is an earlier version, kept for reference: it adds a field `uv_lag` and subtracts it in the getters. Apply one or
  the other, not both.
* **2x too:** `uv_rows` leaves out a chroma row that is shared with a row not reported yet. Counting it, 2x is affected as well: `test.webp` to
  128x256 has 15 rows of chroma at `last_y` 31, and needs 16.
* **State:** the port has neither scaling nor YUV output. Found by `tools/api_fuzz.c` with MSan (`API_FUZZ_UV=1`).

## 7. A lossy partition of 2 GiB or more fails an assertion

* **Where:** `VP8InitBitReader`, `src/utils/bit_reader_utils.c`: `assert(size < (1u << 31));  // limit ensured by format and upstream checks`.
* **Why it is wrong:** nothing before it ensures that. The checks are against `MAX_CHUNK_PAYLOAD`, which is almost 4 GiB, as the format allows.
* **Effect:** a build with assertions aborts. With `NDEBUG`, as the makefiles have it, a 3 GB file decoded to the right picture; the reader
  uses pointers and `size_t`, so no harm is known on 64-bit targets. Not tried: sanitizers, 32-bit targets.
* **Sample:** too large to keep. Any lossy still, with zeros after it up to 3,000,000,000 bytes, and the sizes of 'RIFF' and 'VP8 ' set to cover them.
* **Fix:** drop the assertion or raise it to the format's limit, or return an error.
* **State:** low priority. The port requires inputs under 2 GiB, and `webp` refuses larger ones (`Error::TooLarge`), also those that libwebp decodes.
