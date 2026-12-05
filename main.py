#!/usr/bin/env python3
"""FIRST NOTE badge presentation.

Reads source.png (a screenshot of the FIRST NOTE stamp in the Detail Passport
section of a SYMPHONY Prelude profile), crops it to the stamp, scales it up
for legibility, frames it, and writes /output/entry.png (PNG, at most 1 MiB,
at most 1024x1024) for make.fun's FIRST NOTE: Badge Presentation Sprint.

Pure standard library: no third-party packages, no network, deterministic.
Two runs on the same source produce byte-identical output.
"""

import os
import struct
import sys
import zlib
from pathlib import Path

# --- Facts from the entrant's own profile (verified on-chain) -------------
NAME = "mase.ai"  # display name on the profile, as shown on the passport card
PASS_NO = 372    # Prelude Pass number
MELODY = "C5 E5 G4 A5 D5 C4 E5 C5"  # personal 8-note melody

# Crop rectangle (x0, y0, x1, y1) in source pixels: the Detail Passport card
# from the section heading through the SOUNDCHECK STAMPS row, measured on
# the 1280x3145 profile screenshot (title y~1154, melody y~1318, stamps
# y~1931, verified by visual grounding).
CROP = (160, 1052, 1120, 2165)

CAPTION = True   # draw a caption bar with the pass number and melody
CAPTION_H = 96   # caption bar height in output pixels
BORDER = 4       # frame border in output pixels
MAX_DIM = 1024   # longest output side in pixels
MAX_BYTES = 1048576  # 1 MiB

BG = (13, 13, 18)          # canvas background
BORDER_COLOR = (201, 162, 39)  # gold frame


# --- PNG decoding (8-bit, non-interlaced) ---------------------------------

def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png(path):
    """Return (width, height, flat RGB list of ints, length w*h*3)."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG file: " + str(path))
    pos = 8
    width = height = None
    bit_depth = color_type = interlace = None
    palette = None
    idat = bytearray()
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(
                ">IIBBBBB", chunk)
        elif ctype == b"PLTE":
            palette = chunk
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
        pos += 12 + length
    if bit_depth != 8:
        raise ValueError("only 8-bit PNG supported")
    if interlace != 0:
        raise ValueError("interlaced PNG not supported")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color_type]
    stride = width * channels
    raw = zlib.decompress(bytes(idat))
    flat = [0] * (width * height * 3)
    prev = bytearray(stride)
    p = 0
    for y in range(height):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 255
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif f == 3:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 255
        elif f == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                line[i] = (line[i] + _paeth(a, b, c)) & 255
        out = y * width * 3
        for x in range(width):
            o = x * channels
            if color_type == 2:
                r, g, b = line[o], line[o + 1], line[o + 2]
            elif color_type == 6:
                a = line[o + 3]
                r = (line[o] * a + BG[0] * (255 - a)) // 255
                g = (line[o + 1] * a + BG[1] * (255 - a)) // 255
                b = (line[o + 2] * a + BG[2] * (255 - a)) // 255
            elif color_type == 0:
                r = g = b = line[o]
            elif color_type == 4:
                a = line[o + 1]
                v = line[o]
                r = g = b = (v * a + BG[0] * (255 - a)) // 255
            else:  # palette
                i = line[o] * 3
                r, g, b = palette[i], palette[i + 1], palette[i + 2]
            flat[out] = r
            flat[out + 1] = g
            flat[out + 2] = b
            out += 3
        prev = line
    return width, height, flat


def encode_png(width, height, flat):
    """Encode a flat RGB list as PNG bytes (filter 0, zlib level 9)."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += bytes(flat[y * stride:(y + 1) * stride])
    comp = zlib.compress(bytes(raw), 9)

    def chunk(ctype, payload):
        out = struct.pack(">I", len(payload)) + ctype + payload
        return out + struct.pack(">I", zlib.crc32(ctype + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# --- Scaling ---------------------------------------------------------------

def _box_halve(flat, w, h):
    """Average 2x2 blocks; returns (flat, w//2, h//2)."""
    nw, nh = w // 2, h // 2
    out = [0] * (nw * nh * 3)
    for y in range(nh):
        for x in range(nw):
            s = ((2 * y) * w + 2 * x) * 3
            o = (y * nw + x) * 3
            for c in range(3):
                out[o + c] = (flat[s + c] + flat[s + 3 + c]
                              + flat[s + w * 3 + c] + flat[s + w * 3 + 3 + c] + 2) // 4
    return out, nw, nh


def _hscale(flat, w, h, dw):
    """Separable horizontal bilinear scale to width dw."""
    xmap = []
    for dx in range(dw):
        sx = (dx + 0.5) * w / dw - 0.5
        x0 = int(sx)
        if x0 < 0:
            x0, frac = 0, 0.0
        elif x0 >= w - 1:
            x0, frac = w - 1, 0.0
        else:
            frac = sx - x0
        xmap.append((x0, frac))
    out = [0] * (dw * h * 3)
    for y in range(h):
        base = y * w * 3
        obase = y * dw * 3
        for dx in range(dw):
            x0, frac = xmap[dx]
            s = base + x0 * 3
            s1 = s + 3 if x0 < w - 1 else s
            f0 = 1.0 - frac
            o = obase + dx * 3
            out[o] = int(flat[s] * f0 + flat[s1] * frac + 0.5)
            out[o + 1] = int(flat[s + 1] * f0 + flat[s1 + 1] * frac + 0.5)
            out[o + 2] = int(flat[s + 2] * f0 + flat[s1 + 2] * frac + 0.5)
    return out


def _vscale(flat, w, h, dh):
    """Separable vertical bilinear scale to height dh."""
    ymap = []
    for dy in range(dh):
        sy = (dy + 0.5) * h / dh - 0.5
        y0 = int(sy)
        if y0 < 0:
            y0, frac = 0, 0.0
        elif y0 >= h - 1:
            y0, frac = h - 1, 0.0
        else:
            frac = sy - y0
        ymap.append((y0, frac))
    out = [0] * (w * dh * 3)
    for dy in range(dh):
        y0, frac = ymap[dy]
        f0 = 1.0 - frac
        s = y0 * w * 3
        s1 = s + w * 3 if y0 < h - 1 else s
        o = dy * w * 3
        for i in range(w * 3):
            out[o + i] = int(flat[s + i] * f0 + flat[s1 + i] * frac + 0.5)
    return out


def scale_to(flat, w, h, dw, dh):
    """Scale flat RGB to dw x dh, with cheap 2x2 pre-decimation when far off."""
    while w > 2 * dw or h > 2 * dh:
        flat, w, h = _box_halve(flat, w, h)
    if w != dw:
        flat = _hscale(flat, w, h, dw)
        w = dw
    if h != dh:
        flat = _vscale(flat, w, h, dh)
    return flat


# --- Composition -----------------------------------------------------------

def crop_to(flat, w, h, box):
    x0, y0, x1, y1 = box
    x0 = max(0, min(w, x0))
    y0 = max(0, min(h, y0))
    x1 = max(x0 + 1, min(w, x1))
    y1 = max(y0 + 1, min(h, y1))
    nw, nh = x1 - x0, y1 - y0
    out = [0] * (nw * nh * 3)
    for y in range(nh):
        s = ((y0 + y) * w + x0) * 3
        o = y * nw * 3
        out[o:o + nw * 3] = flat[s:s + nw * 3]
    return out, nw, nh


def compose(flat, w, h):
    """Place the image on the canvas with border and caption bar.

    Returns (flat, width, height) of the finished 1024-max image.
    """
    cap_h = CAPTION_H if CAPTION else 0
    avail_w = MAX_DIM - 2 * BORDER
    avail_h = MAX_DIM - 2 * BORDER - cap_h
    factor = min(avail_w / w, avail_h / h)
    dw = max(1, int(w * factor))
    dh = max(1, int(h * factor))
    img = scale_to(flat, w, h, dw, dh)
    cw = dw + 2 * BORDER
    ch = dh + 2 * BORDER + cap_h
    canvas = [0] * (cw * ch * 3)
    for i in range(0, len(canvas), 3):
        canvas[i] = BG[0]
        canvas[i + 1] = BG[1]
        canvas[i + 2] = BG[2]
    # gold border frame: sides run the full height, top above the image,
    # bottom between the image and the caption bar
    def _paint(y0, y1, x0, x1):
        for y in range(y0, y1):
            o = (y * cw + x0) * 3
            for _ in range(x1 - x0):
                canvas[o] = BORDER_COLOR[0]
                canvas[o + 1] = BORDER_COLOR[1]
                canvas[o + 2] = BORDER_COLOR[2]
                o += 3
    _paint(0, BORDER, 0, cw)                          # top
    _paint(BORDER + dh, BORDER + dh + BORDER, 0, cw)  # bottom, above caption
    _paint(0, ch, 0, BORDER)                          # left
    _paint(0, ch, cw - BORDER, cw)                    # right
    # paste the scaled image
    for y in range(dh):
        s = y * dw * 3
        o = ((BORDER + y) * cw + BORDER) * 3
        canvas[o:o + dw * 3] = img[s:s + dw * 3]
    if CAPTION:
        draw_caption(canvas, cw, ch, dh)
    return canvas, cw, ch


# --- Bitmap font (5x7) and caption -----------------------------------------

# Each glyph is 7 rows; bit 4 (16) is the leftmost pixel, bit 0 the rightmost.
FONT = {
    "A": (14, 17, 17, 31, 17, 17, 17), "B": (30, 17, 17, 30, 17, 17, 30),
    "C": (14, 17, 16, 16, 16, 17, 14), "D": (30, 17, 17, 17, 17, 17, 30),
    "E": (31, 16, 16, 30, 16, 16, 31), "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15), "H": (17, 17, 17, 31, 17, 17, 17),
    "I": (14, 4, 4, 4, 4, 4, 14), "J": (7, 2, 2, 2, 2, 18, 12),
    "K": (17, 18, 20, 24, 20, 18, 17), "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17), "N": (17, 25, 21, 19, 17, 17, 17),
    "O": (14, 17, 17, 17, 17, 17, 14), "P": (30, 17, 17, 30, 16, 16, 16),
    "Q": (14, 17, 17, 17, 21, 18, 13), "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30), "T": (31, 4, 4, 4, 4, 4, 4),
    "U": (17, 17, 17, 17, 17, 17, 14), "V": (17, 17, 17, 17, 17, 10, 4),
    "W": (17, 17, 17, 21, 21, 21, 10), "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4), "Z": (31, 1, 2, 4, 8, 16, 31),
    "0": (14, 17, 19, 21, 25, 17, 14), "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 6, 8, 16, 31), "3": (31, 2, 4, 2, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2), "5": (31, 16, 30, 1, 1, 17, 14),
    "6": (14, 16, 16, 30, 17, 17, 14), "7": (31, 1, 2, 4, 8, 8, 8),
    "8": (14, 17, 17, 14, 17, 17, 14), "9": (14, 17, 17, 15, 1, 1, 14),
    " ": (0, 0, 0, 0, 0, 0, 0), "#": (10, 10, 31, 10, 31, 10, 10),
    "-": (0, 0, 0, 31, 0, 0, 0), ".": (0, 0, 0, 0, 0, 12, 12),
    ":": (0, 4, 0, 0, 0, 4, 0), "/": (1, 2, 2, 4, 8, 8, 16),
    "'": (4, 4, 8, 0, 0, 0, 0), "(": (2, 4, 8, 8, 8, 4, 2),
    ")": (8, 4, 2, 2, 2, 4, 8),
}

CAPTION_TEXT = (235, 225, 200)  # warm off-white


def _text_width(text, scale):
    return len(text) * 6 * scale - scale


def draw_text(canvas, cw, x, y, text, scale, color):
    """Draw text with the 5x7 bitmap font; unknown chars become spaces."""
    cx = x
    for ch in text:
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits & (16 >> col):
                    for dy in range(scale):
                        for dx in range(scale):
                            o = ((y + row * scale + dy) * cw + cx + col * scale + dx) * 3
                            canvas[o] = color[0]
                            canvas[o + 1] = color[1]
                            canvas[o + 2] = color[2]
        cx += 6 * scale


def draw_caption(canvas, cw, ch, dh):
    """Two centred lines under the image: name + pass number, then melody.

    The font scale adapts to the canvas width so the longest line always
    fits; the two lines are centred vertically in the caption bar.
    """
    cap_y = BORDER + dh + BORDER
    line1 = (" ".join([NAME, "Prelude Pass #%d" % PASS_NO])).strip().upper()
    line2 = MELODY.upper()
    longest = max(len(line1), len(line2))
    avail = cw - 2 * BORDER - 8
    scale = min(4, max(1, avail // (6 * longest)))
    total_h = 7 * scale + 10 + 7 * scale
    y = cap_y + (CAPTION_H - total_h) // 2
    for line in (line1, line2):
        tw = _text_width(line, scale)
        draw_text(canvas, cw, (cw - tw) // 2, y, line, scale, CAPTION_TEXT)
        y += 7 * scale + 10


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "source.png"
    if not src.exists():
        print("error: source screenshot not found: source.png")
        return 1
    w, h, flat = decode_png(src)
    print("source: %dx%d" % (w, h))
    if CROP is not None:
        flat, w, h = crop_to(flat, w, h, CROP)
        print("crop: %dx%d at (%d,%d)" % (w, h, CROP[0], CROP[1]))
    canvas, cw, ch = compose(flat, w, h)
    png = encode_png(cw, ch, canvas)
    tries = 0
    while len(png) > MAX_BYTES and tries < 8:
        # shrink the whole canvas by 10 percent and re-encode
        nw = max(1, int(cw * 0.9))
        nh = max(1, int(ch * 0.9))
        canvas = scale_to(canvas, cw, ch, nw, nh)
        cw, ch = nw, nh
        png = encode_png(cw, ch, canvas)
        tries += 1
    out_dir = Path("/output")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "entry.png").write_bytes(png)
    print("output: %dx%d, %d bytes" % (cw, ch, len(png)))
    print("valid: %s" % (len(png) <= MAX_BYTES and cw <= MAX_DIM and ch <= MAX_DIM))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
