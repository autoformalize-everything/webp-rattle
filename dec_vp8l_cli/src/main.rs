//! Test program for the crate `dec_vp8l` (test scaffolding, not proved).
//!
//!   dec_vp8l_cli still IN.webp OUT
//!
//! writes exactly what `tools/ref_decode still IN.webp OUT` writes for a file that libwebp
//! decodes with its lossless decoder: "OK <width> <height>\n" then width*height*4 bytes of
//! RGBA, or "ERR <status>\n". For a file whose parse reaches a lossy bitstream it writes
//! "SKIP\n": that decoder is not this crate's.
//!
//!   dec_vp8l_cli alpha IN.webp OUT [EXTRA]
//!
//! decodes only the alpha plane of a lossy image with an ALPH chunk, calling
//! `vp8_decompress_alpha_rows` as `FinishRow` of libwebp's `src/dec/frame_dec.c` does: once per
//! macroblock row (16 rows), each band shifted up by EXTRA rows (0, 2 or 8: `kFilterExtraRows`
//! for the frame's loop filter; default 0) but for the first band's start and the last band's
//! end. It writes "OK <width> <height>\n" then the width*height alpha bytes, which are the A
//! plane at the end of what `ref_decode yuv` writes if that says OK; or "ERR <status>\n"; or
//! "SKIP\n" if the file has no ALPH chunk before a lossy bitstream.
//!
//!   dec_vp8l_cli bgra IN.webp OUT
//!
//! is `still` with the bytes of a pixel in the order b, g, r, a (`MODE_BGRA`). No reference
//! program writes that; it is compared with `still` after swapping the bytes.
//!
//!   dec_vp8l_cli stage IN.webp OUT
//!
//! writes how far `still` gets: "skip", "parse", "header", "image" or "ok" (for counting how
//! many test files reach the lossless decoder).
//!
//!   dec_vp8l_cli noalpha IN.webp OUT
//!
//! copies the file with its ALPH chunks renamed, for the test script (see `strip_alpha`).
//!
//! The container is read by a plain copy of `ParseHeadersInternal` of libwebp's
//! `src/dec/webp_dec.c` (the real port of that file is the crate `dec_webp`), so that the
//! decoder gets the bytes that libwebp gives it and corrupted files fail the same way:
//! `ref_decode still` calls `WebPGetFeatures` (no `headers`), then `WebPDecode`, which calls
//! `GetFeatures` again and `DecodeInto`, which parses with `have_all_data = 1` and gives the
//! lossless decoder the payload of the VP8L chunk (`io.data_size = headers.compressed_size`), or
//! what there is of it.

use dec_common::{webp_io_init_from_options, VP8Io, VP8StatusCode, WebPCspMode, WebPDecBuffer};
use dec_vp8l::{
    vp8_decompress_alpha_rows, vp8l_check_signature, vp8l_decode_header, vp8l_decode_image, vp8l_get_info,
    AlphaState, VP8LDecoder,
};

const TAG_SIZE: usize = 4;
const CHUNK_HEADER_SIZE: usize = 8;
const RIFF_HEADER_SIZE: usize = 12;
const VP8X_CHUNK_SIZE: usize = 10;
const MAX_IMAGE_AREA: u64 = 1u64 << 32;
const MAX_CHUNK_PAYLOAD: u32 = 0xffff_ffff - CHUNK_HEADER_SIZE as u32 - 1;
const VP8_FRAME_HEADER_SIZE: usize = 10;
const VP8L_FRAME_HEADER_SIZE: usize = 5;
const ANIMATION_FLAG: u32 = 0x02;

fn get_le24(d: &[u8]) -> u32 {
    d[0] as u32 | ((d[1] as u32) << 8) | ((d[2] as u32) << 16)
}

fn get_le32(d: &[u8]) -> u32 {
    get_le24(d) | ((d[3] as u32) << 24)
}

fn tag_is(d: &[u8], tag: &[u8]) -> bool {
    d[0] == tag[0] && d[1] == tag[1] && d[2] == tag[2] && d[3] == tag[3]
}

/// What `ParseHeadersInternal` gives, with offsets in the file for the C's pointers.
struct Parsed {
    status: VP8StatusCode,
    width: usize,
    height: usize,
    has_animation: bool,
    /// `headers->offset`, if the C fills `headers`.
    offset: Option<usize>,
    /// `headers->compressed_size`.
    compressed_size: usize,
    /// The parse reached a lossy bitstream ("VP8 " chunk or raw data that is not VP8L), which
    /// this program does not read: the start of that bitstream in the file. The fields above
    /// mean nothing then.
    lossy: Option<usize>,
    /// The canvas size of the VP8X chunk, if there is one.
    canvas: Option<(usize, usize)>,
    /// `headers->alpha_data`: start in the file and size.
    alpha: Option<(usize, usize)>,
}

/// `ParseHeadersInternal`. `with_headers` says that the C's `headers` is not NULL, and then
/// `have_all_data` is 1 (`DecodeInto`).
fn parse_headers_internal(file: &[u8], with_headers: bool) -> Parsed {
    let mut out = Parsed {
        status: VP8StatusCode::Ok,
        width: 0,
        height: 0,
        has_animation: false,
        offset: None,
        compressed_size: 0,
        lossy: None,
        canvas: None,
        alpha: None,
    };
    let have_all_data = with_headers;
    let mut pos = 0; // `data` is file[pos..]
    let mut canvas_width = 0usize;
    let mut canvas_height = 0usize;
    let mut image_width;
    let mut image_height;
    let mut found_vp8x = false;
    let mut riff_size = 0usize;
    let status: VP8StatusCode;

    if file.len() < RIFF_HEADER_SIZE {
        out.status = VP8StatusCode::NotEnoughData;
        return out;
    }

    // ParseRIFF
    if tag_is(file, b"RIFF") {
        if !tag_is(&file[8..], b"WEBP") {
            out.status = VP8StatusCode::BitstreamError; // Wrong image file signature.
            return out;
        }
        let size = get_le32(&file[TAG_SIZE..]);
        // Check that we have at least one chunk (i.e "WEBP" + "VP8?nnnn").
        if (size as usize) < TAG_SIZE + CHUNK_HEADER_SIZE {
            out.status = VP8StatusCode::BitstreamError;
            return out;
        }
        if size > MAX_CHUNK_PAYLOAD {
            out.status = VP8StatusCode::BitstreamError;
            return out;
        }
        if have_all_data && (size as usize > file.len() - CHUNK_HEADER_SIZE) {
            out.status = VP8StatusCode::NotEnoughData; // Truncated bitstream.
            return out;
        }
        // We have a RIFF container. Skip it.
        riff_size = size as usize;
        pos += RIFF_HEADER_SIZE;
    }
    let found_riff = riff_size > 0;

    // ParseVP8X
    let mut flags: u32 = 0;
    {
        let data = &file[pos..];
        let vp8x_size = CHUNK_HEADER_SIZE + VP8X_CHUNK_SIZE;
        if data.len() < CHUNK_HEADER_SIZE {
            out.status = VP8StatusCode::NotEnoughData; // Insufficient data.
            return out;
        }
        if tag_is(data, b"VP8X") {
            let chunk_size = get_le32(&data[TAG_SIZE..]);
            if chunk_size as usize != VP8X_CHUNK_SIZE {
                out.status = VP8StatusCode::BitstreamError; // Wrong chunk size.
                return out;
            }
            // Verify if enough data is available to validate the VP8X chunk.
            if data.len() < vp8x_size {
                out.status = VP8StatusCode::NotEnoughData; // Insufficient data.
                return out;
            }
            flags = get_le32(&data[8..]);
            let width = 1 + get_le24(&data[12..]);
            let height = 1 + get_le24(&data[15..]);
            if width as u64 * height as u64 >= MAX_IMAGE_AREA {
                out.status = VP8StatusCode::BitstreamError; // image is too large
                return out;
            }
            canvas_width = width as usize;
            canvas_height = height as usize;
            out.canvas = Some((canvas_width, canvas_height));
            // Skip over VP8X header bytes.
            pos += vp8x_size;
            found_vp8x = true;
        }
    }
    let animation_present = (flags & ANIMATION_FLAG) != 0;
    if !found_riff && found_vp8x {
        // Note: This restriction may be removed in the future, if it becomes
        // necessary to send VP8X chunk to the decoder.
        out.status = VP8StatusCode::BitstreamError;
        return out;
    }
    out.has_animation = animation_present;

    image_width = canvas_width;
    image_height = canvas_height;

    // The C's `goto ReturnWidthHeight` is the end of this block.
    'parse: {
        if found_vp8x && animation_present && !with_headers {
            status = VP8StatusCode::Ok;
            break 'parse; // Just return features from VP8X header.
        }

        if file.len() - pos < TAG_SIZE {
            status = VP8StatusCode::NotEnoughData;
            break 'parse;
        }

        // Skip over optional chunks if data started with "RIFF + VP8X" or "ALPH".
        if (found_riff && found_vp8x) || (!found_riff && !found_vp8x && tag_is(&file[pos..], b"ALPH")) {
            // ParseOptionalChunks
            let mut buf = pos; // `buf` is file[buf..]
            let mut total_size: u64 = (TAG_SIZE + // "WEBP".
                CHUNK_HEADER_SIZE + // "VP8Xnnnn".
                VP8X_CHUNK_SIZE) as u64; // data.
            let mut alpha: Option<(usize, usize)> = None;
            let st: VP8StatusCode;
            loop {
                pos = buf;
                let buf_size = file.len() - buf;
                if buf_size < CHUNK_HEADER_SIZE {
                    // Insufficient data.
                    st = VP8StatusCode::NotEnoughData;
                    break;
                }
                let chunk_size = get_le32(&file[buf + TAG_SIZE..]);
                if chunk_size > MAX_CHUNK_PAYLOAD {
                    st = VP8StatusCode::BitstreamError; // Not a valid chunk size.
                    break;
                }
                // For odd-sized chunk-payload, there's one byte padding at the end.
                let disk_chunk_size = (CHUNK_HEADER_SIZE as u32 + chunk_size + 1) & !1u32;
                total_size += disk_chunk_size as u64;

                // Check that total bytes skipped so far does not exceed riff_size.
                if riff_size > 0 && (total_size > riff_size as u64) {
                    st = VP8StatusCode::BitstreamError; // Not a valid chunk size.
                    break;
                }

                // Start of a (possibly incomplete) VP8/VP8L chunk implies that we have
                // parsed all the optional chunks.
                // Note: This check must occur before the check 'buf_size < disk_chunk_size'
                // below to allow incomplete VP8/VP8L chunks.
                if tag_is(&file[buf..], b"VP8 ") || tag_is(&file[buf..], b"VP8L") {
                    st = VP8StatusCode::Ok;
                    break;
                }

                if buf_size < disk_chunk_size as usize {
                    // Insufficient data.
                    st = VP8StatusCode::NotEnoughData;
                    break;
                }

                if tag_is(&file[buf..], b"ALPH") {
                    // A valid ALPH header.
                    alpha = Some((buf + CHUNK_HEADER_SIZE, chunk_size as usize));
                }

                // We have a full and valid chunk; skip it.
                buf += disk_chunk_size as usize;
            }
            if st != VP8StatusCode::Ok {
                status = st;
                break 'parse; // Invalid chunk size / insufficient data.
            }
            out.alpha = alpha;
        }

        // Skip over VP8/VP8L header: ParseVP8Header
        let is_lossless: bool;
        let compressed_size: usize;
        {
            let data = &file[pos..];
            let is_vp8 = tag_is(data, b"VP8 ");
            let is_vp8l = tag_is(data, b"VP8L");
            let minimal_size = TAG_SIZE + CHUNK_HEADER_SIZE; // "WEBP" + "VP8 nnnn" OR
                                                             // "WEBP" + "VP8Lnnnn"
            if data.len() < CHUNK_HEADER_SIZE {
                status = VP8StatusCode::NotEnoughData; // Insufficient data.
                break 'parse;
            }
            if is_vp8 || is_vp8l {
                // Bitstream contains VP8/VP8L header.
                let size = get_le32(&data[TAG_SIZE..]) as usize;
                if (riff_size >= minimal_size) && (size > riff_size - minimal_size) {
                    status = VP8StatusCode::BitstreamError; // Inconsistent size information.
                    break 'parse;
                }
                if have_all_data && (size > data.len() - CHUNK_HEADER_SIZE) {
                    status = VP8StatusCode::NotEnoughData; // Truncated bitstream.
                    break 'parse;
                }
                // Skip over CHUNK_HEADER_SIZE bytes from VP8/VP8L Header.
                compressed_size = size;
                pos += CHUNK_HEADER_SIZE;
                is_lossless = is_vp8l;
            } else {
                // Raw VP8/VP8L bitstream (no header).
                is_lossless = vp8l_check_signature(data);
                compressed_size = data.len();
            }
        }
        if compressed_size > MAX_CHUNK_PAYLOAD as usize {
            out.status = VP8StatusCode::BitstreamError;
            return out;
        }

        if !is_lossless {
            // The lossy decoder is not this program's (the C calls VP8GetInfo here).
            out.lossy = Some(pos);
            return out;
        } else {
            let data = &file[pos..];
            if data.len() < VP8L_FRAME_HEADER_SIZE {
                status = VP8StatusCode::NotEnoughData;
                break 'parse;
            }
            // Validates raw VP8L data.
            match vp8l_get_info(data) {
                Some((w, h, _has_alpha)) => {
                    image_width = w;
                    image_height = h;
                }
                None => {
                    out.status = VP8StatusCode::BitstreamError;
                    return out;
                }
            }
        }
        // Validates image size coherency.
        if found_vp8x {
            if canvas_width != image_width || canvas_height != image_height {
                out.status = VP8StatusCode::BitstreamError;
                return out;
            }
        }
        if with_headers {
            out.offset = Some(pos);
            out.compressed_size = compressed_size;
        }
        status = VP8StatusCode::Ok;
    }
    // ReturnWidthHeight:
    if status == VP8StatusCode::Ok || (status == VP8StatusCode::NotEnoughData && found_vp8x && !with_headers) {
        out.width = image_width;
        out.height = image_height;
        out.status = VP8StatusCode::Ok;
    } else {
        out.status = status;
    }
    out
}

fn err(status: VP8StatusCode) -> Vec<u8> {
    format!("ERR {}\n", status as u32).into_bytes()
}

/// What `ref_decode still` writes for `file`, and how far the file got: "skip", "parse" (it
/// failed in the container), "header" (in VP8LDecodeHeader), "image" (in VP8LDecodeImage) or
/// "ok".
fn decode_still(file: &[u8], colorspace: WebPCspMode) -> (&'static str, Vec<u8>) {
    // WebPGetFeatures
    let features = parse_headers_internal(file, false);
    if features.lossy.is_some() {
        return ("skip", b"SKIP\n".to_vec());
    }
    if features.status != VP8StatusCode::Ok {
        return ("parse", err(features.status));
    }
    // WebPDecode: GetFeatures again (the same answer), then DecodeInto.
    // WebPParseHeaders
    let parsed = parse_headers_internal(file, true);
    if parsed.lossy.is_some() {
        return ("skip", b"SKIP\n".to_vec());
    }
    let mut status = parsed.status;
    if status == VP8StatusCode::Ok || status == VP8StatusCode::NotEnoughData {
        if parsed.has_animation {
            status = VP8StatusCode::UnsupportedFeature;
        }
    }
    if status != VP8StatusCode::Ok {
        return ("parse", err(status));
    }
    let offset = parsed.offset.unwrap();

    let mut io = VP8Io::new();
    // io.data = headers.data + headers.offset; io.data_size = headers.compressed_size;
    let data = &file[offset..file.len().min(offset.saturating_add(parsed.compressed_size))];
    let mut dec = VP8LDecoder::new();
    if !vp8l_decode_header(&mut dec, data, &mut io) {
        return ("header", err(dec.status)); // An error occurred. Grab error status.
    }
    // WebPAllocateDecBuffer
    let (w, h) = (io.width, io.height);
    if w == 0 || h == 0 {
        return ("header", err(VP8StatusCode::InvalidParam));
    }
    let stride = 4 * w;
    let mut output =
        WebPDecBuffer { colorspace, width: w, height: h, rgba: vec![0u8; stride * h], stride };
    if !vp8l_decode_image(&mut dec, &mut io, &mut output) {
        return ("image", err(dec.status));
    }

    let mut out = format!("OK {} {}\n", w, h).into_bytes();
    out.extend_from_slice(&output.rgba);
    ("ok", out)
}

/// The alpha plane of `file`, a lossy image with an ALPH chunk, decoded in the bands of
/// `FinishRow` for a loop filter that holds back `extra` rows.
fn decode_alpha(file: &[u8], extra: usize) -> Vec<u8> {
    let parsed = parse_headers_internal(file, true);
    let vp8 = match parsed.lossy {
        Some(pos) => &file[pos..],
        None => return b"SKIP\n".to_vec(),
    };
    let alpha_data = match parsed.alpha {
        Some((start, size)) => &file[start..start + size],
        None => return b"SKIP\n".to_vec(),
    };
    // The size of the picture: from the frame header of the lossy bitstream (VP8GetInfo). The
    // real decoder fails if the canvas size of VP8X differs from it.
    if vp8.len() < VP8_FRAME_HEADER_SIZE || vp8[3] != 0x9d || vp8[4] != 0x01 || vp8[5] != 0x2a {
        return b"SKIP\n".to_vec();
    }
    let w = (((vp8[7] as usize) << 8) | vp8[6] as usize) & 0x3fff;
    let h = (((vp8[9] as usize) << 8) | vp8[8] as usize) & 0x3fff;
    if w == 0 || h == 0 {
        return b"SKIP\n".to_vec();
    }
    match parsed.canvas {
        Some(canvas) if canvas != (w, h) => return b"SKIP\n".to_vec(),
        _ => {}
    }

    let mut io = VP8Io::new();
    io.width = w;
    io.height = h;
    webp_io_init_from_options(&mut io);
    let mut state = AlphaState::new();
    let mut plane = vec![0u8; w * h];
    let mb_h = (h + 15) >> 4;
    for mb_y in 0..mb_h {
        // FinishRow
        let is_first_row = mb_y == 0;
        let is_last_row = mb_y >= mb_h - 1;
        let mut y_start = mb_y * 16;
        let mut y_end = (mb_y + 1) * 16;
        if !is_first_row {
            y_start -= extra;
        }
        if !is_last_row {
            y_end -= extra;
        }
        if y_end > io.crop_bottom {
            y_end = io.crop_bottom; // make sure we don't overflow on last row.
        }
        if y_start < y_end {
            match vp8_decompress_alpha_rows(&mut state, alpha_data, &io, y_start, y_end - y_start) {
                None => {
                    // VP8DecompressAlphaRows may have called VP8SetError itself; otherwise
                    // FinishRow sets VP8_STATUS_BITSTREAM_ERROR.
                    let status = state.status();
                    return err(if status != VP8StatusCode::Ok { status } else { VP8StatusCode::BitstreamError });
                }
                Some(offset) => {
                    // io->put, with EmitAlphaYUV
                    let a = &state.alpha_plane()[offset..];
                    let n = (y_end - y_start) * w;
                    plane[y_start * w..y_start * w + n].copy_from_slice(&a[..n]);
                }
            }
        }
    }

    let mut out = format!("OK {} {}\n", w, h).into_bytes();
    out.extend_from_slice(&plane);
    out
}

/// `file` with the tag of every ALPH chunk that `ParseHeadersInternal` would take changed to
/// "XLPH", so that libwebp decodes the lossy image without alpha. (For the test script: if
/// `ref_decode yuv` fails on a file and not on this one, it is the alpha plane that fails.)
fn strip_alpha(file: &[u8]) -> Vec<u8> {
    let mut out = file.to_vec();
    loop {
        let parsed = parse_headers_internal(&out, true);
        match parsed.alpha {
            Some((start, _size)) => out[start - CHUNK_HEADER_SIZE] = b'X',
            None => break,
        }
    }
    out
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mode = if args.len() >= 2 { args[1].as_str() } else { "" };
    if args.len() == 4 && mode == "still" {
        let file = std::fs::read(args[2].as_str()).unwrap();
        let (_stage, out) = decode_still(&file, WebPCspMode::Rgba);
        std::fs::write(args[3].as_str(), &out).unwrap();
    } else if args.len() == 4 && mode == "bgra" {
        let file = std::fs::read(args[2].as_str()).unwrap();
        let (_stage, out) = decode_still(&file, WebPCspMode::Bgra);
        std::fs::write(args[3].as_str(), &out).unwrap();
    } else if args.len() == 4 && mode == "stage" {
        let file = std::fs::read(args[2].as_str()).unwrap();
        let (stage, _out) = decode_still(&file, WebPCspMode::Rgba);
        std::fs::write(args[3].as_str(), format!("{}\n", stage).as_bytes()).unwrap();
    } else if (args.len() == 4 || args.len() == 5) && mode == "alpha" {
        let extra: usize = if args.len() == 5 { args[4].parse().unwrap() } else { 0 };
        let file = std::fs::read(args[2].as_str()).unwrap();
        let out = decode_alpha(&file, extra);
        std::fs::write(args[3].as_str(), &out).unwrap();
    } else if args.len() == 4 && mode == "noalpha" {
        let file = std::fs::read(args[2].as_str()).unwrap();
        let out = strip_alpha(&file);
        std::fs::write(args[3].as_str(), &out).unwrap();
    } else {
        eprintln!("usage: dec_vp8l_cli still|bgra|stage|noalpha IN.webp OUT | alpha IN.webp OUT [EXTRA]");
        std::process::exit(2);
    }
}
