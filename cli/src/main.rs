// Test program for the Rattle port of libwebp's decoder. It writes exactly the bytes that
// tools/ref_decode writes for the same mode, so that results are compared with cmp:
//
//   webp_cli still IN.webp OUT    "OK <width> <height>\n" then width*height*4 bytes of RGBA, or
//                                 "ERR <VP8StatusCode>\n"
//   webp_cli anim  IN.webp OUT    "OK <canvas_width> <canvas_height> <loop_count> <bgcolor>
//                                 <frame_count>\n", then per frame "FRAME <timestamp>\n" and
//                                 canvas_width*canvas_height*4 bytes; "FAIL\n" if a frame fails to
//                                 decode; "ERR\n" if WebPAnimDecoderNew fails
//   webp_cli info  IN.webp OUT    "OK <width> <height> <has_alpha> <has_animation> <format>\n" or
//                                 "ERR <VP8StatusCode>\n"
//
// for testing the demuxer without any decoding:
//
//   webp_cli demux IN.webp OUT    what tools/ref_demux.c writes: what WebPDemux and
//                                 WebPDemuxPartial find, through the frame and chunk iterators
//
// for testing `webp::decode_webp`, many files in one run:
//
//   webp_cli judge LIST OUT [decode|anim|demux]   (`AnimationDecoder` and `demux_webp`.) LIST names a file in each line. For each, a line
//                                 "<lenient> <warnings> <strict> <file>": the results are "OK", "ERR<status>" or "REFUSED"
//                                 (NotConforming), the warnings one letter each (`letters`) or "-". (tools/judge.py)
//
// and, for testing the output stage (io_dec, dsp_yuv) without the lossy decoder:
//
//   webp_cli yuv2rgba IN.yuv OUT [EXTRA]   IN.yuv is what `ref_decode yuv` wrote. Runs the planes
//                                 through the hooks of WebPDecParams in the batches of rows that
//                                 the lossy decoder makes when its loop filter delays EXTRA rows
//                                 (0, 2 or 8), and writes what `still` writes.
//   webp_cli yuv2rgba IN.yuv OUT EXTRA nofancy   the same with point sampling (EmitSampledRGB)
//                                 where the default is the fancy upsampler: what
//                                 tools/ref_nofancy.c writes for the file.
use std::fs::File;
use std::io::Write;

use dec_common::{VP8Io, VP8IoHooks, VP8StatusCode, WebPCspMode};
use dec_webp::buffer_dec::webp_allocate_dec_buffer;
use dec_webp::format_constants::{TAG_ANIM, TAG_EXIF, TAG_ICCP, TAG_XMP};
use dec_webp::io_dec::OutputFunc;
use dec_webp::{webp_decode_rgba, webp_get_features, webp_i_append, webp_i_dec_get_rgb, webp_i_new_decoder, webp_i_update, WebPBitstreamFeatures, WebPDecParams};
use demux::demux::{
    webp_demux_get_chunk, webp_demux_next_chunk, webp_demux_prev_chunk, WebPChunkIterator,
};
use demux::{
    webp_anim_decoder_get_info, webp_anim_decoder_get_next, webp_anim_decoder_has_more_frames, webp_anim_decoder_new,
    webp_demux, webp_demux_get_frame, webp_demux_get_i, webp_demux_next_frame, webp_demux_partial,
    webp_demux_prev_frame, WebPDemuxState, WebPDemuxer, WebPFormatFeature, WebPIterator, WebPMuxAnimBlend,
    WebPMuxAnimDispose,
};

use webp::{decode_webp, demux_webp, AnimationDecoder, Decoding, Error, Warnings};

fn status_number(status: VP8StatusCode) -> u32 {
    match status {
        VP8StatusCode::Ok => 0,
        VP8StatusCode::OutOfMemory => 1,
        VP8StatusCode::InvalidParam => 2,
        VP8StatusCode::BitstreamError => 3,
        VP8StatusCode::UnsupportedFeature => 4,
        VP8StatusCode::Suspended => 5,
        VP8StatusCode::UserAbort => 6,
        VP8StatusCode::NotEnoughData => 7,
    }
}

/// One letter for each warning, "-" for none.
fn letters(w: &Warnings) -> String {
    let mut s = String::new();
    if w.riff_header { s.push('r'); }
    if w.vp8x_header { s.push('x'); }
    if w.broken_chunk { s.push('b'); }
    if w.misplaced_chunk { s.push('m'); }
    if w.alpha_size { s.push('a'); }
    if w.reserved_bits { s.push('c'); }
    if w.animation_header { s.push('n'); }
    if w.frame_header { s.push('f'); }
    if w.frame_size { s.push('s'); }
    if s.is_empty() { s.push('-'); }
    s
}

/// "OK", "ERR<status>" or "REFUSED", and the warnings.
fn verdict(error: Error) -> String {
    match error {
        Error::Decode(st) => format!("ERR{} -", status_number(st)),
        Error::NotConforming(w) => format!("REFUSED {}", letters(&w)),
        Error::TooLarge => String::from("TOOLARGE -"),
    }
}

fn judge_decode(data: &[u8], mode: Decoding) -> (String, Vec<Vec<u8>>) {
    match decode_webp(data, mode) {
        Ok(d) => (format!("OK {}", letters(&d.warnings)), vec![d.image.rgba]),
        Err(e) => (verdict(e), Vec::new()),
    }
}

/// FNV-1a over words, so that long animations are not kept in memory.
fn digest(bytes: &[u8]) -> Vec<u8> {
    let mut h = 0xcbf29ce484222325u64;
    for c in bytes.chunks(8) {
        let mut w = 0u64;
        for b in c { w = w << 8 | *b as u64; }
        h = (h ^ w).wrapping_mul(0x100000001b3);
        h ^= h >> 29;
    }
    h.to_le_bytes().to_vec()
}

fn judge_anim(data: &[u8], mode: Decoding) -> (String, Vec<Vec<u8>>) {
    let mut frames: Vec<Vec<u8>> = Vec::new();
    let mut dec = match AnimationDecoder::new(data, mode) {
        Ok(dec) => dec,
        Err(e) => return (verdict(e), frames),
    };
    loop {
        match dec.next_frame() {
            None => break,
            Some(Err(e)) => return (verdict(e), Vec::new()),
            Some(Ok(f)) => {
                let mut d = digest(&f.image.rgba);
                d.extend_from_slice(format!(" {}", f.timestamp).as_bytes());
                frames.push(d);
            }
        }
    }
    // (A number of frames other than the one in `info` is an error too.)
    if frames.len() != dec.info().frame_count {
        return (String::from("COUNT -"), frames);
    }
    // An animation has to give the canvases and times of the port's own animation decoder.
    if let Some(ported) = ported_frames(data) {
        if ported != frames {
            return (String::from("PIXELS -"), frames);
        }
    }
    (format!("OK {}", letters(&dec.warnings())), frames)
}

/// What `webp_anim_decoder_get_next` gives for an animation; `None` for a still image.
fn ported_frames(data: &[u8]) -> Option<Vec<Vec<u8>>> {
    let mut features = WebPBitstreamFeatures::new();
    webp_get_features(data, &mut features);
    if !features.has_animation {
        return None;
    }
    let mut frames = Vec::new();
    let mut dec = webp_anim_decoder_new(data)?;
    while webp_anim_decoder_has_more_frames(&dec) {
        let time = match webp_anim_decoder_get_next(&mut dec) {
            Some(time) => time,
            None => break,
        };
        let mut d = digest(&dec.curr_frame);
        d.extend_from_slice(format!(" {}", time).as_bytes());
        frames.push(d);
    }
    Some(frames)
}

fn judge_demux(data: &[u8], mode: Decoding) -> (String, Vec<Vec<u8>>) {
    match demux_webp(data, mode) {
        Ok(d) => {
            let all = format!("{} {} {} {} {:?} {:?} {:?} {:?}", d.width, d.height, d.loop_count, d.background, d.frames, d.iccp, d.exif, d.xmp);
            (format!("OK {}", letters(&d.warnings)), vec![all.into_bytes()])
        }
        Err(e) => (verdict(e), Vec::new()),
    }
}

fn judge(list: &[u8], out: &mut File, what: &str) {
    for name in std::str::from_utf8(list).unwrap().lines() {
        let data = match std::fs::read(name) {
            Ok(d) => d,
            Err(_) => { eprintln!("cannot read {}", name); std::process::exit(2); }
        };
        let run = |mode: Decoding| {
            if what == "demux" { judge_demux(&data, mode) } else if what == "anim" { judge_anim(&data, mode) } else { judge_decode(&data, mode) }
        };
        let (lenient, a) = run(Decoding::Lenient);
        let (strict, b) = run(Decoding::Strict);
        // What Strict gives has to be what Lenient gives.
        let word = if strict.as_str() == "OK -" && a != b { "DIFFERS" } else { strict.split(' ').next().unwrap() };
        out.write_all(format!("{} {} {}\n", lenient, word, name).as_bytes()).unwrap();
        if what == "demux" && a.len() == 1 {
            out.write_all(format!("  {}\n", std::str::from_utf8(&a[0]).unwrap()).as_bytes()).unwrap();
        }
    }
}

fn info(data: &[u8], out: &mut File) {
    let mut f = WebPBitstreamFeatures::new();
    let st = webp_get_features(data, &mut f);
    if st != VP8StatusCode::Ok {
        out.write_all(format!("ERR {}\n", status_number(st)).as_bytes()).unwrap();
    } else {
        let line = format!(
            "OK {} {} {} {} {}\n",
            f.width, f.height, f.has_alpha as u32, f.has_animation as u32, f.format
        );
        out.write_all(line.as_bytes()).unwrap();
    }
}

fn still(data: &[u8], out: &mut File) {
    match webp_decode_rgba(data) {
        Err(st) => {
            out.write_all(format!("ERR {}\n", status_number(st)).as_bytes()).unwrap();
        }
        Ok(buf) => {
            out.write_all(format!("OK {} {}\n", buf.width, buf.height).as_bytes()).unwrap();
            let mut y = 0;
            while y < buf.height {
                let start = buf.stride * y;
                out.write_all(&buf.rgba[start..start + buf.width * 4]).unwrap();
                y += 1;
            }
        }
    }
}

fn anim(data: &[u8], out: &mut File) {
    let mut dec = match webp_anim_decoder_new(data) {
        Some(dec) => dec,
        None => {
            out.write_all(b"ERR\n").unwrap();
            return;
        }
    };
    let info = webp_anim_decoder_get_info(&dec);
    let line = format!(
        "OK {} {} {} {} {}\n",
        info.canvas_width, info.canvas_height, info.loop_count, info.bgcolor, info.frame_count
    );
    out.write_all(line.as_bytes()).unwrap();
    while webp_anim_decoder_has_more_frames(&dec) {
        match webp_anim_decoder_get_next(&mut dec) {
            None => {
                out.write_all(b"FAIL\n").unwrap();
                break;
            }
            Some(ts) => {
                out.write_all(format!("FRAME {}\n", ts).as_bytes()).unwrap();
                let n = (info.canvas_width as usize) * (info.canvas_height as usize) * 4;
                out.write_all(&dec.curr_frame[0..n]).unwrap();
            }
        }
    }
}

fn dump_frame(out: &mut File, it: &WebPIterator) {
    let dispose = match it.dispose_method {
        WebPMuxAnimDispose::DisposeNone => 0,
        WebPMuxAnimDispose::DisposeBackground => 1,
    };
    let blend = match it.blend_method {
        WebPMuxAnimBlend::Blend => 0,
        WebPMuxAnimBlend::NoBlend => 1,
    };
    let line = format!(
        "frame {}/{} x={} y={} w={} h={} dur={} dispose={} blend={} complete={} alpha={} off={} size={}\n",
        it.frame_num,
        it.num_frames,
        it.x_offset,
        it.y_offset,
        it.width,
        it.height,
        it.duration,
        dispose,
        blend,
        it.complete as u32,
        it.has_alpha as u32,
        it.fragment_offset,
        it.fragment_size
    );
    out.write_all(line.as_bytes()).unwrap();
}

fn dump_chunk(out: &mut File, it: &WebPChunkIterator) {
    let line = format!("chunk {}/{} off={} size={}\n", it.chunk_num, it.num_chunks, it.chunk_offset, it.chunk_size);
    out.write_all(line.as_bytes()).unwrap();
}

fn dump_demux(out: &mut File, name: &str, dmux: &Option<WebPDemuxer<'_>>, state: i32) {
    let dmux = match dmux {
        Some(dmux) => {
            out.write_all(format!("{} OK state={}\n", name, state).as_bytes()).unwrap();
            dmux
        }
        None => {
            out.write_all(format!("{} NULL state={}\n", name, state).as_bytes()).unwrap();
            return;
        }
    };
    let line = format!(
        "flags={} canvas={}x{} loop={} bgcolor={} frames={}\n",
        webp_demux_get_i(dmux, WebPFormatFeature::FormatFlags),
        webp_demux_get_i(dmux, WebPFormatFeature::CanvasWidth),
        webp_demux_get_i(dmux, WebPFormatFeature::CanvasHeight),
        webp_demux_get_i(dmux, WebPFormatFeature::LoopCount),
        webp_demux_get_i(dmux, WebPFormatFeature::BackgroundColor),
        webp_demux_get_i(dmux, WebPFormatFeature::FrameCount)
    );
    out.write_all(line.as_bytes()).unwrap();
    {
        let mut it = WebPIterator::new();
        if webp_demux_get_frame(dmux, 1, &mut it) {
            loop {
                dump_frame(out, &it);
                if !webp_demux_next_frame(dmux, &mut it) {
                    break;
                }
            }
        }
        out.write_all(b"backwards\n").unwrap();
        if webp_demux_get_frame(dmux, 0, &mut it) {
            loop {
                dump_frame(out, &it);
                if !webp_demux_prev_frame(dmux, &mut it) {
                    break;
                }
            }
        }
    }
    let tags = [(TAG_ICCP, "ICCP"), (TAG_EXIF, "EXIF"), (TAG_XMP, "XMP "), (TAG_ANIM, "ANIM")];
    let mut t = 0;
    while t < 4 {
        let mut it = WebPChunkIterator::new();
        out.write_all(format!("chunks {}\n", tags[t].1).as_bytes()).unwrap();
        if webp_demux_get_chunk(dmux, tags[t].0, 1, &mut it) {
            loop {
                dump_chunk(out, &it);
                if !webp_demux_next_chunk(dmux, &mut it) {
                    break;
                }
            }
        }
        out.write_all(b"backwards\n").unwrap();
        if webp_demux_get_chunk(dmux, tags[t].0, 0, &mut it) {
            loop {
                dump_chunk(out, &it);
                if !webp_demux_prev_chunk(dmux, &mut it) {
                    break;
                }
            }
        }
        t += 1;
    }
}

// What tools/ref_demux writes.
fn demux_dump(data: &[u8], out: &mut File) {
    {
        let dmux = webp_demux(data);
        let state = if dmux.is_some() { 2 } else { -1 };
        dump_demux(out, "full", &dmux, state);
    }
    {
        let mut state = WebPDemuxState::ParseError;
        let dmux = webp_demux_partial(data, &mut state);
        let n = match state {
            WebPDemuxState::ParseError => -1,
            WebPDemuxState::ParsingHeader => 0,
            WebPDemuxState::ParsedHeader => 1,
            WebPDemuxState::Done => 2,
        };
        dump_demux(out, "partial", &dmux, n);
    }
}

// Parses "OK <w> <h>\n" and gives (w, h, the offset after the line).
fn parse_ok_line(data: &[u8]) -> Option<(usize, usize, usize)> {
    if data.len() < 3 || data[0] != b'O' || data[1] != b'K' || data[2] != b' ' {
        return None;
    }
    let mut pos = 3;
    let mut w = 0usize;
    while pos < data.len() && data[pos] != b' ' {
        w = w * 10 + (data[pos] - b'0') as usize;
        pos += 1;
    }
    pos += 1;
    let mut h = 0usize;
    while pos < data.len() && data[pos] != b'\n' {
        h = h * 10 + (data[pos] - b'0') as usize;
        pos += 1;
    }
    Some((w, h, pos + 1))
}

fn yuv2rgba(data: &[u8], out: &mut File, extra: usize, nofancy: bool) {
    let (w, h, start) = match parse_ok_line(data) {
        Some(x) => x,
        None => {
            out.write_all(b"ERR\n").unwrap();
            return;
        }
    };
    let uv_w = (w + 1) / 2;
    let uv_h = (h + 1) / 2;
    let y_plane = &data[start..start + w * h];
    let u_plane = &data[start + w * h..start + w * h + uv_w * uv_h];
    let v_plane = &data[start + w * h + uv_w * uv_h..start + w * h + 2 * uv_w * uv_h];
    let a_plane = &data[start + w * h + 2 * uv_w * uv_h..start + 2 * w * h + 2 * uv_w * uv_h];

    let mut params = WebPDecParams::new();
    params.output.colorspace = WebPCspMode::Rgba;
    let st = webp_allocate_dec_buffer(w, h, &mut params.output, false);
    if st != VP8StatusCode::Ok {
        out.write_all(format!("ERR {}\n", status_number(st)).as_bytes()).unwrap();
        return;
    }
    let mut io = VP8Io::new();
    io.width = w;
    io.height = h;
    if !params.setup(&mut io) {
        out.write_all(b"ERR setup\n").unwrap();
        return;
    }
    io.y_stride = w;
    io.uv_stride = uv_w;
    if nofancy {
        // What CustomSetup leaves when options->no_fancy_upsampling is set.
        io.fancy_upsampling = false;
        params.emit = OutputFunc::EmitSampledRgb;
    }
    // The rows that VP8's FinishRow gives for each row of macroblocks: all rows that are final,
    // which is up to the bottom of the macroblocks less the rows that the loop filter of the
    // next row of macroblocks may still change.
    let mb_h = (h + 15) / 16;
    let mut y_start = 0;
    let mut mb_y = 0;
    while mb_y < mb_h {
        let is_last_row = mb_y + 1 == mb_h;
        let mut y_end = (mb_y + 1) * 16;
        if !is_last_row {
            y_end -= extra;
        }
        if y_end > h {
            y_end = h;
        }
        if y_start < y_end {
            io.mb_y = y_start;
            io.mb_h = y_end - y_start;
            let ok = params.put(
                &io,
                &y_plane[y_start * w..],
                &u_plane[(y_start / 2) * uv_w..],
                &v_plane[(y_start / 2) * uv_w..],
                Some(&a_plane[y_start * w..]),
            );
            if !ok {
                out.write_all(b"ERR put\n").unwrap();
                return;
            }
        }
        y_start = y_end;
        mb_y += 1;
    }
    params.teardown(&io);
    let buf = &params.output;
    out.write_all(format!("OK {} {}\n", buf.width, buf.height).as_bytes()).unwrap();
    let mut y = 0;
    while y < buf.height {
        let s = buf.stride * y;
        out.write_all(&buf.rgba[s..s + buf.width * 4]).unwrap();
        y += 1;
    }
}

/// The sizes of the pieces for a way of cutting a file (`Piece` of tools/inc_log.c).
fn piece(way: usize, n: usize, rnd: &mut u32) -> usize {
    let mut next = || { *rnd ^= *rnd << 13; *rnd ^= *rnd >> 17; *rnd ^= *rnd << 5; *rnd as usize };
    match way {
        0 | 1 => if n > 20000 { 1 + n / 2000 } else { 1 },
        2 => 1 + next() % 7,
        3 => 1 + next() % (n / 4 + 2),
        _ => 4096,
    }
}

/// For every file of a list, decodes it in pieces in five ways, and writes what tools/inc_log.c writes.
/// A file of at most `max_bytes` is also cut in two at every place.
fn incremental(list: &[u8], out: &mut File, max_pixels: usize, max_bytes: usize) {
    for name in std::str::from_utf8(list).unwrap().lines() {
        let data = match std::fs::read(name) { Ok(d) => d, Err(_) => continue };
        let mut f = WebPBitstreamFeatures::new();
        let st = webp_get_features(&data, &mut f);
        if st == VP8StatusCode::Ok && (f.has_animation || f.width * f.height > max_pixels) { continue; }
        let ways = if data.len() > 1 && data.len() <= max_bytes { data.len() + 4 } else { 5 };
        for way in 0..ways {
            let mut line = format!("{} way {}:", name, way);
            let mut idec = webp_i_new_decoder();
            let mut rnd = 12345u32 + way as u32;
            let mut at = 0;
            let mut last = (5u32, None);
            let mut st = VP8StatusCode::Suspended;
            while at < data.len() && st == VP8StatusCode::Suspended {
                let k = if way < 5 { piece(way, data.len(), &mut rnd) } else if at == 0 { way - 4 } else { data.len() };
                let k = std::cmp::min(k, data.len() - at);
                at += k;
                st = if way & 1 == 1 {
                    // A buffer of its own for every call.
                    let copy = data[..at].to_vec();
                    webp_i_update(&mut idec, &copy)
                } else {
                    webp_i_append(&mut idec, &data[at - k..at])
                };
                let now = (status_number(st), webp_i_dec_get_rgb(&idec));
                if now != last {
                    line.push_str(&match now.1 { Some(y) => format!(" {}:{}/{}", at, now.0, y), None => format!(" {}:{}/-", at, now.0) });
                    last = now;
                }
            }
            if let Some(y) = webp_i_dec_get_rgb(&idec) {
                let o = &idec.params.output;
                let mut h = 0xcbf29ce484222325u64;
                for b in &o.rgba[..y * o.width * 4] { h = (h ^ *b as u64).wrapping_mul(0x100000001b3); }
                line.push_str(&format!(" = {}x{} {:016x}", o.width, o.height, h));
            }
            line.push('\n');
            out.write_all(line.as_bytes()).unwrap();
        }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() < 4 {
        eprintln!("usage: webp_cli still|anim|info IN.webp OUT");
        std::process::exit(2);
    }
    let data = match std::fs::read(args[2].as_str()) {
        Ok(d) => d,
        Err(_) => {
            eprintln!("cannot read {}", args[2]);
            std::process::exit(2);
        }
    };
    let mut out = match File::create(args[3].as_str()) {
        Ok(f) => f,
        Err(_) => {
            eprintln!("cannot write {}", args[3]);
            std::process::exit(2);
        }
    };
    let mode = args[1].as_str();
    // What `webp_decode_rgba` and `webp_anim_decoder_get_next` require. Nothing checks a `requires`
    // in a .rs file, so it is tested here. (libwebp asserts it in VP8InitBitReader.)
    if (mode == "still" || mode == "anim") && data.len() >= (1usize << 31) {
        eprintln!("{} is 2 GiB or more", args[2]);
        std::process::exit(2);
    }
    if mode == "info" {
        info(&data, &mut out);
    } else if mode == "still" {
        still(&data, &mut out);
    } else if mode == "anim" {
        anim(&data, &mut out);
    } else if mode == "judge" {
        judge(&data, &mut out, if args.len() > 4 { args[4].as_str() } else { "decode" });
    } else if mode == "demux" {
        demux_dump(&data, &mut out);
    } else if mode == "inc" {
        incremental(
            &data,
            &mut out,
            if args.len() > 4 { args[4].parse::<usize>().unwrap() } else { 1 << 20 },
            if args.len() > 5 { args[5].parse::<usize>().unwrap() } else { 0 },
        );
    } else if mode == "yuv2rgba" {
        let extra = if args.len() > 4 { args[4].parse::<usize>().unwrap() } else { 0 };
        let nofancy = args.len() > 5 && args[5].as_str() == "nofancy";
        yuv2rgba(&data, &mut out, extra, nofancy);
    } else {
        std::process::exit(2);
    }
}
