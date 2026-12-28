# Builds the concrete files of notes/P9.md "Findings" and runs libwebp (tools/ref_decode), the
# port (webp_cli) and the Lean specification's parser (webp-lean) on each.
import struct, subprocess, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = ROOT + '/webp-rattle/runs_tmp/P9/findings'
SRC = ROOT + '/corpus-src/libwebp-test-data/'

def chunks(b):
    assert b[:4] == b'RIFF' and b[8:12] == b'WEBP'
    p, out = 12, []
    while p + 8 <= len(b):
        n = struct.unpack('<I', b[p + 4:p + 8])[0]
        out.append((b[p:p + 4], b[p + 8:p + 8 + n]))
        p += 8 + n + (n & 1)
    return out

def chunk(tag, payload):
    return tag + struct.pack('<I', len(payload)) + payload + (b'\0' if len(payload) & 1 else b'')

def riff(*cs):
    body = b'WEBP' + b''.join(cs)
    return b'RIFF' + struct.pack('<I', len(body)) + body

def vp8x(flags, w, h, extra=b''):
    return chunk(b'VP8X', bytes([flags, 0, 0, 0]) + struct.pack('<I', w - 1)[:3] + struct.pack('<I', h - 1)[:3] + extra)

lossy = chunks(open(SRC + 'small_31x13.webp', 'rb').read())[0][1]       # 'VP8 ' payload, 31 x 13
lossless = chunks(open(SRC + 'lossless_vec_1_4.webp', 'rb').read())[0][1]  # 'VP8L' payload
bits = int.from_bytes(lossless[1:5], 'little')
lw, lh, lalpha = (bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1, (bits >> 28) & 1
def with_alpha_hint(payload, a):
    v = int.from_bytes(payload[1:5], 'little')
    v = (v & ~(1 << 28)) | (a << 28)
    return payload[:1] + v.to_bytes(4, 'little') + payload[5:]

files = {
    # 11: a 'VP8X' chunk of 12 bytes (RFC 9649 2.7: later versions may add fields)
    'vp8x-12-bytes.webp': riff(vp8x(0, lw, lh, b'\0\0'), chunk(b'VP8L', lossless)),
    # the same file with a 'VP8X' chunk of 10 bytes: the control
    'vp8x-10-bytes.webp': riff(vp8x(0, lw, lh), chunk(b'VP8L', lossless)),
    # alpha flag clear, an 'ALPH' chunk (uncompressed, no filter), 'VP8 '
    'alph-without-flag.webp': riff(vp8x(0, 31, 13), chunk(b'ALPH', b'\0' + bytes([128]) * (31 * 13)), chunk(b'VP8 ', lossy)),
    # the same with the alpha flag set: the control
    'alph-with-flag.webp': riff(vp8x(0x10, 31, 13), chunk(b'ALPH', b'\0' + bytes([128]) * (31 * 13)), chunk(b'VP8 ', lossy)),
    # alpha flag set, 'VP8L' whose alpha_is_used bit is 0
    'flag-without-hint.webp': riff(vp8x(0x10, lw, lh), chunk(b'VP8L', with_alpha_hint(lossless, 0))),
    # alpha flag clear, 'VP8L' whose alpha_is_used bit is 1
    'hint-without-flag.webp': riff(vp8x(0, lw, lh), chunk(b'VP8L', with_alpha_hint(lossless, 1))),
}
print('lossless sample: %d x %d, alpha_is_used %d; lossy sample 31 x 13' % (lw, lh, lalpha))
def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip().replace('\n', ' | ')
for name, data in files.items():
    path = OUT + '/' + name
    open(path, 'wb').write(data)
    print('==', name, len(data), 'bytes')
    print('  hex:', data.hex() if len(data) <= 120 else data[:64].hex() + '...')
    for who, exe in (('libwebp', ROOT + '/webp-rattle/tools/ref_decode'), ('port   ', ROOT + '/webp-rattle/.out-W/bin/cli/webp_cli')):
        out = path + '.' + who.strip() + '.info'
        msg = run([exe, 'info', path, out])
        print('  %s: %s %s' % (who, msg, open(out).read().strip().replace('\n', ' | ') if os.path.exists(out) else ''))
    print('  lean info  :', run([ROOT + '/webp-lean/.lake/build/bin/webp-lean', 'info', path])[:300])
    print('  lean layout:', run([ROOT + '/webp-lean/.lake/build/bin/webp-lean', 'layout', path])[:300])
