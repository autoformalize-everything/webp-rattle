//! Test program for the crate `dec_vp8` (test scaffolding, not proved).
//!
//!   dec_vp8_cli yuv IN.webp OUT
//!
//! writes exactly what `tools/ref_decode yuv IN.webp OUT` writes for a lossy still image:
//! "OK <width> <height>\n" then the Y plane (width*height), U and V ((width+1)/2 * (height+1)/2
//! each) and A (width*height; 255 everywhere if the file has no alpha), or "ERR <status>\n".
//! For a file that libwebp decodes with its lossless decoder it writes "SKIP\n": that decoder is
//! not this crate's.
//!
//!   dec_vp8_cli yuv-noalpha IN.webp OUT
//!
//! is the same, but ignores an ALPH chunk (A is 255 everywhere): for testing the lossy decoder
//! on files with alpha while the alpha decoder is not there.
//!
//!   dec_vp8_cli crop X Y W H BYPASS IN.webp OUT
//!
//! writes what `runs_tmp/ref_yuv_crop X Y W H BYPASS IN.webp OUT` writes (tools/ref_yuv_crop.c):
//! the planes of the crop window X Y W H (W = 0: no cropping), without the in-loop filter if
//! BYPASS is 1 (`WebPDecoderOptions`' `use_cropping` and `bypass_filtering`).
//!
//! The container is read by a plain copy of `ParseHeadersInternal` of libwebp's
//! `src/dec/webp_dec.c` (the real port of that file is the crate `dec_webp`), so that the
//! lossy decoder gets the bytes that libwebp gives it and corrupted files fail the same way:
//! `ref_decode yuv` calls `WebPGetFeatures` (no `headers`), then `WebPDecode`, which calls
//! `GetFeatures` again and `DecodeInto`, which parses with `have_all_data = 1`.

use dec_common::{webp_io_init_from_options, VP8Io, VP8IoHooks, VP8StatusCode};
use dec_vp8::{vp8_decode, vp8_get_headers, vp8_get_info, VP8Decoder};

const TAG_SIZE: usize = 4;
const CHUNK_HEADER_SIZE: usize = 8;
const RIFF_HEADER_SIZE: usize = 12;
const VP8X_CHUNK_SIZE: usize = 10;
const MAX_IMAGE_AREA: u64 = 1u64 << 32;
const MAX_CHUNK_PAYLOAD: u32 = 0xffff_ffff - CHUNK_HEADER_SIZE as u32 - 1;
const VP8_FRAME_HEADER_SIZE: usize = 10;
const VP8L_FRAME_HEADER_SIZE: usize = 5;
const VP8L_MAGIC_BYTE: u8 = 0x2f;
const ALPHA_FLAG: u32 = 0x10;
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

/// `WebPHeaderStructure`, with offsets in the file for its pointers.
struct Headers {
    offset: usize,
    alpha: Option<(usize, usize)>, // start in the file, size
    compressed_size: usize,
    is_lossless: bool,
    riff_size: usize,
}

struct Parsed {
    status: VP8StatusCode,
    width: usize,
    height: usize,
    has_animation: bool,
    /// The parse reached a lossless bitstream, which this program does not handle.
    lossless: bool,
    headers: Option<Headers>,
}

/// `ParseHeadersInternal`. `with_headers` says that the C's `headers` is not NULL, and then
/// `have_all_data` is `headers->have_all_data`.
fn parse_headers_internal(file: &[u8], with_headers: bool, have_all_data: bool) -> Parsed {
    let mut out = Parsed {
        status: VP8StatusCode::Ok,
        width: 0,
        height: 0,
        has_animation: false,
        lossless: false,
        headers: None,
    };
    let mut pos = 0; // `data` is file[pos..]
    let mut canvas_width = 0usize;
    let mut canvas_height = 0usize;
    let mut image_width;
    let mut image_height;
    let mut found_vp8x = false;
    let have_all_data = with_headers && have_all_data;
    let mut hdrs = Headers { offset: 0, alpha: None, compressed_size: 0, is_lossless: false, riff_size: 0 };
    let status: VP8StatusCode;

    if file.len() < RIFF_HEADER_SIZE {
        out.status = VP8StatusCode::NotEnoughData;
        return out;
    }

    // ParseRIFF
    if file.len() >= RIFF_HEADER_SIZE && tag_is(file, b"RIFF") {
        if !tag_is(&file[8..], b"WEBP") {
            out.status = VP8StatusCode::BitstreamError; // Wrong image file signature.
            return out;
        } else {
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
            hdrs.riff_size = size as usize;
            pos += RIFF_HEADER_SIZE;
        }
    }
    let found_riff = hdrs.riff_size > 0;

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
    let _has_alpha = (flags & ALPHA_FLAG) != 0;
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
                if hdrs.riff_size > 0 && (total_size > hdrs.riff_size as u64) {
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
            hdrs.alpha = alpha;
        }

        // Skip over VP8/VP8L header: ParseVP8Header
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
                if (hdrs.riff_size >= minimal_size) && (size > hdrs.riff_size - minimal_size) {
                    status = VP8StatusCode::BitstreamError; // Inconsistent size information.
                    break 'parse;
                }
                if have_all_data && (size > data.len() - CHUNK_HEADER_SIZE) {
                    status = VP8StatusCode::NotEnoughData; // Truncated bitstream.
                    break 'parse;
                }
                // Skip over CHUNK_HEADER_SIZE bytes from VP8/VP8L Header.
                hdrs.compressed_size = size;
                pos += CHUNK_HEADER_SIZE;
                hdrs.is_lossless = is_vp8l;
            } else {
                // Raw VP8/VP8L bitstream (no header).
                // VP8LCheckSignature
                hdrs.is_lossless =
                    data.len() >= VP8L_FRAME_HEADER_SIZE && data[0] == VP8L_MAGIC_BYTE && (data[4] >> 5) == 0;
                hdrs.compressed_size = data.len();
            }
        }
        if hdrs.compressed_size > MAX_CHUNK_PAYLOAD as usize {
            out.status = VP8StatusCode::BitstreamError;
            return out;
        }

        if !hdrs.is_lossless {
            let data = &file[pos..];
            if data.len() < VP8_FRAME_HEADER_SIZE {
                status = VP8StatusCode::NotEnoughData;
                break 'parse;
            }
            // Validates raw VP8 data.
            match vp8_get_info(data, hdrs.compressed_size as u32 as usize) {
                Some((w, h)) => {
                    image_width = w;
                    image_height = h;
                }
                None => {
                    out.status = VP8StatusCode::BitstreamError;
                    return out;
                }
            }
        } else {
            // The lossless decoder is not this program's.
            out.lossless = true;
            return out;
        }
        // Validates image size coherency.
        if found_vp8x {
            if canvas_width != image_width || canvas_height != image_height {
                out.status = VP8StatusCode::BitstreamError;
                return out;
            }
        }
        if with_headers {
            hdrs.offset = pos;
            out.headers = Some(hdrs);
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

/// The output buffer of `WebPDecode` in `MODE_YUVA`, and the hooks of `src/dec/io_dec.c` for it
/// (`CustomSetup`, `CustomPut` with `EmitYUV` and `EmitAlphaYUV`, `CustomTeardown`).
struct YuvaOutput {
    /// `options->use_cropping` with `crop_left`, `crop_top`, `crop_width`, `crop_height`.
    crop: Option<(usize, usize, usize, usize)>,
    /// `options->bypass_filtering`.
    bypass_filtering: bool,
    width: usize,
    height: usize,
    y: Vec<u8>,
    u: Vec<u8>,
    v: Vec<u8>,
    a: Vec<u8>,
}

impl VP8IoHooks for YuvaOutput {
    fn setup(&mut self, io: &mut VP8Io) -> bool {
        // WebPIoInitFromOptions. `webp_io_init_from_options` is that function for no options;
        // the rest is what it does for cropping and bypass_filtering.
        if !webp_io_init_from_options(io) {
            return false;
        }
        if let Some((left, top, w, h)) = self.crop {
            let x = left & !1;
            let y = top & !1;
            if !check_crop_dimensions(io.width, io.height, x, y, w, h) {
                return false; // out of frame boundary error
            }
            io.use_cropping = true;
            io.crop_left = x;
            io.crop_top = y;
            io.crop_right = x + w;
            io.crop_bottom = y + h;
            io.mb_w = w;
            io.mb_h = h;
        }
        io.bypass_filtering = self.bypass_filtering;
        true
    }

    fn put(&mut self, io: &VP8Io, y: &[u8], u: &[u8], v: &[u8], a: Option<&[u8]>) -> bool {
        let mb_w = io.mb_w;
        let mb_h = io.mb_h;
        assert!((io.mb_y & 1) == 0);
        if mb_w == 0 || mb_h == 0 {
            return false;
        }
        // EmitYUV
        let y_stride = self.width;
        let uv_stride = (self.width + 1) / 2;
        let uv_w = (mb_w + 1) / 2;
        let uv_h = (mb_h + 1) / 2;
        for j in 0..mb_h {
            for i in 0..mb_w {
                self.y[(io.mb_y + j) * y_stride + i] = y[j * io.y_stride + i];
            }
        }
        for j in 0..uv_h {
            for i in 0..uv_w {
                self.u[((io.mb_y >> 1) + j) * uv_stride + i] = u[j * io.uv_stride + i];
                self.v[((io.mb_y >> 1) + j) * uv_stride + i] = v[j * io.uv_stride + i];
            }
        }
        // EmitAlphaYUV
        match a {
            Some(alpha) => {
                for j in 0..mb_h {
                    for i in 0..mb_w {
                        self.a[(io.mb_y + j) * y_stride + i] = alpha[j * io.width + i];
                    }
                }
            }
            None => {
                // the user requested alpha, but there is none, set it to opaque.
                for j in 0..mb_h {
                    for i in 0..mb_w {
                        self.a[(io.mb_y + j) * y_stride + i] = 0xff;
                    }
                }
            }
        }
        true
    }

    fn teardown(&mut self, _io: &VP8Io) {}
}

/// `WebPCheckCropDimensions`.
fn check_crop_dimensions(image_width: usize, image_height: usize, x: usize, y: usize, w: usize, h: usize) -> bool {
    !(w == 0 || h == 0 || x >= image_width || w > image_width || w > image_width - x
        || y >= image_height || h > image_height || h > image_height - y)
}

fn err(status: VP8StatusCode) -> Vec<u8> {
    format!("ERR {}\n", status as u32).into_bytes()
}

/// What `ref_decode yuv` writes for `file`. With `!with_alpha` an ALPH chunk is ignored. `crop`
/// and `bypass_filtering` are the options of `ref_yuv_crop`.
fn decode_yuv(
    file: &[u8],
    with_alpha: bool,
    crop: Option<(usize, usize, usize, usize)>,
    bypass_filtering: bool,
) -> Vec<u8> {
    // WebPGetFeatures
    let features = parse_headers_internal(file, false, false);
    if features.lossless {
        return b"SKIP\n".to_vec();
    }
    if features.status != VP8StatusCode::Ok {
        return err(features.status);
    }
    // WebPDecode: GetFeatures again (the same answer), then DecodeInto.
    // WebPParseHeaders
    let parsed = parse_headers_internal(file, true, true);
    if parsed.lossless {
        return b"SKIP\n".to_vec();
    }
    let mut status = parsed.status;
    if status == VP8StatusCode::Ok || status == VP8StatusCode::NotEnoughData {
        if parsed.has_animation {
            status = VP8StatusCode::UnsupportedFeature;
        }
    }
    if status != VP8StatusCode::Ok {
        return err(status);
    }
    let headers = parsed.headers.unwrap();

    let mut io = VP8Io::new();
    // io.data_size = headers.compressed_size, which can be more than there is
    let data = &file[headers.offset..file.len().min(headers.offset.saturating_add(headers.compressed_size))];
    let mut dec = VP8Decoder::new();
    dec.alpha_data = match headers.alpha {
        Some((start, size)) if with_alpha => Some(&file[start..start + size]),
        _ => None,
    };

    // Decode bitstream header, update io->width/io->height.
    if !vp8_get_headers(&mut dec, &mut io, data) {
        return err(dec.status); // An error occurred. Grab error status.
    }
    // WebPAllocateDecBuffer
    let (mut w, mut h) = (io.width, io.height);
    if w == 0 || h == 0 {
        return err(VP8StatusCode::InvalidParam);
    }
    if let Some((left, top, cw, ch)) = crop {
        if !check_crop_dimensions(w, h, left & !1, top & !1, cw, ch) {
            return err(VP8StatusCode::InvalidParam); // out of frame boundary.
        }
        w = cw;
        h = ch;
    }
    let uv_size = ((w + 1) / 2) * ((h + 1) / 2);
    let mut output = YuvaOutput {
        crop,
        bypass_filtering,
        width: w,
        height: h,
        y: vec![0u8; w * h],
        u: vec![0u8; uv_size],
        v: vec![0u8; uv_size],
        a: vec![0u8; w * h],
    };
    if !vp8_decode(&mut dec, &mut io, &mut output) {
        return err(dec.status);
    }

    let mut out = format!("OK {} {}\n", output.width, output.height).into_bytes();
    out.extend_from_slice(&output.y);
    out.extend_from_slice(&output.u);
    out.extend_from_slice(&output.v);
    out.extend_from_slice(&output.a);
    out
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mode = if args.len() >= 2 { args[1].as_str() } else { "" };
    if args.len() == 4 && (mode == "yuv" || mode == "yuv-noalpha") {
        let file = std::fs::read(args[2].as_str()).unwrap();
        let out = decode_yuv(&file, mode == "yuv", None, false);
        std::fs::write(args[3].as_str(), &out).unwrap();
    } else if args.len() == 9 && mode == "crop" {
        let n: Vec<usize> = (2..7).map(|i| args[i].parse().unwrap()).collect();
        let crop = if n[2] != 0 { Some((n[0], n[1], n[2], n[3])) } else { None };
        let file = std::fs::read(args[7].as_str()).unwrap();
        let out = decode_yuv(&file, true, crop, n[4] != 0);
        std::fs::write(args[8].as_str(), &out).unwrap();
    } else {
        eprintln!("usage: dec_vp8_cli yuv|yuv-noalpha IN.webp OUT");
        eprintln!("       dec_vp8_cli crop X Y W H BYPASS IN.webp OUT");
        std::process::exit(2);
    }
}
