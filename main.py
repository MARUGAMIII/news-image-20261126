#!/usr/bin/env python3
"""The World Today — one image summing up Thursday 26 November 2026.

A pure-stdlib program (Python 3.13, no network, no fonts on disk): it draws a
one-page newspaper front page for 26 November 2026 with a small embedded 5x7
bitmap font, then writes it as a 1024x1024 PNG to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR when set, for local runs).

Stories (all reported on 26 November 2026, cross-checked in two bulletins):
  1. Cairo: fuel tanker overturns and explodes on the Ring Road in Giza,
     31 killed, 26 injured, 27 vehicles charred.
  2. USA: Thanksgiving nor'easter cuts power to 836,000 homes and businesses;
     the Macy's Thanksgiving Day Parade is postponed for the first time in
     its 100-year history, to Saturday 28 November.
  3. USA: the trade representative proposes new tariffs on 14 economies
     (China capped at 20%, India 25%, Vietnam 35%); hearing 25 January.
  4. Ukraine: Russian missiles hit a shopping centre in Kyiv, 7 wounded;
     113 drones launched overnight.
  5. Strait of Hormuz: Iran says a supertanker carrying 2m barrels was hit
     by a mine near Khasab; Houthis strike Saudi Arabia's Red Sea port.
  6. Indonesia: illegal gold mine floods near Bogor, West Java; at least
     13 killed, more than a dozen missing.
  7. Markets: the Dow tops 50,000 for the first time.
  8. Gaza: Israeli strikes in Deir al-Balah kill 9, a third straight night
     of attacks despite a year-old ceasefire.

Deterministic: the same input always produces the same bytes.
"""

import math
import os
import struct
import zlib

W, H = 1024, 1024

PAPER = (247, 243, 234)
INK = (18, 18, 18)
NAVY = (14, 30, 62)
RED = (178, 32, 32)
GOLD = (198, 154, 52)
BLUE = (28, 86, 158)
TEAL = (14, 120, 110)
ORANGE = (214, 96, 20)
GREY = (110, 108, 100)
LIGHT = (232, 226, 212)
WHITE = (255, 255, 255)
SKY = (168, 200, 228)
DARKRED = (140, 20, 20)


# ---------------------------------------------------------------- PNG encoder
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(path, pixels):
    """pixels: bytearray of W*H*3 RGB bytes. Writes a deterministic PNG."""
    raw = bytearray()
    row = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += pixels[y * row:(y + 1) * row]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr)
    data += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    data += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(data)


# ------------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.px = bytearray(bytes(PAPER) * (W * H))

    def set(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i:i + 3] = bytes(color)

    def rect(self, x, y, w, h, color):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(W, x + w), min(H, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        fill = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * W + x0) * 3
            self.px[i:i + (x1 - x0) * 3] = fill

    def line(self, x0, y0, x1, y1, color, t=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            for a in range(t):
                for b in range(t):
                    self.set(x0 + a, y0 + b, color)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, color):
        r2 = r * r
        for yy in range(cy - r, cy + r + 1):
            dy = yy - cy
            span = int((r2 - dy * dy) ** 0.5)
            self.rect(cx - span, yy, span * 2 + 1, 1, color)

    def triangle(self, x0, y0, x1, y1, x2, y2, color):
        # scanline fill of a triangle
        pts = sorted([(x0, y0), (x1, y1), (x2, y2)], key=lambda p: p[1])
        (ax, ay), (bx, by), (cx, cy) = pts

        def edge(xa, ya, xb, yb, y):
            if yb == ya:
                return xa
            return xa + (xb - xa) * (y - ya) / (yb - ya)

        for y in range(ay, cy + 1):
            if y < by:
                xa = edge(ax, ay, bx, by, y)
                xb = edge(ax, ay, cx, cy, y)
            else:
                xa = edge(bx, by, cx, cy, y)
                xb = edge(ax, ay, cx, cy, y)
            x0, x1 = int(min(xa, xb)), int(max(xa, xb))
            self.rect(x0, y, x1 - x0 + 1, 1, color)


# ------------------------------------------------------------- 5x7 bitmap font
# Each glyph: 7 rows, each a 5-bit number (bit 4 = leftmost pixel).
FONT = {
    ' ': (0, 0, 0, 0, 0, 0, 0),
    'A': (0x0E, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    'B': (0x1E, 0x11, 0x11, 0x1E, 0x11, 0x11, 0x1E),
    'C': (0x0E, 0x11, 0x10, 0x10, 0x10, 0x11, 0x0E),
    'D': (0x1E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x1E),
    'E': (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x1F),
    'F': (0x1F, 0x10, 0x10, 0x1E, 0x10, 0x10, 0x10),
    'G': (0x0E, 0x11, 0x10, 0x17, 0x11, 0x11, 0x0F),
    'H': (0x11, 0x11, 0x11, 0x1F, 0x11, 0x11, 0x11),
    'I': (0x0E, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    'J': (0x07, 0x02, 0x02, 0x02, 0x02, 0x12, 0x0C),
    'K': (0x11, 0x12, 0x14, 0x18, 0x14, 0x12, 0x11),
    'L': (0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x1F),
    'M': (0x11, 0x1B, 0x15, 0x15, 0x11, 0x11, 0x11),
    'N': (0x11, 0x19, 0x15, 0x13, 0x11, 0x11, 0x11),
    'O': (0x0E, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    'P': (0x1E, 0x11, 0x11, 0x1E, 0x10, 0x10, 0x10),
    'Q': (0x0E, 0x11, 0x11, 0x11, 0x15, 0x12, 0x0D),
    'R': (0x1E, 0x11, 0x11, 0x1E, 0x14, 0x12, 0x11),
    'S': (0x0F, 0x10, 0x10, 0x0E, 0x01, 0x01, 0x1E),
    'T': (0x1F, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04),
    'U': (0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0x0E),
    'V': (0x11, 0x11, 0x11, 0x11, 0x11, 0x0A, 0x04),
    'W': (0x11, 0x11, 0x11, 0x15, 0x15, 0x1B, 0x11),
    'X': (0x11, 0x11, 0x0A, 0x04, 0x0A, 0x11, 0x11),
    'Y': (0x11, 0x11, 0x0A, 0x04, 0x04, 0x04, 0x04),
    'Z': (0x1F, 0x01, 0x02, 0x04, 0x08, 0x10, 0x1F),
    'a': (0, 0, 0x0E, 0x01, 0x0F, 0x11, 0x0F),
    'b': (0x10, 0x10, 0x1E, 0x11, 0x11, 0x11, 0x1E),
    'c': (0, 0, 0x0E, 0x10, 0x10, 0x11, 0x0E),
    'd': (0x01, 0x01, 0x0F, 0x11, 0x11, 0x11, 0x0F),
    'e': (0, 0, 0x0E, 0x11, 0x1F, 0x10, 0x0E),
    'f': (0x06, 0x08, 0x1E, 0x08, 0x08, 0x08, 0x08),
    'g': (0, 0, 0x0F, 0x11, 0x11, 0x0F, 0x01),
    'h': (0x10, 0x10, 0x1E, 0x11, 0x11, 0x11, 0x11),
    'i': (0x04, 0, 0x0C, 0x04, 0x04, 0x04, 0x0E),
    'j': (0x02, 0, 0x06, 0x02, 0x02, 0x12, 0x0C),
    'k': (0x10, 0x10, 0x12, 0x14, 0x18, 0x14, 0x12),
    'l': (0x0C, 0x04, 0x04, 0x04, 0x04, 0x04, 0x0E),
    'm': (0, 0, 0x1A, 0x15, 0x15, 0x15, 0x15),
    'n': (0, 0, 0x1E, 0x11, 0x11, 0x11, 0x11),
    'o': (0, 0, 0x0E, 0x11, 0x11, 0x11, 0x0E),
    'p': (0, 0, 0x1E, 0x11, 0x11, 0x1E, 0x10),
    'q': (0, 0, 0x0F, 0x11, 0x11, 0x0F, 0x01),
    'r': (0, 0, 0x16, 0x19, 0x10, 0x10, 0x10),
    's': (0, 0, 0x0F, 0x10, 0x0E, 0x01, 0x1E),
    't': (0x04, 0x04, 0x1F, 0x04, 0x04, 0x05, 0x06),
    'u': (0, 0, 0x11, 0x11, 0x11, 0x13, 0x0D),
    'v': (0, 0, 0x11, 0x11, 0x11, 0x0A, 0x04),
    'w': (0, 0, 0x11, 0x11, 0x15, 0x15, 0x0A),
    'x': (0, 0, 0x11, 0x0A, 0x04, 0x0A, 0x11),
    'y': (0, 0, 0x11, 0x11, 0x0F, 0x01, 0x0E),
    'z': (0, 0, 0x1F, 0x02, 0x04, 0x08, 0x1F),
    '0': (0x0E, 0x11, 0x13, 0x15, 0x19, 0x11, 0x0E),
    '1': (0x04, 0x0C, 0x04, 0x04, 0x04, 0x04, 0x0E),
    '2': (0x0E, 0x11, 0x01, 0x06, 0x08, 0x10, 0x1F),
    '3': (0x1F, 0x02, 0x04, 0x06, 0x01, 0x11, 0x0E),
    '4': (0x02, 0x06, 0x0A, 0x12, 0x1F, 0x02, 0x02),
    '5': (0x1F, 0x10, 0x1E, 0x01, 0x01, 0x11, 0x0E),
    '6': (0x06, 0x08, 0x10, 0x1E, 0x11, 0x11, 0x0E),
    '7': (0x1F, 0x01, 0x02, 0x04, 0x08, 0x08, 0x08),
    '8': (0x0E, 0x11, 0x11, 0x0E, 0x11, 0x11, 0x0E),
    '9': (0x0E, 0x11, 0x11, 0x0F, 0x01, 0x02, 0x0C),
    '.': (0, 0, 0, 0, 0, 0x0C, 0x0C),
    ',': (0, 0, 0, 0, 0x0C, 0x04, 0x08),
    ':': (0, 0x0C, 0x0C, 0, 0x0C, 0x0C, 0),
    ';': (0, 0x0C, 0x0C, 0, 0x0C, 0x04, 0x08),
    "'": (0x04, 0x04, 0x08, 0, 0, 0, 0),
    '-': (0, 0, 0, 0x0E, 0, 0, 0),
    '/': (0x01, 0x01, 0x02, 0x04, 0x08, 0x10, 0x10),
    '(': (0x02, 0x04, 0x08, 0x08, 0x08, 0x04, 0x02),
    ')': (0x08, 0x04, 0x02, 0x02, 0x02, 0x04, 0x08),
    '&': (0x0C, 0x12, 0x14, 0x08, 0x15, 0x12, 0x0D),
    '%': (0x19, 0x19, 0x02, 0x04, 0x08, 0x13, 0x13),
    '+': (0, 0x04, 0x04, 0x0E, 0x04, 0x04, 0),
    '!': (0x04, 0x04, 0x04, 0x04, 0x04, 0, 0x04),
    '?': (0x0E, 0x11, 0x01, 0x02, 0x04, 0, 0x04),
    '$': (0x04, 0x0F, 0x14, 0x0E, 0x05, 0x1E, 0x04),
    '"': (0x0A, 0x0A, 0x0A, 0, 0, 0, 0),
    '=': (0, 0, 0x1F, 0, 0x1F, 0, 0),
}


# ------------------------------------------------------------ text rendering
def char_w(scale):
    return 6 * scale


def text_w(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(cv, s, x, y, scale, color):
    """Draw text left-aligned at (x, y); returns the x just past the text."""
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT['?'])
        for r in range(7):
            bits = glyph[r]
            for c in range(5):
                if bits & (1 << (4 - c)):
                    cv.rect(cx + c * scale, y + r * scale, scale, scale, color)
        cx += 6 * scale
    return cx


def draw_text_centered(cv, s, cx, y, scale, color):
    draw_text(cv, s, cx - text_w(s, scale) // 2, y, scale, color)


def wrap_text(s, max_w, scale):
    """Greedy word wrap; returns a list of lines fitting max_w pixels."""
    lines, cur = [], ""
    for word in s.split(" "):
        trial = word if not cur else cur + " " + word
        if text_w(trial, scale) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def draw_para(cv, s, x, y, max_w, scale, color, leading=None):
    """Draw a wrapped paragraph; returns the y just below it."""
    lh = (7 * scale if leading is None else leading)
    for line in wrap_text(s, max_w, scale):
        draw_text(cv, line, x, y, scale, color)
        y += lh
    return y


# -------------------------------------------------------------- pictograms
def pic_flame(cv, x, y, s):
    """A flame: layered triangles on a dark red panel."""
    cv.rect(x, y, s, s, DARKRED)
    cv.triangle(x + s // 2, y + int(s * 0.10), x + int(s * 0.18), y + int(s * 0.78),
                x + int(s * 0.82), y + int(s * 0.78), ORANGE)
    cv.triangle(x + s // 2, y + int(s * 0.30), x + int(s * 0.30), y + int(s * 0.80),
                x + int(s * 0.70), y + int(s * 0.80), GOLD)
    cv.triangle(x + s // 2, y + int(s * 0.48), x + int(s * 0.38), y + int(s * 0.80),
                x + int(s * 0.62), y + int(s * 0.80), WHITE)


def pic_storm(cv, x, y, s):
    """Storm cloud, rain and a lightning bolt on a navy panel."""
    cv.rect(x, y, s, s, NAVY)
    cx, cy, r = x + s // 2, y + int(s * 0.38), int(s * 0.20)
    cv.circle(cx - r, cy, r, SKY)
    cv.circle(cx + r, cy, r, SKY)
    cv.circle(cx, cy - int(r * 0.7), r, SKY)
    cv.rect(cx - 2 * r, cy, 4 * r, int(r * 0.9), SKY)
    for i in range(4):
        rx = x + int(s * (0.22 + 0.17 * i))
        cv.line(rx, y + int(s * 0.62), rx - int(s * 0.05), y + int(s * 0.80),
                (120, 170, 220), 3)
    bx = x + int(s * 0.62)
    cv.line(bx, y + int(s * 0.55), bx - int(s * 0.08), y + int(s * 0.70), GOLD, 4)
    cv.line(bx - int(s * 0.08), y + int(s * 0.70), bx + int(s * 0.02),
            y + int(s * 0.70), GOLD, 4)
    cv.line(bx + int(s * 0.02), y + int(s * 0.70), bx - int(s * 0.06),
            y + int(s * 0.86), GOLD, 4)


def pic_chart(cv, x, y, s, panel=TEAL):
    """Rising bars and an arrow on a coloured panel (tariffs / markets)."""
    cv.rect(x, y, s, s, panel)
    base = y + int(s * 0.82)
    for i, h in enumerate((0.22, 0.38, 0.30, 0.52, 0.44, 0.66)):
        bx = x + int(s * (0.12 + 0.13 * i))
        bw = int(s * 0.09)
        cv.rect(bx, base - int(s * h), bw, int(s * h), WHITE)
    cv.line(x + int(s * 0.10), y + int(s * 0.62), x + int(s * 0.45),
            y + int(s * 0.38), GOLD, 4)
    cv.line(x + int(s * 0.45), y + int(s * 0.38), x + int(s * 0.85),
            y + int(s * 0.16), GOLD, 4)
    cv.line(x + int(s * 0.85), y + int(s * 0.16), x + int(s * 0.72),
            y + int(s * 0.16), GOLD, 4)
    cv.line(x + int(s * 0.85), y + int(s * 0.16), x + int(s * 0.85),
            y + int(s * 0.29), GOLD, 4)


def pic_blast(cv, x, y, s):
    """Explosion starburst over rooftops on a dark panel."""
    cv.rect(x, y, s, s, (52, 44, 40))
    bx, by = x + s // 2, y + int(s * 0.42)
    for i in range(10):
        ang = i * 0.628
        r1, r2 = int(s * 0.10), int(s * 0.30)
        x1 = bx + int(r1 * math.cos(ang))
        y1 = by + int(r1 * math.sin(ang))
        x2 = bx + int(r2 * math.cos(ang))
        y2 = by + int(r2 * math.sin(ang))
        cv.line(x1, y1, x2, y2, GOLD if i % 2 else ORANGE, 4)
    cv.circle(bx, by, int(s * 0.11), WHITE)
    cv.rect(x, y + int(s * 0.78), s, int(s * 0.22), INK)
    for i, h in enumerate((0.10, 0.16, 0.08, 0.14)):
        cv.rect(x + int(s * (0.08 + 0.22 * i)), y + int(s * 0.78) - int(s * h),
                int(s * 0.14), int(s * h), (90, 84, 76))


def pic_ship(cv, x, y, s):
    """A tanker on waves on a blue panel."""
    cv.rect(x, y, s, s, BLUE)
    cv.rect(x + int(s * 0.14), y + int(s * 0.42), int(s * 0.72), int(s * 0.16),
            DARKRED)
    cv.triangle(x + int(s * 0.14), y + int(s * 0.42), x + int(s * 0.14),
                y + int(s * 0.58), x + int(s * 0.28), y + int(s * 0.58), DARKRED)
    for i in range(3):
        cv.rect(x + int(s * (0.22 + 0.20 * i)), y + int(s * 0.28),
                int(s * 0.15), int(s * 0.14), GOLD)
    cv.rect(x + int(s * 0.62), y + int(s * 0.30), int(s * 0.10), int(s * 0.12),
            WHITE)
    for i in range(3):
        yy = y + int(s * (0.66 + 0.08 * i))
        cv.line(x + int(s * 0.06), yy, x + int(s * 0.94), yy, WHITE, 3)


def pic_mine(cv, x, y, s):
    """A mountain shaft and water on a brown panel."""
    cv.rect(x, y, s, s, (96, 72, 48))
    cv.triangle(x + s // 2, y + int(s * 0.08), x + int(s * 0.10),
                y + int(s * 0.72), x + int(s * 0.90), y + int(s * 0.72),
                (70, 52, 34))
    cv.triangle(x + s // 2, y + int(s * 0.08), x + int(s * 0.38),
                y + int(s * 0.30), x + int(s * 0.62), y + int(s * 0.30), WHITE)
    cv.rect(x + int(s * 0.42), y + int(s * 0.42), int(s * 0.16), int(s * 0.30),
            INK)
    cv.rect(x, y + int(s * 0.72), s, int(s * 0.28), (28, 86, 158))
    for i in range(3):
        yy = y + int(s * (0.78 + 0.07 * i))
        cv.line(x + int(s * 0.08), yy, x + int(s * 0.92), yy, SKY, 3)


def pic_chart_navy(cv, x, y, s):
    """pic_chart on a navy panel, so the markets cell differs from trade."""
    pic_chart(cv, x, y, s, panel=NAVY)


def pic_city(cv, x, y, s):
    """City rooftops under a smoke plume on a dark panel."""
    cv.rect(x, y, s, s, (40, 38, 44))
    cv.circle(x + int(s * 0.62), y + int(s * 0.22), int(s * 0.13),
              (150, 146, 138))
    cv.circle(x + int(s * 0.74), y + int(s * 0.14), int(s * 0.10),
              (150, 146, 138))
    cv.circle(x + int(s * 0.50), y + int(s * 0.16), int(s * 0.09),
              (120, 116, 108))
    for i, h in enumerate((0.34, 0.48, 0.28, 0.42)):
        bx = x + int(s * (0.08 + 0.22 * i))
        cv.rect(bx, y + int(s * 0.82) - int(s * h), int(s * 0.15),
                int(s * h), (88, 84, 78))
        cv.rect(bx + int(s * 0.04),
                y + int(s * 0.82) - int(s * h) + int(s * 0.06),
                int(s * 0.03), int(s * 0.03), GOLD)
        cv.rect(bx + int(s * 0.04),
                y + int(s * 0.82) - int(s * h) + int(s * 0.14),
                int(s * 0.03), int(s * 0.03), GOLD)
    cv.rect(x, y + int(s * 0.82), s, int(s * 0.18), INK)


# ------------------------------------------------------------------- layout
def story_cell(cv, x, y, w, h, pic, kicker, headline, summary):
    """One grid cell: pictogram left, kicker + headline + summary right."""
    pic(cv, x + 6, y + 16, 96)
    tx = x + 114
    tw = w - 120
    draw_text(cv, kicker, tx, y + 10, 2, RED)
    yy = draw_para(cv, headline, tx, y + 30, tw, 3, INK, leading=22)
    draw_para(cv, summary, tx, yy + 4, tw, 2, (60, 58, 52), leading=17)


def draw_page(cv):
    # frame
    cv.rect(0, 0, W, 4, INK)
    cv.rect(0, H - 4, W, 4, INK)
    cv.rect(0, 0, 4, H, INK)
    cv.rect(W - 4, 0, 4, H, INK)

    # masthead
    cv.rect(4, 4, W - 8, 128, NAVY)
    draw_text_centered(cv, "THE WORLD TODAY", W // 2, 34, 6, WHITE)
    cv.rect(300, 96, W - 600, 3, GOLD)
    draw_text_centered(cv, "THE DAY IN WORLD NEWS", W // 2, 106, 2, GOLD)

    # date band — the day this page sums up, impossible to miss
    cv.rect(4, 132, W - 8, 60, RED)
    draw_text_centered(cv, "THURSDAY 26 NOVEMBER 2026", W // 2, 148, 4, WHITE)

    # ---- lead story: Cairo tanker blast
    pic_flame(cv, 28, 220, 180)
    tx = 232
    draw_text(cv, "EGYPT - DISASTER", tx, 216, 2, RED)
    y = draw_para(cv, "31 KILLED AS FUEL TANKER EXPLODES IN CAIRO",
                  tx, 238, 760, 4, INK, leading=33)
    draw_para(cv, "A tanker overturned and exploded on the Ring Road in Giza, "
                  "charring 27 vehicles. The driver was arrested for "
                  "speeding at 110 km/h.",
              tx, y + 8, 760, 2, (60, 58, 52), leading=18)
    cv.rect(24, 424, W - 48, 2, INK)

    # ---- second story: Thanksgiving storm
    pic_storm(cv, 28, 448, 120)
    tx = 168
    draw_text(cv, "UNITED STATES - WEATHER", tx, 442, 2, RED)
    y = draw_para(cv, "THANKSGIVING STORM CUTS POWER TO 836,000",
                  tx, 464, 828, 3, INK, leading=24)
    draw_para(cv, "Macy's parade postponed for the first time in 100 years; "
                  "rescheduled to Saturday. Pennsylvania worst hit, near "
                  "230,000 customers out.",
              tx, y + 6, 828, 2, (60, 58, 52), leading=18)
    cv.rect(24, 580, W - 48, 2, INK)

    # ---- grid of six more stories
    cells = [
        (pic_chart, "TRADE", "US PROPOSES TARIFFS ON 14 ECONOMIES",
         "China capped at 20%, India 25%. Hearing 25 January."),
        (pic_blast, "UKRAINE - WAR", "MISSILES HIT KYIV SHOPPING CENTRE",
         "Seven wounded in the capital; 113 drones reported overnight."),
        (pic_ship, "ENERGY", "TANKER 'HIT BY MINE' IN STRAIT OF HORMUZ",
         "Supertanker with 2m barrels 'struck near Khasab'."),
        (pic_mine, "INDONESIA", "13 KILLED IN JAVA GOLD-MINE FLOOD",
         "Illegal mine floods near Bogor; many missing."),
        (pic_chart_navy, "MARKETS", "DOW TOPS 50,000 FOR FIRST TIME",
         "Milestone as tech shares fall on AI worries."),
        (pic_city, "GAZA", "NINE KILLED IN GAZA STRIKES",
         "Third straight night of attacks in Deir al-Balah."),
    ]
    gx, gy = 24, 596
    cw, ch = 484, 128
    for i, (pic, kicker, headline, summary) in enumerate(cells):
        cx = gx + (i % 2) * (cw + 8)
        cy = gy + (i // 2) * ch
        story_cell(cv, cx, cy, cw, ch, pic, kicker, headline, summary)
        if i % 2 == 0:
            cv.rect(cx + cw + 2, cy + 8, 2, ch - 16, LIGHT)
        if i < 4:
            cv.rect(cx, cy + ch - 2, cw, 2, LIGHT)

    # footer: the date once more, and the sourcing
    draw_text_centered(cv, "All stories reported on Thursday 26 November 2026",
                       W // 2, 988, 2, (60, 58, 52))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas()
    draw_page(cv)
    write_png(os.path.join(out_dir, "entry.png"), cv.px)


if __name__ == "__main__":
    main()
