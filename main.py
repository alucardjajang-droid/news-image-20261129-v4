"""The World Today -- Sunday 29 November 2026.

A single-page broadsheet newspaper image summing up the world's news of
Sunday 29 November 2026 (UTC day). Drawn from scratch in pure Python
(standard library only, no network): a 1024x1024 RGB canvas, a hand-made
5x7 bitmap font, code-drawn scenes and a code-drawn world map, encoded to
PNG with zlib. Deterministic: the same bytes on every run.

Usage:  MAKEFUN_OUTPUT_DIR=out python3 main.py   -> writes out/entry.png
"""

import binascii
import math
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (246, 239, 221)     # warm cream newsprint
PAPER_DK = (238, 228, 199)  # slightly darker cream for panels
INK = (20, 24, 32)          # near-black text
NAVY = (22, 38, 77)         # dark navy: ticker, KPI boxes, map sea
NAVY2 = (27, 47, 94)        # lighter navy for panels
GOLD = (217, 164, 65)       # gold numbers and accents
GOLD_LT = (232, 190, 110)
RED = (179, 38, 30)         # claim badges, map pins, rules
RED_DK = (140, 28, 22)
GREEN = (30, 125, 50)       # confirmed badge
AMBER = (178, 106, 0)       # reported badge
OFFBLUE = (27, 58, 107)     # official badge
WHITE = (255, 255, 255)
CREAM_TX = (246, 239, 221)
GREY = (90, 88, 80)
RULE = (120, 110, 88)
LAND = (230, 211, 163)      # map land
LAND2 = (214, 192, 138)
SKY = (176, 205, 226)       # pale day sky in scenes
NIGHT = (16, 28, 58)        # night sky in scenes
SEA = (38, 88, 138)         # day sea in scenes


class Canvas:
    """An RGB canvas backed by a bytearray, with small drawing helpers."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)
        self.fill_rect(0, 0, w, h, bg)

    def _idx(self, x, y):
        return (y * self.w + x) * 3

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            self.buf[i] = c[0]
            self.buf[i + 1] = c[1]
            self.buf[i + 2] = c[2]

    def fill_rect(self, x, y, w, h, c):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            i = self._idx(x0, yy)
            self.buf[i:i + len(row)] = row

    def rect(self, x, y, w, h, c, t=1):
        self.fill_rect(x, y, w, t, c)
        self.fill_rect(x, y + h - t, w, t, c)
        self.fill_rect(x, y, t, h, c)
        self.fill_rect(x + w - t, y, t, h, c)

    def hline(self, x, y, w, c, t=1):
        self.fill_rect(x, y, w, t, c)

    def vline(self, x, y, h, c, t=1):
        self.fill_rect(x, y, t, h, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            if t <= 1:
                self.px(x0, y0, c)
            else:
                self.fill_rect(x0 - t // 2, y0 - t // 2, t, t, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c, fill=True):
        if r <= 0:
            return
        if fill:
            for yy in range(cy - r, cy + r + 1):
                dx = int((r * r - (yy - cy) * (yy - cy)) ** 0.5)
                self.fill_rect(cx - dx, yy, 2 * dx + 1, 1, c)
        else:
            steps = max(8, int(6.28 * r))
            for i in range(steps):
                a = 6.283185307 * i / steps
                self.px(int(cx + r * math.cos(a)), int(cy + r * math.sin(a)), c)

    def ellipse(self, cx, cy, rx, ry, c):
        if rx <= 0 or ry <= 0:
            return
        for yy in range(cy - ry, cy + ry + 1):
            t = 1.0 - ((yy - cy) / ry) ** 2
            if t < 0:
                continue
            dx = int(rx * t ** 0.5)
            self.fill_rect(cx - dx, yy, 2 * dx + 1, 1, c)

    def poly(self, pts, c):
        """Scanline-fill a polygon given as [(x, y), ...]."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0, y1 = max(0, min(ys)), min(self.h - 1, max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, yy0 = pts[i]
                x1, yy1 = pts[(i + 1) % n]
                if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                    if yy1 != yy0:
                        xs.append(x0 + (y - yy0) * (x1 - x0) / (yy1 - yy0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                xa = int(round(xs[k]))
                xb = int(round(xs[k + 1]))
                if xb >= xa:
                    self.fill_rect(xa, y, xb - xa + 1, 1, c)

    def triangle(self, x0, y0, x1, y1, x2, y2, c):
        self.poly([(x0, y0), (x1, y1), (x2, y2)], c)


# ---------------------------------------------------------------- PNG out
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(cv, path):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.buf[y * cv.w * 3:(y + 1) * cv.w * 3]
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

# ---------------------------------------------------------------- font
# Hand-drawn 5x7 bitmap font, written by hand in this session. Each glyph
# is 7 rows of 5 pixels ('#' on, '.' off), joined into one 35-char string.
_ROWS = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".####", "#....", "#....", "#....", "#....", "#....", ".####"),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": (".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "J": ("..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "a": (".....", ".....", ".###.", "....#", ".####", "#...#", ".####"),
    "b": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "####."),
    "c": (".....", ".....", ".####", "#....", "#....", "#....", ".####"),
    "d": ("....#", "....#", ".####", "#...#", "#...#", "#...#", ".####"),
    "e": (".....", ".....", ".###.", "#...#", "#####", "#....", ".###."),
    "f": ("..##.", ".#...", ".#...", "####.", ".#...", ".#...", ".#..."),
    "g": (".....", ".....", ".####", "#...#", "#...#", ".###.", "...#."),
    "h": ("#....", "#....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "i": (".....", "..#..", ".....", ".##..", "..#..", "..#..", ".###."),
    "j": (".....", "...#.", ".....", "..##.", "...#.", "...#.", "##..."),
    "k": ("#....", "#....", "#..#.", "#.#..", "##...", "#.#..", "#..#."),
    "l": (".##..", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "m": (".....", ".....", "##.#.", "#.#.#", "#.#.#", "#.#.#", "#.#.#"),
    "n": (".....", ".....", "####.", "#...#", "#...#", "#...#", "#...#"),
    "o": (".....", ".....", ".###.", "#...#", "#...#", "#...#", ".###."),
    "p": (".....", ".....", "####.", "#...#", "#...#", "####.", "#...."),
    "q": (".....", ".....", ".####", "#...#", "#...#", ".####", "....#"),
    "r": (".....", ".....", "#.##.", "##..#", "#....", "#....", "#...."),
    "s": (".....", ".....", ".####", "#....", ".###.", "....#", "####."),
    "t": (".#...", ".#...", "####.", ".#...", ".#...", ".#...", "..##."),
    "u": (".....", ".....", "#...#", "#...#", "#...#", "#..##", ".##.#"),
    "v": (".....", ".....", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "w": (".....", ".....", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."),
    "x": (".....", ".....", "#...#", ".#.#.", "..#..", ".#.#.", "#...#"),
    "y": (".....", ".....", "#...#", "#...#", "#...#", ".####", "....#"),
    "z": (".....", ".....", "#####", "...#.", "..#..", ".#...", "#####"),
    "0": (".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    "4": ("...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."),
    "5": ("#####", "#....", "####.", "....#", "....#", "#...#", ".###."),
    "6": (".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."),
    "7": ("#####", "....#", "...#.", "...#.", "..#..", "..#..", "..#.."),
    "8": (".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."),
    "9": (".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."),
    " ": (".....", ".....", ".....", ".....", ".....", ".....", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".....", ".##.."),
    ",": (".....", ".....", ".....", ".....", ".....", ".##..", ".#..."),
    ":": (".....", ".....", ".##..", ".....", ".##..", ".....", "....."),
    ";": (".....", ".....", ".##..", ".....", ".##..", ".#...", "....."),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "?": (".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    '"': (".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."),
    "(": ("...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."),
    ")": (".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."),
    "-": (".....", ".....", ".....", "#####", ".....", ".....", "....."),
    "_": (".....", ".....", ".....", ".....", ".....", ".....", "#####"),
    "/": ("....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."),
    "\\": ("#....", "#....", ".#...", "..#..", "...#.", "....#", "....#"),
    "|": ("..#..", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "@": (".###.", "#...#", "#.###", "#.#.#", "#.###", "#....", ".###."),
    "#": (".#.#.", ".#.#.", "#####", ".#.#.", "#####", ".#.#.", ".#.#."),
    "$": ("..#..", ".####", "#.#.#", ".###.", "..#.#", "####.", "..#.."),
    "%": ("##..#", "##.#.", "...#.", "..#..", ".#...", "#.##.", "#..##"),
    "&": (".##..", "#..#.", "#..#.", ".#...", "#.#.#", "#..#.", ".##.#"),
    "*": (".....", ".#.#.", "..#..", "#####", "..#..", ".#.#.", "....."),
    "+": (".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."),
    "=": (".....", ".....", "#####", ".....", "#####", ".....", "....."),
    "<": ("...#.", "..#..", ".#...", "#....", ".#...", "..#..", "...#."),
    ">": (".#...", "..#..", "...#.", "....#", "...#.", "..#..", ".#..."),
    "[": (".###.", ".#...", ".#...", ".#...", ".#...", ".#...", ".###."),
    "]": (".###.", "...#.", "...#.", "...#.", "...#.", "...#.", ".###."),
    "^": ("..#..", ".#.#.", ".....", ".....", ".....", ".....", "....."),
    "~": (".....", ".....", ".##.#", "#.#.#", ".....", ".....", "....."),
    "`": (".#...", "..#..", ".....", ".....", ".....", ".....", "....."),
    "°": ("..#..", ".#.#.", "..#..", ".....", ".....", ".....", "....."),
    "•": (".....", ".....", "..#..", ".###.", ".###.", "..#..", "....."),
    "·": (".....", ".....", ".....", ".....", ".##..", ".##..", "....."),
    "é": (".#...", "..#..", ".###.", "#...#", "#####", "#....", ".###."),
    "á": (".#...", "..#..", ".###.", "....#", ".####", "#...#", ".####"),
    "í": (".#...", "..#..", ".....", ".##..", "..#..", "..#..", ".###."),
    "ó": (".#...", "..#..", ".###.", "#...#", "#...#", "#...#", ".###."),
    "ú": (".#...", "..#..", "#...#", "#...#", "#...#", "#..##", ".##.#"),
    "ñ": (".##.#", "#.#.#", ".....", "####.", "#...#", "#...#", "#...#"),
}
FONT = {}
for _k, _rows in _ROWS.items():
    assert len(_rows) == 7, _k
    for _r in _rows:
        assert len(_r) == 5, (_k, _r)
    FONT[_k] = "".join(_rows)


def text_w(s, scale=1):
    return len(s) * 6 * scale


def draw_text(cv, x, y, s, scale=1, color=INK):
    """Draw text at (x, y); returns the x just past the last glyph."""
    cx = x
    for ch in s:
        g = FONT.get(ch)
        if g is None:
            g = FONT[" "]
        for r in range(7):
            row = g[r * 5:(r + 1) * 5]
            for c in range(5):
                if row[c] == "#":
                    if scale == 1:
                        cv.px(cx + c, y + r, color)
                    else:
                        cv.fill_rect(cx + c * scale, y + r * scale,
                                     scale, scale, color)
        cx += 6 * scale
    return cx


def draw_text_bold(cv, x, y, s, scale=1, color=INK):
    """Fake-bold: draw twice, offset by one pixel."""
    draw_text(cv, x, y, s, scale, color)
    draw_text(cv, x + 1, y, s, scale, color)
    return x + text_w(s, scale) + 1


def draw_text_center(cv, cx, y, s, scale=1, color=INK, bold=False):
    w = text_w(s, scale)
    x = cx - w // 2
    if bold:
        draw_text_bold(cv, x, y, s, scale, color)
    else:
        draw_text(cv, x, y, s, scale, color)
    return x


def wrap_text(s, max_chars):
    """Greedy word wrap into lines of at most max_chars characters."""
    lines = []
    for para in s.split("\n"):
        words = para.split()
        if not words:
            lines.append("")
            continue
        cur = words[0]
        for w in words[1:]:
            if len(cur) + 1 + len(w) <= max_chars:
                cur += " " + w
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def draw_para(cv, x, y, s, max_chars, scale=1, color=INK, lh=None, max_lines=None):
    """Draw a wrapped paragraph; returns the y just past the last line."""
    if lh is None:
        lh = 7 * scale + 3
    lines = wrap_text(s, max_chars)
    if max_lines is not None:
        lines = lines[:max_lines]
    for ln in lines:
        draw_text(cv, x, y, ln, scale, color)
        y += lh
    return y

# ---------------------------------------------------------------- badges
STATUS = {
    "OFFICIAL": OFFBLUE,
    "CONFIRMED": GREEN,
    "REPORTED": AMBER,
    "CLAIM": RED,
}


def draw_badge(cv, x, y, status, scale=1):
    """Small coloured status badge; returns width used."""
    c = STATUS[status]
    w = len(status) * 6 * scale + 8
    h = 7 * scale + 6
    cv.fill_rect(x, y, w, h, c)
    draw_text(cv, x + 4, y + 3, status, scale, WHITE)
    return w


def draw_chip(cv, x, y, s, color, scale=1):
    """Small coloured text chip; returns width used."""
    w = len(s) * 6 * scale + 8
    h = 7 * scale + 6
    cv.fill_rect(x, y, w, h, color)
    draw_text(cv, x + 4, y + 3, s, scale, WHITE)
    return w


# ---------------------------------------------------------------- scenes
# Every scene draws inside the rectangle (x, y, w, h) only, in pure code:
# shapes, gradients (stacked bands), silhouettes. No external images.


def _stars(cv, x, y, w, h, n, seed=7):
    s = seed
    for _ in range(n):
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        sx = x + s % max(1, w - 4)
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        sy = y + s % max(1, h - 4)
        cv.px(sx, sy, WHITE)
        if s % 3 == 0:
            cv.px(sx + 1, sy, WHITE)


def _sky_bands(cv, x, y, w, h, top, bot):
    """Vertical gradient made of 6 stacked bands."""
    for i in range(6):
        t = i / 5.0
        c = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        cv.fill_rect(x, y + i * h // 6, w, h // 6 + 1, c)


def scene_hemicycle(cv, x, y, w, h):
    """Spanish parliament: rows of seats in a semicircle, podium below."""
    cv.fill_rect(x, y, w, h, (232, 214, 175))
    cv.fill_rect(x, y, w, max(2, h // 8), (150, 110, 70))
    cx, cy = x + w // 2, y + int(h * 0.92)
    cols = [(179, 38, 30), (30, 90, 160), (30, 125, 50),
            (217, 164, 65), (90, 90, 90)]
    sw = max(3, int(w * 0.024))
    sh = max(2, int(h * 0.08))
    for r in range(4):
        rad = int(h * (0.16 + 0.13 * r))
        for k in range(13):
            a = math.pi * (0.08 + 0.84 * k / 12.0)
            sx = int(cx + rad * math.cos(a + math.pi))
            sy = int(cy - rad * math.sin(a))
            cv.fill_rect(sx - sw // 2, sy - sh // 2, sw, sh,
                         cols[(k // 3 + r) % len(cols)])
    pw = max(8, int(w * 0.1))
    ph = max(4, int(h * 0.14))
    cv.fill_rect(cx - pw // 2, cy - ph, pw, ph, (90, 60, 35))
    cv.fill_rect(cx - pw // 4, cy - ph - max(2, h // 14), pw // 2,
                 max(2, h // 14), (217, 164, 65))


def scene_ebola(cv, x, y, w, h):
    """Clinic tents, a red-cross flag, acacia trees, hot sun."""
    _sky_bands(cv, x, y, w, h, (250, 205, 120), (232, 170, 90))
    cv.circle(x + int(w * 0.85), y + int(h * 0.18), max(2, int(h * 0.14)),
              (255, 220, 120))
    gy = y + int(h * 0.78)
    cv.fill_rect(x, gy, w, h - int(h * 0.78), (196, 148, 84))
    for fx in (0.06, 0.56):
        tx = x + int(w * fx)
        tw = int(w * 0.3)
        cv.triangle(tx, gy, tx + tw, gy, tx + tw // 2, y + int(h * 0.42),
                    (250, 244, 224))
        cv.fill_rect(tx + tw // 8, gy - int(h * 0.22), tw * 3 // 4,
                     int(h * 0.22), (250, 244, 224))
        cv.fill_rect(tx + tw // 2 - max(1, w // 100), gy - int(h * 0.12),
                     max(2, w // 50), int(h * 0.12), (120, 60, 40))
    px = x + int(w * 0.44)
    cv.fill_rect(px, y + int(h * 0.1), max(1, w // 120), int(h * 0.3),
                 (90, 60, 35))
    fw, fh = int(w * 0.13), int(h * 0.2)
    cv.fill_rect(px + 1, y + int(h * 0.1), fw, fh, WHITE)
    cw = max(1, fw // 5)
    cv.fill_rect(px + 1 + fw // 2 - cw // 2, y + int(h * 0.1) + fh // 4,
                 cw, fh // 2, RED)
    cv.fill_rect(px + 1 + fw // 4, y + int(h * 0.1) + fh // 2 - cw // 2,
                 fw // 2, cw, RED)
    for ax in (0.02, 0.9):
        tx = x + int(w * ax)
        cv.fill_rect(tx, gy - int(h * 0.2), max(1, w // 120), int(h * 0.2),
                     (110, 70, 35))
        cv.ellipse(tx, gy - int(h * 0.24), max(2, int(w * 0.05)),
                   max(1, int(h * 0.05)), (60, 110, 50))


def scene_tanker(cv, x, y, w, h):
    """Burning supertanker at night in the Strait of Hormuz."""
    _sky_bands(cv, x, y, w, h, NIGHT, (40, 60, 100))
    _stars(cv, x, y, w, h // 2, 12, seed=11)
    cv.circle(x + int(w * 0.85), y + int(h * 0.2), max(2, int(h * 0.12)),
              (240, 230, 200))
    sy = y + int(h * 0.7)
    cv.fill_rect(x, sy, w, h - int(h * 0.7), (10, 22, 48))
    for i in range(3):
        cv.hline(x + int(w * (0.1 + 0.3 * i)), sy + int(h * (0.08 + 0.07 * i)),
                 int(w * 0.14), (60, 110, 170))
    hx = x + int(w * 0.15)
    hw = int(w * 0.7)
    dy = y + int(h * 0.56)
    cv.fill_rect(hx, dy, hw, int(h * 0.14), (60, 40, 34))
    cv.fill_rect(hx, dy - int(h * 0.08), hw, int(h * 0.08), (90, 60, 44))
    cv.fill_rect(hx + int(hw * 0.72), dy - int(h * 0.24),
                 max(3, int(w * 0.05)), int(h * 0.16), (120, 120, 120))
    cv.fill_rect(hx + int(hw * 0.06), dy - int(h * 0.16),
                 max(3, int(w * 0.06)), int(h * 0.08), (200, 200, 200))
    for f, (fo, fw, fh) in enumerate([(0.2, 0.12, 0.26), (0.42, 0.16, 0.34),
                                      (0.62, 0.1, 0.2)]):
        fx = hx + int(hw * fo)
        fwpx = int(hw * fw)
        fhpx = int(h * fh)
        base = dy - int(h * 0.08)
        cv.triangle(fx, base, fx + fwpx // 2, base - fhpx, fx + fwpx, base,
                    (255, 140, 0) if f % 2 == 0 else (255, 200, 40))
        cv.triangle(fx + fwpx // 4, base, fx + fwpx // 2,
                    base - fhpx * 2 // 3, fx + fwpx * 3 // 4, base,
                    (255, 220, 90))
    for s in range(3):
        cv.circle(hx + int(hw * (0.25 + 0.2 * s)),
                  dy - int(h * (0.32 + 0.08 * s)),
                  max(1, int(h * (0.09 - 0.02 * s))), (80, 80, 88))


def scene_drones(cv, x, y, w, h):
    """Night sky over Kyiv: skyline, searchlights, a swarm of drones."""
    _sky_bands(cv, x, y, w, h, (12, 18, 40), (30, 45, 80))
    _stars(cv, x, y, w, h // 2, 16, seed=23)
    cv.circle(x + int(w * 0.12), y + int(h * 0.18), max(2, int(h * 0.1)),
              (245, 240, 210))
    base = y + int(h * 0.82)
    for bx, bw, bh in [(0.0, 0.13, 0.34), (0.15, 0.09, 0.52),
                       (0.26, 0.15, 0.28), (0.43, 0.08, 0.44),
                       (0.53, 0.12, 0.3), (0.67, 0.09, 0.58),
                       (0.78, 0.15, 0.26)]:
        bxpx = x + int(w * bx)
        bwpx = int(w * bw)
        bhpx = int(h * bh)
        cv.fill_rect(bxpx, base - bhpx, bwpx, bhpx + h - int(h * 0.82),
                     (8, 12, 26))
        step = max(4, int(h * 0.14))
        for wy in range(base - bhpx + step, base - 1, step):
            for wx in range(bxpx + 3, bxpx + bwpx - 2,
                            max(4, int(w * 0.04))):
                cv.px(wx, wy, (255, 210, 90))
    for d in range(7):
        dx = x + int(w * (0.08 + 0.13 * d))
        dy = y + int(h * (0.1 + 0.05 * ((d * 2) % 4)))
        dw = max(4, int(w * 0.05))
        cv.fill_rect(dx - dw // 2, dy, dw, max(1, h // 14), (200, 200, 210))
        cv.px(dx - dw // 2 - 1, dy - 1, RED)
        cv.px(dx + dw // 2 + 1, dy - 1, RED)
        cv.px(dx, dy + max(2, h // 12), (255, 220, 90))
    cv.line(x + int(w * 0.15), base, x + int(w * 0.35), y + int(h * 0.08),
            (255, 240, 180))
    cv.line(x + int(w * 0.6), base, x + int(w * 0.75), y + int(h * 0.12),
            (255, 240, 180))


def scene_ballot(cv, x, y, w, h):
    """Ballot box with a paper going in, and a small flag."""
    _sky_bands(cv, x, y, w, h, SKY, (220, 232, 240))
    gy = y + int(h * 0.82)
    cv.fill_rect(x, gy, w, h - int(h * 0.82), (120, 150, 90))
    bx = x + int(w * 0.3)
    bw = int(w * 0.44)
    cv.fill_rect(bx, gy - int(h * 0.36), bw, int(h * 0.36), (30, 90, 160))
    cv.fill_rect(bx - int(w * 0.03), gy - int(h * 0.43), bw + int(w * 0.06),
                 int(h * 0.07), (22, 38, 77))
    cv.fill_rect(bx + bw // 2 - max(1, int(w * 0.06)),
                 gy - int(h * 0.43) + 1, max(2, int(w * 0.12)),
                 max(1, h // 20), INK)
    pw = int(w * 0.1)
    ph = int(h * 0.3)
    cv.fill_rect(bx + bw // 2 - pw // 2, gy - int(h * 0.43) - ph, pw, ph,
                 WHITE)
    cv.fill_rect(bx + bw // 2 - pw // 2, gy - int(h * 0.43) - ph, pw,
                 max(1, h // 16), RED)
    px = x + int(w * 0.06)
    cv.fill_rect(px, y + int(h * 0.12), max(1, w // 120), int(h * 0.45),
                 (90, 60, 35))
    fw, fh = int(w * 0.17), int(h * 0.22)
    cv.fill_rect(px + 1, y + int(h * 0.12), fw, fh, (220, 30, 40))
    cv.fill_rect(px + 1, y + int(h * 0.12), fw, fh // 2, WHITE)


def scene_f1(cv, x, y, w, h):
    """Formula 1 car at speed under floodlights, desert dusk."""
    _sky_bands(cv, x, y, w, h, (60, 40, 70), (230, 130, 60))
    cv.circle(x + int(w * 0.85), y + int(h * 0.22), max(2, int(h * 0.13)),
              (255, 200, 120))
    ty = y + int(h * 0.74)
    cv.fill_rect(x, ty, w, h - int(h * 0.74), (40, 40, 44))
    cv.hline(x, ty, w, WHITE)
    for lx in (0.06, 0.9):
        px = x + int(w * lx)
        cv.fill_rect(px, y + int(h * 0.1), max(1, w // 150), int(h * 0.4),
                     (200, 200, 200))
        cv.circle(px, y + int(h * 0.12), max(2, int(h * 0.07)),
                  (255, 250, 200))
    cx, cy = x + w // 2, y + int(h * 0.62)
    bw = int(w * 0.62)
    cv.fill_rect(cx - bw // 2, cy, bw, max(2, int(h * 0.09)), (200, 30, 40))
    cv.fill_rect(cx - bw // 2, cy - int(h * 0.08), max(3, int(w * 0.07)),
                 max(2, int(h * 0.08)), (200, 30, 40))
    cv.fill_rect(cx + bw // 2 - max(3, int(w * 0.07)), cy - int(h * 0.08),
                 max(3, int(w * 0.07)), max(2, int(h * 0.08)), (200, 30, 40))
    cv.fill_rect(cx - int(w * 0.09), cy - int(h * 0.16), int(w * 0.18),
                 max(2, int(h * 0.1)), (200, 30, 40))
    cv.fill_rect(cx - int(w * 0.03), cy - int(h * 0.22), int(w * 0.06),
                 max(2, int(h * 0.07)), (30, 30, 34))
    for wx in (cx - int(w * 0.17), cx + int(w * 0.17)):
        cv.circle(wx, cy + int(h * 0.09), max(2, int(h * 0.09)), INK)
        cv.circle(wx, cy + int(h * 0.09), max(1, int(h * 0.04)),
                  (180, 180, 190))
    for s in range(4):
        cv.hline(cx - bw // 2 - int(w * (0.04 + 0.03 * s)),
                 cy + int(h * (0.02 + 0.02 * s)), max(2, int(w * 0.05)),
                 (255, 220, 120))


def scene_tennis(cv, x, y, w, h):
    """Indoor tennis court: blue court, net, a ball in flight."""
    cv.fill_rect(x, y, w, h, (60, 110, 160))
    cy0 = y + int(h * 0.12)
    ch = int(h * 0.7)
    cv.fill_rect(x + int(w * 0.04), cy0, int(w * 0.92), ch, (30, 80, 150))
    cv.rect(x + int(w * 0.04), cy0, int(w * 0.92), ch, WHITE, 2)
    cv.hline(x + int(w * 0.04), cy0 + ch // 2, int(w * 0.92), WHITE, 2)
    ny0 = cy0 + ch // 2 - max(2, h // 12)
    cv.fill_rect(x + int(w * 0.04), ny0, int(w * 0.92), max(4, h // 6),
                 (20, 20, 26))
    step = max(4, int(w * 0.03))
    for nx in range(x + int(w * 0.05), x + int(w * 0.95), step):
        cv.vline(nx, ny0, max(4, h // 6), (200, 200, 200))
    cv.circle(x + int(w * 0.82), y + int(h * 0.2), max(2, int(h * 0.07)),
              (200, 230, 60))
    cv.fill_rect(x, y + int(h * 0.82), w, h - int(h * 0.82), (40, 90, 60))


def scene_swiss(cv, x, y, w, h):
    """Swiss cross on red, alpine peaks behind, a ballot slip."""
    _sky_bands(cv, x, y, w, h, SKY, (235, 240, 245))
    by = y + int(h * 0.85)
    cv.triangle(x, by, x + int(w * 0.33), y + int(h * 0.2),
                x + int(w * 0.66), by, (150, 170, 190))
    cv.triangle(x + int(w * 0.33), by, x + int(w * 0.66), y + int(h * 0.08),
                x + w, by, (120, 145, 170))
    cv.fill_rect(x, by, w, h - int(h * 0.85), (90, 130, 80))
    s = min(int(h * 0.5), int(w * 0.3))
    cx, cy = x + w // 2, y + h // 2
    cv.fill_rect(cx - s // 2, cy - s // 2, s, s, RED)
    a = s // 3
    cv.fill_rect(cx - a // 2, cy - s // 2 + s // 6, a, s * 2 // 3, WHITE)
    cv.fill_rect(cx - s // 2 + s // 6, cy - a // 2, s * 2 // 3, a, WHITE)
    cv.fill_rect(x + int(w * 0.05), y + int(h * 0.88), int(w * 0.16),
                 max(2, int(h * 0.08)), WHITE)


def scene_mountain(cv, x, y, w, h):
    """Rugged mountains and a mine mouth, dusk light."""
    _sky_bands(cv, x, y, w, h, (250, 190, 110), (220, 140, 80))
    cv.circle(x + int(w * 0.85), y + int(h * 0.16), max(2, int(h * 0.11)),
              (255, 220, 130))
    by = y + int(h * 0.85)
    cv.triangle(x, by, x + int(w * 0.33), y + int(h * 0.12),
                x + int(w * 0.66), by, (110, 90, 80))
    cv.triangle(x + int(w * 0.33), by, x + int(w * 0.66), y + int(h * 0.24),
                x + w, by, (90, 72, 64))
    cv.triangle(x + int(w * 0.33) - max(2, int(w * 0.03)), y + int(h * 0.16),
                x + int(w * 0.33) + max(2, int(w * 0.03)), y + int(h * 0.16),
                x + int(w * 0.33), y + int(h * 0.26), WHITE)
    cv.fill_rect(x, by, w, h - int(h * 0.85), (70, 58, 50))
    mw = max(6, int(w * 0.16))
    mh = int(h * 0.24)
    cv.fill_rect(x + w // 2 - mw // 2, by - mh, mw, mh, INK)
    cv.fill_rect(x + w // 2 - mw // 2, by - mh, mw, max(1, h // 20),
                 (60, 45, 35))


def scene_huts(cv, x, y, w, h):
    """Round huts under a hot sky, a column of smoke on the horizon."""
    _sky_bands(cv, x, y, w, h, (250, 200, 110), (235, 165, 90))
    cv.circle(x + int(w * 0.12), y + int(h * 0.18), max(2, int(h * 0.11)),
              (255, 220, 120))
    gy = y + int(h * 0.82)
    cv.fill_rect(x, gy, w, h - int(h * 0.82), (190, 140, 80))
    for fx in (0.05, 0.4, 0.75):
        hx = x + int(w * fx)
        hw = int(w * 0.14)
        cv.fill_rect(hx, gy - int(h * 0.24), hw, int(h * 0.24),
                     (200, 170, 120))
        cv.triangle(hx - max(1, int(w * 0.01)), gy - int(h * 0.24),
                    hx + hw // 2, gy - int(h * 0.44),
                    hx + hw + max(1, int(w * 0.01)), gy - int(h * 0.24),
                    (150, 110, 60))
        cv.fill_rect(hx + hw // 2 - max(1, w // 100), gy - int(h * 0.14),
                     max(2, w // 50), int(h * 0.14), (90, 60, 35))
    for s in range(3):
        cv.circle(x + int(w * (0.88 - 0.04 * s)),
                  y + int(h * (0.16 + 0.1 * s)),
                  max(1, int(h * (0.09 - 0.02 * s))), (90, 90, 95))


def scene_rocket(cv, x, y, w, h):
    """A rocket climbing past clouds, flame and smoke below."""
    _sky_bands(cv, x, y, w, h, (40, 80, 140), (160, 200, 235))
    for fx, fy, fr in [(0.08, 0.18, 0.07), (0.2, 0.24, 0.05),
                       (0.78, 0.3, 0.06), (0.68, 0.14, 0.05)]:
        cv.ellipse(x + int(w * fx), y + int(h * fy), max(3, int(w * fr)),
                   max(2, int(h * fr * 0.5)), WHITE)
    cx = x + w // 2
    bw = max(4, int(w * 0.07))
    by0 = y + int(h * 0.2)
    bh = int(h * 0.34)
    cv.fill_rect(cx - bw // 2, by0, bw, bh, WHITE)
    cv.triangle(cx - bw // 2, by0, cx + bw // 2, by0, cx,
                y + int(h * 0.08), RED)
    cv.fill_rect(cx - bw // 2 - max(2, int(w * 0.02)),
                 by0 + bh - int(h * 0.1), max(2, int(w * 0.02)),
                 int(h * 0.1), RED)
    cv.fill_rect(cx + bw // 2, by0 + bh - int(h * 0.1),
                 max(2, int(w * 0.02)), int(h * 0.1), RED)
    fy0 = by0 + bh
    cv.triangle(cx - max(2, bw // 3), fy0, cx + max(2, bw // 3), fy0, cx,
                y + int(h * 0.82), (255, 160, 0))
    cv.triangle(cx - max(1, bw // 6), fy0, cx + max(1, bw // 6), fy0, cx,
                y + int(h * 0.72), (255, 220, 90))
    for s in range(3):
        cv.circle(cx - int(w * (0.1 - 0.07 * s)),
                  y + int(h * (0.84 + 0.03 * s)),
                  max(1, int(h * (0.07 - 0.015 * s))), (225, 225, 230))
    cv.fill_rect(x, y + int(h * 0.92), w, h - int(h * 0.92), (90, 110, 70))


def scene_capsule(cv, x, y, w, h):
    """A crew capsule under a red-and-white parachute, desert below."""
    _sky_bands(cv, x, y, w, h, SKY, (235, 225, 200))
    cv.circle(x + int(w * 0.85), y + int(h * 0.16), max(2, int(h * 0.11)),
              (255, 220, 120))
    cx = x + w // 2
    cw = int(w * 0.34)
    cy0 = y + int(h * 0.08)
    for k in range(7):
        c = RED if k % 2 == 0 else WHITE
        cv.triangle(cx - cw // 2 + k * cw // 7, cy0,
                    cx - cw // 2 + (k + 1) * cw // 7, cy0,
                    cx, cy0 + int(h * 0.22), c)
    cap_y = cy0 + int(h * 0.42)
    cv.line(cx - cw // 2, cy0 + 1, cx - max(2, int(w * 0.04)), cap_y, INK)
    cv.line(cx + cw // 2, cy0 + 1, cx + max(2, int(w * 0.04)), cap_y, INK)
    cv.line(cx, cy0 + 1, cx, cap_y, INK)
    cw2 = max(4, int(w * 0.1))
    ch2 = int(h * 0.16)
    cv.fill_rect(cx - cw2 // 2, cap_y, cw2, ch2, (200, 200, 205))
    cv.fill_rect(cx - cw2 // 2, cap_y, cw2, max(1, h // 20), RED)
    gy = y + int(h * 0.82)
    cv.fill_rect(x, gy, w, h - int(h * 0.82), (205, 165, 110))
    cv.fill_rect(x, gy, w, max(1, h // 20), (170, 130, 80))


def scene_rugby(cv, x, y, w, h):
    """Rugby posts on a green pitch under floodlights."""
    _sky_bands(cv, x, y, w, h, (30, 50, 90), (90, 130, 170))
    gy = y + int(h * 0.6)
    cv.fill_rect(x, gy, w, h - int(h * 0.6), (50, 140, 70))
    for i in range(3):
        cv.fill_rect(x, gy + int(h * (0.1 + 0.12 * i)), w, max(1, h // 30),
                     (70, 160, 90))
    cx = x + w // 2
    pw = max(2, int(w * 0.02))
    cv.fill_rect(cx - int(w * 0.11), y + int(h * 0.14), pw, int(h * 0.5),
                 WHITE)
    cv.fill_rect(cx + int(w * 0.11) - pw, y + int(h * 0.14), pw,
                 int(h * 0.5), WHITE)
    cv.fill_rect(cx - int(w * 0.11), y + int(h * 0.14), int(w * 0.22),
                 max(2, int(h * 0.04)), WHITE)
    cv.ellipse(cx, gy + int(h * 0.2), max(3, int(w * 0.06)),
               max(2, int(h * 0.09)), (180, 130, 70))
    cv.fill_rect(cx - max(3, int(w * 0.06)), gy + int(h * 0.2) - 1,
                 max(6, int(w * 0.12)), max(1, h // 30), (120, 85, 40))


# ---------------------------------------------------------------- world map
# Coarse continent outlines as (lon, lat) points, equirectangular.
CONTINENTS = [
    [(-168, 66), (-165, 60), (-158, 58), (-152, 60), (-140, 60),
     (-135, 57), (-130, 54), (-125, 49), (-124, 42), (-120, 34),
     (-114, 29), (-110, 24), (-105, 20), (-97, 16), (-94, 17),
     (-90, 14), (-86, 12), (-83, 9), (-80, 8), (-77, 8), (-79, 9),
     (-81, 13), (-83, 15), (-87, 16), (-88, 18), (-90, 21), (-91, 19),
     (-94, 18), (-97, 16), (-97, 26), (-93, 30), (-89, 30), (-84, 30),
     (-81, 25), (-80, 32), (-76, 35), (-74, 40), (-70, 42), (-68, 45),
     (-65, 44), (-60, 46), (-55, 47), (-53, 50), (-56, 52), (-60, 55),
     (-64, 58), (-68, 58), (-72, 62), (-78, 62), (-85, 66), (-90, 69),
     (-95, 69), (-110, 68), (-125, 70), (-140, 70), (-155, 71),
     (-165, 68), (-168, 66)],
    [(-45, 60), (-40, 60), (-32, 68), (-22, 70), (-20, 74), (-25, 78),
     (-40, 80), (-58, 76), (-55, 72), (-52, 66), (-45, 60)],
    [(-79, 9), (-77, 4), (-80, -3), (-81, -6), (-77, -12), (-72, -18),
     (-70, -23), (-70, -30), (-72, -37), (-73, -44), (-74, -50),
     (-70, -54), (-66, -55), (-68, -52), (-65, -45), (-62, -41),
     (-58, -35), (-52, -33), (-48, -28), (-41, -23), (-39, -17),
     (-35, -9), (-35, -6), (-40, -3), (-44, -2), (-50, 0), (-53, 4),
     (-58, 6), (-62, 9), (-68, 11), (-72, 12), (-76, 10), (-79, 9)],
    [(-6, 35), (-10, 31), (-15, 27), (-17, 21), (-17, 15), (-16, 12),
     (-13, 8), (-8, 5), (-4, 5), (0, 6), (6, 4), (9, 4), (9, -1),
     (12, -5), (13, -10), (12, -17), (14, -22), (16, -28), (19, -34),
     (26, -34), (32, -29), (35, -24), (40, -16), (40, -11), (42, -4),
     (46, 0), (51, 2), (51, 11), (44, 11), (40, 15), (38, 18),
     (37, 22), (35, 28), (32, 31), (30, 32), (25, 32), (20, 32),
     (15, 33), (10, 34), (5, 37), (0, 36), (-6, 35)],
    [(-10, 36), (-9, 38), (-9, 43), (-2, 44), (-1, 46), (-4, 48),
     (-2, 50), (0, 51), (3, 53), (5, 53), (8, 57), (10, 59), (5, 60),
     (5, 62), (10, 64), (13, 66), (18, 69), (25, 71), (30, 70),
     (35, 68), (40, 68), (45, 68), (55, 69), (65, 69), (70, 72),
     (75, 73), (80, 73), (85, 74), (95, 76), (105, 77), (110, 74),
     (115, 73), (125, 72), (135, 72), (145, 72), (155, 70), (160, 66),
     (170, 66), (178, 65), (178, 62), (170, 60), (162, 56), (158, 52),
     (150, 59), (142, 55), (140, 50), (140, 45), (135, 43), (130, 42),
     (127, 40), (126, 38), (122, 38), (120, 32), (118, 25), (110, 20),
     (108, 18), (105, 10), (103, 8), (100, 8), (98, 10), (97, 16),
     (94, 17), (92, 21), (90, 22), (86, 20), (82, 17), (80, 13),
     (77, 8), (75, 12), (72, 20), (68, 22), (66, 25), (62, 25),
     (58, 25), (56, 26), (52, 28), (50, 29), (48, 30), (44, 29),
     (40, 28), (38, 24), (35, 29), (34, 31), (33, 36), (30, 36),
     (27, 37), (26, 38), (23, 36), (22, 37), (19, 40), (18, 42),
     (15, 44), (12, 44), (8, 44), (3, 43), (0, 40), (-2, 37),
     (-6, 36), (-9, 37), (-10, 36)],
    [(113, -22), (114, -30), (115, -35), (118, -35), (124, -33),
     (129, -32), (132, -32), (135, -35), (138, -35), (140, -38),
     (145, -38), (150, -37), (153, -32), (153, -27), (150, -23),
     (146, -19), (142, -15), (142, -11), (137, -12), (135, -12),
     (132, -11), (130, -13), (126, -14), (122, -17), (118, -20),
     (113, -22)],
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53),
     (1, 51), (-2, 50), (-5, 50)],
    [(130, 31), (132, 33), (135, 34), (137, 35), (139, 35), (140, 38),
     (141, 41), (142, 44), (143, 42), (140, 40), (137, 37), (134, 35),
     (131, 33), (130, 31)],
    [(167, -45), (168, -44), (170, -42), (173, -41), (175, -38),
     (177, -38), (178, -37), (175, -36), (173, -35), (171, -37),
     (168, -40), (166, -44), (167, -45)],
    [(44, -16), (47, -15), (50, -16), (49, -20), (47, -24), (45, -25),
     (44, -22), (43, -18), (44, -16)],
    [(95, 5), (98, 3), (101, 0), (104, -3), (106, -6), (103, -4),
     (100, 0), (97, 3), (95, 5)],
    [(109, 1), (111, 3), (113, 4), (117, 6), (119, 1), (117, -2),
     (114, -3), (110, -3), (109, 1)],
    [(131, -1), (136, -2), (141, -3), (146, -6), (150, -8), (147, -9),
     (142, -8), (137, -7), (132, -4), (131, -1)],
    [(105, -6), (110, -7), (114, -7), (114, -8), (108, -8), (105, -6)],
]


def lonlat_to_xy(lon, lat, mx, my, mw, mh):
    # Cropped band: lon -170..190, lat -56..84 (the inhabited world).
    return (mx + int((lon + 170.0) / 360.0 * mw),
            my + int((84.0 - lat) / 140.0 * mh))


def draw_map(cv, mx, my, mw, mh, pins):
    """Navy sea, cream land, numbered red pins. pins: [(lon, lat), ...]."""
    cv.fill_rect(mx, my, mw, mh, NAVY)
    for poly in CONTINENTS:
        pts = [lonlat_to_xy(lon, lat, mx, my, mw, mh) for lon, lat in poly]
        cv.poly(pts, LAND)
    cv.rect(mx, my, mw, mh, INK, 2)
    for i, (lon, lat) in enumerate(pins, start=1):
        px, py = lonlat_to_xy(lon, lat, mx, my, mw, mh)
        cv.circle(px, py, 8, RED)
        cv.circle(px, py, 8, WHITE, fill=False)
        draw_text_center(cv, px, py - 3, str(i), 1, WHITE)

# ---------------------------------------------------------------- data
# Every story below is a Sunday 29 November 2026 (UTC day) event, verified
# by web search in this session. Sources are named per story.
# Status: OFFICIAL = from an official body; CONFIRMED = confirmed by
# multiple outlets; REPORTED = reported, single-source; CLAIM = a party's
# claim, not independently verified.

HEROES = [
    dict(
        n=1, status="OFFICIAL", scene=scene_ebola, place="KINSHASA",
        topic="HEALTH", lon=15.3, lat=-4.3,
        head="EBOLA DEATHS PASS 6,000",
        body=("DR Congo's health ministry confirms 6,025 deaths and "
              "12,254 cases in the world's deadliest Ebola outbreak on "
              "record, spread across eight provinces."),
        why=("The toll keeps climbing while vaccines reach only a "
             "fraction of contacts."),
        src="DR Congo health ministry; Reuters",
    ),
    dict(
        n=2, status="OFFICIAL", scene=scene_hemicycle, place="MADRID",
        topic="ELECTION", lon=-3.7, lat=40.4,
        head="SPAIN'S RIGHT WINS A MAJORITY",
        body=("The People's Party takes about 134 seats and Vox 52, "
              "giving the right 186 of 350 seats, ten above a majority, "
              "as Pedro Sanchez concedes defeat."),
        why=("A PP-Vox government can govern alone; turnout near 80% was "
             "the highest in 40 years."),
        src="RTVE; Reuters",
    ),
    dict(
        n=3, status="REPORTED", scene=scene_drones, place="KYIV",
        topic="WAR", lon=30.5, lat=50.45,
        head="ZELENSKY OFFERS A FRONT-LINE TRUCE",
        body=("Kyiv is ready to stop the fighting where the front line "
              "stands, the president says, as 162 Russian drones strike "
              "overnight and 141 are shot down."),
        why=("The clearest opening for a ceasefire in months, but Moscow "
             "has not answered."),
        src="Reuters; Kyiv Independent",
    ),
]

SMALL = [
    dict(
        n=4, status="CLAIM", scene=scene_tanker, place="HORMUZ",
        topic="ENERGY", lon=56.5, lat=26.5,
        head="MINES HIT THREE TANKERS IN HORMUZ",
        body=("Iran says mines hit three tankers in Hormuz, one a "
              "supertanker with over 2m barrels."),
        src="Reuters; US Central Command",
    ),
    dict(
        n=5, status="CONFIRMED", scene=scene_ballot, place="TAIPEI",
        topic="ELECTION", lon=121.56, lat=25.03,
        head="TAIWAN: KMT HOLDS 11 OF 22 COUNTIES",
        body=("KMT 11 of 22, DPP 10, one independent; Chiang keeps "
              "Taipei with 53.7%."),
        src="Taiwan CEC; Focus Taiwan",
    ),
    dict(
        n=6, status="CONFIRMED", scene=scene_f1, place="LUSAIL",
        topic="MOTORSPORT", lon=51.45, lat=25.48,
        head="ANTONELLI WINS IN QATAR",
        body=("Antonelli wins in Qatar, his 10th of 2026; Russell 2nd, "
              "Piastri 3rd, Verstappen 4th."),
        src="Formula 1; Reuters",
    ),
    dict(
        n=7, status="CONFIRMED", scene=scene_tennis, place="BOLOGNA",
        topic="TENNIS", lon=11.34, lat=44.49,
        head="ITALY LIFT DAVIS CUP AGAIN",
        body=("Italy beat Spain 2-1, taking the doubles 6-2, 7-5 for a "
              "fourth straight Davis Cup."),
        src="ITF; Reuters",
    ),
    dict(
        n=8, status="OFFICIAL", scene=scene_swiss, place="BERN",
        topic="VOTE", lon=7.44, lat=46.95,
        head="SWISS BACK ARMS EXPORTS IN VOTE",
        body=("Voters back easing arms exports by 54.3%, approve "
              "firework curbs and reject a VAT rise."),
        src="Swiss Federal Chancellery",
    ),
    dict(
        n=9, status="REPORTED", scene=scene_mountain, place="KOHLU",
        topic="DISASTER", lon=69.4, lat=29.9,
        head="BLAST KILLS 11 COAL MINERS",
        body=("Eleven miners die in a gas explosion at a coal mine in "
              "Kohlu, Balochistan, officials say."),
        src="Reuters; AP",
    ),
    dict(
        n=10, status="REPORTED", scene=scene_huts, place="W. KORDOFAN",
        topic="WAR", lon=28.5, lat=12.0,
        head="DRONE STRIKES KILL 14 IN SUDAN",
        body=("Fourteen killed in drone strikes in West Kordofan, the "
              "latest blow in Sudan's war."),
        src="Reuters; Sudan Tribune",
    ),
    dict(
        n=11, status="CONFIRMED", scene=scene_rocket,
        place="CAPE CANAVERAL", topic="SPACE", lon=-80.5, lat=28.4,
        head="CYGNUS XL LIFTS OFF FOR THE ISS",
        body=("Falcon 9 launches Cygnus XL at 15:47 UTC with about five "
              "tonnes of supplies."),
        src="NASA; SpaceX",
    ),
    dict(
        n=12, status="CONFIRMED", scene=scene_capsule,
        place="INNER MONGOLIA", topic="SPACE", lon=100.3, lat=41.9,
        head="SHENZHOU-23 BRINGS HOME A FIRST",
        body=("Shenzhou-23 lands at 21:21 UTC, bringing Pakistan's "
              "first astronaut home from Tiangong."),
        src="Xinhua; CMSA",
    ),
    dict(
        n=13, status="CONFIRMED", scene=scene_rugby, place="TWICKENHAM",
        topic="RUGBY", lon=-0.34, lat=51.46,
        head="FRANCE EDGE SOUTH AFRICA 40-34",
        body=("France beat the world champions 40-34 in a seven-try "
              "thriller at Twickenham."),
        src="Reuters; FFR",
    ),
]

# (one-line story, source) -- all Sunday 29 November 2026.
ALSO = [
    ("Sanchez concedes as PP, Vox pass 176", "RTVE"),
    ("Gaza stabilisation force takes shape", "Reuters"),
    ("UN condemns killing of two MSF staff in Gaza", "UN"),
    ("Riyadh intercepts three Houthi missiles", "SPA"),
    ("Houthis claim a strike on Jeddah", "Reuters"),
    ("Pakistan sends troops for Saudi defence", "ISPR"),
    ("Netanyahu and Eisenkot reach no deal", "Haaretz"),
    ("Rial hits 3 million per dollar", "Reuters"),
    ("Khamenei orders intelligence overhaul", "Reuters"),
    ("OPEC+ freezes 2027 quotas to June 2027", "Reuters"),
    ("Piura floods kill 34, record 143 mm", "SENAMHI"),
    ("Java landslide kills 5, two still missing", "BNPB"),
    ("Kamchatka M6.7 shakes 260,000", "USGS"),
    ("Okinawa M5.0 quake, no tsunami warning", "JMA"),
    ("Talaud M5.4 quake strikes off North Maluku", "USGS"),
    ("Long March-6C launches four satellites", "Xinhua"),
    ("Arsenal 2-2 Man City, late pen row", "PL"),
    ("Everton 1-1 Liverpool in the derby", "PL"),
    ("Maddison double sinks ten-man Sunderland", "PL"),
    ("Newcastle edge Brighton 1-0 from the spot", "PL"),
    ("Bournemouth make it 11 wins in a row", "PL"),
    ("Fernandez wins the Valencia MotoGP finale", "MotoGP"),
    ("Sindarov leads Gukesh 3-2 in chess", "FIDE"),
    ("NZ lead India by 243 in Christchurch", "NZC"),
    ("England clinch the T20 series 3-1 in Sydney", "ECB"),
    ("Tirana protests, day two: 12 more hurt", "Reuters"),
    ("Thousands rally for the EU in Tbilisi", "RFE/RL"),
    ("Kristersson wins 36-23 backing to govern", "SVT"),
    ("Pope Leo opens Advent at the Vatican", "Vatican"),
    ("Ecuador votes for 5,749 local posts", "CNE"),
    ("Jharkhand pilgrim crash kills 13", "ANI"),
    ("UK benefit sites go down after a hack", "BBC"),
    ("Hunger Games tops box office, $83.5m", "Comscore"),
    ("Shanghai +3.73%, Brent $90.84", "Reuters"),
    ("Southland wetland fire draws 10 helicopters", "FENZ"),
    ("Kharkiv strikes injure 14", "Kyiv Independent"),
    ("Eight states back Palestine vote", "Reuters"),
    ("Kazakhstan holds a snap local vote", "Qazinform"),
]

KPIS = [
    ("6,025", "EBOLA DEATHS"),
    ("186", "OF 350 SPAIN SEATS"),
    ("162", "DRONES IN NIGHT BARRAGE"),
    ("54.3%", "SWISS YES VOTE"),
    ("11", "COAL MINERS KILLED"),
    ("2-1", "ITALY DAVIS CUP"),
]

REGIONS = [
    ("EUROPE", 18), ("MIDDLE EAST", 11), ("EAST ASIA", 5),
    ("OCEANIA", 3), ("SOUTH ASIA", 3), ("SE ASIA", 2), ("AFRICA", 2),
    ("N AMERICA", 2), ("LATIN AM", 2), ("WORLD", 1), ("CAUCASUS", 1),
    ("CENTRAL ASIA", 1),
]

# (UTC time, label) for the 00-24 axis.
TIMELINE = [
    ("00:30", "TAIWAN FINAL COUNT"),
    ("01:15", "KAMCHATKA M6.7"),
    ("03:53", "LONG MARCH-6C"),
    ("08:00", "SPAIN POLLS OPEN"),
    ("11:00", "SWISS POLLS CLOSE"),
    ("15:47", "CYGNUS LIFTS OFF"),
    ("19:00", "SPAIN POLLS CLOSE"),
    ("21:21", "SHENZHOU-23 LANDS"),
    ("23:26", "SANCHEZ CONCEDES"),
]

# (pin number, name) in the same order as the map pins.
MAP_LEGEND = [
    "Kinshasa", "Madrid", "Kyiv", "Hormuz", "Taipei", "Lusail",
    "Bologna", "Bern", "Kohlu", "W. Kordofan", "Cape Canaveral",
    "Inner Mongolia", "Twickenham",
]

LEFT_OUT = [
    "LA M5.0 quake -- Saturday 28 Nov",
    "WHO measles report -- Friday 27 Nov",
    "Real Madrid 1-2 Alaves -- Saturday 28 Nov",
    "Macy's 100th parade -- Saturday 28 Nov",
    "Palmeiras Libertadores final -- Saturday 28 Nov",
    "Man Utd 0-4 Brentford -- Saturday 28 Nov",
    "Beach Boys' Mike Love died -- Saturday 28 Nov",
    "Pemex refining record announced -- Saturday 28 Nov",
    "Duterte ICC trial opens -- Monday 30 Nov, not yet",
    "Cygnus docks -- Tuesday 1 Dec, not yet",
]

# ---------------------------------------------------------------- layout
MARGIN = 16
CW = W - 2 * MARGIN  # 992


def section_head(cv, x, y, title, color=RED):
    draw_text_bold(cv, x, y, title, 1, color)
    cv.hline(x, y + 10, CW, color, 2)
    return y + 12


def draw_hero(cv, x, y, w, h, hero):
    cv.fill_rect(x, y, w, h, (250, 247, 238))
    cv.rect(x, y, w, h, INK, 1)
    hero["scene"](cv, x + 1, y + 1, w - 2, 72)
    by = y + 73
    cv.fill_rect(x + 1, by, w - 2, 16, STATUS[hero["status"]])
    draw_text_bold(cv, x + 8, by + 4,
                   "%d · %s - %s · %s" % (hero["n"], hero["place"],
                                          hero["topic"], hero["status"]),
                   1, WHITE)
    hy = y + 95
    hl = wrap_text(hero["head"], 26)
    for ln in hl[:2]:
        draw_text_bold(cv, x + 8, hy, ln, 2, INK)
        hy += 16
    byy = y + 128
    byy = draw_para(cv, x + 8, byy, hero["body"], 51, 1, INK, 9, 3)
    wy = y + 157
    draw_para(cv, x + 8, wy, "WHY IT MATTERS: " + hero["why"], 51, 1,
              INK, 9, 2)
    draw_text(cv, x + 8, y + h - 11, "Sources: " + hero["src"], 1, GREY)


def draw_small(cv, x, y, w, h, card):
    cv.fill_rect(x, y, w, h, (250, 247, 238))
    cv.rect(x, y, w, h, INK, 1)
    card["scene"](cv, x + 1, y + 1, w - 2, 26)
    my = y + 30
    draw_text_bold(cv, x + 6, my, "%d %s" % (card["n"], card["place"]), 1,
                   INK)
    bw = len(card["status"]) * 6 + 8
    draw_badge(cv, x + w - 6 - bw, my - 3, card["status"], 1)
    hy = y + 42
    for ln in wrap_text(card["head"], 30)[:2]:
        draw_text_bold(cv, x + 6, hy, ln, 1, INK)
        hy += 10
    draw_para(cv, x + 6, y + 64, card["body"], 30, 1, INK, 9, 3)
    draw_text(cv, x + 6, y + h - 9, card["src"], 1, GREY)


def draw_timeline(cv, x, y, w):
    """00-24 UTC axis with red dots; times above, labels below in 2 rows."""
    ax0, ax1 = x + 4, x + w - 4
    ay = y + 14

    def tx(t):
        hh, mm = int(t[:2]), int(t[3:5])
        return ax0 + int((hh * 60 + mm) / 1440.0 * (ax1 - ax0))

    cv.hline(ax0, ay, ax1 - ax0, INK, 2)
    for hh in range(0, 25, 4):
        hx = ax0 + int(hh / 24.0 * (ax1 - ax0))
        cv.vline(hx, ay - 3, 7, INK, 1)
        draw_text(cv, hx - 6, ay + 5, "%02d" % hh, 1, GREY)
    for i, (t, label) in enumerate(TIMELINE):
        dx = tx(t)
        cv.circle(dx, ay, 4, RED)
        if i > 0 and dx - tx(TIMELINE[i - 1][0]) < 34:
            draw_text_bold(cv, dx + 6, y + 2, t, 1, RED)
        else:
            draw_text_bold(cv, dx - 15, y + 2, t, 1, RED)
        ly = ay + 14 if i % 2 == 0 else ay + 25
        lx = dx - text_w(label, 1) // 2
        lx = max(x, min(lx, x + w - text_w(label, 1)))
        draw_text(cv, lx, ly, label, 1, INK)
    return y + 48


def draw_region_bar(cv, x, y, w):
    cols = [(22, 38, 77), (179, 38, 30), (217, 164, 65), (30, 125, 50),
            (27, 58, 107), (178, 106, 0), (90, 90, 90), (120, 60, 140),
            (38, 88, 138), (150, 110, 70), (60, 110, 160), (140, 28, 22)]
    total = sum(c for _, c in REGIONS)
    cx = x
    for i, (name, cnt) in enumerate(REGIONS):
        sw = int(w * cnt / total)
        cv.fill_rect(cx, y, sw, 12, cols[i % len(cols)])
        label = "%s %d" % (name, cnt)
        if sw >= len(label) * 6 + 8:
            draw_text(cv, cx + 4, y + 3, label, 1, WHITE)
        cx += sw
    cv.rect(x, y, w, 12, INK, 1)
    legend = " · ".join("%s %d" % (n, c) for n, c in REGIONS)
    draw_text_center(cv, x + w // 2, y + 16, legend, 1, GREY)
    return y + 24


def build():
    cv = Canvas(W, H, PAPER)
    y = 8
    # --- top count strip
    draw_text_center(cv, W // 2, y,
                     "51 DATED STORIES · 12 REGIONS · 13 DRAWN SCENES",
                     1, GREY)
    y += 10
    # --- masthead
    draw_text_center(cv, W // 2, y, "THE WORLD TODAY", 5, INK, bold=True)
    y += 37
    cv.hline(MARGIN, y, CW, INK, 2)
    cv.hline(MARGIN, y + 3, CW, INK, 1)
    y += 8
    draw_text_center(cv, W // 2, y,
                     "SUNDAY 29 NOVEMBER 2026  ·  ALL TIMES UTC",
                     1, INK, bold=True)
    y += 12
    # --- dark ticker
    cv.fill_rect(MARGIN, y, CW, 20, NAVY)
    draw_text_center(cv, W // 2, y + 6,
                     "EBOLA DEATHS PASS 6,000   ·   "
                     "SPAIN'S RIGHT WINS A MAJORITY   ·   "
                     "ZELENSKY OFFERS A FRONT-LINE TRUCE",
                     1, GOLD_LT)
    y += 24
    # --- KPI strip: dark navy boxes, huge gold numbers
    bw = 160
    gap = 6
    kx = MARGIN + (CW - (6 * bw + 5 * gap)) // 2
    for num, label in KPIS:
        cv.fill_rect(kx, y, bw, 46, NAVY)
        cv.fill_rect(kx, y, bw, 3, GOLD)
        draw_text_center(cv, kx + bw // 2, y + 7, num, 3, GOLD, bold=True)
        draw_text_center(cv, kx + bw // 2, y + 33, label, 1, WHITE)
        kx += bw + gap
    y += 50
    # --- region bar
    y = draw_region_bar(cv, MARGIN, y, CW)
    y += 4
    # --- timeline
    y = section_head(cv, MARGIN, y, "SUNDAY IN UTC")
    y = draw_timeline(cv, MARGIN, y, CW)
    y += 4
    # --- hero cards
    hw = (CW - 2 * 8) // 3
    for i, hero in enumerate(HEROES):
        draw_hero(cv, MARGIN + i * (hw + 8), y, hw, 186, hero)
    y += 190
    # --- small cards, 2 rows x 5
    sw = (CW - 4 * 8) // 5
    for i, card in enumerate(SMALL):
        r, c = divmod(i, 5)
        draw_small(cv, MARGIN + c * (sw + 8), y + r * 106, sw, 100, card)
    y += 2 * 106 + 4
    # --- map + legend
    y = section_head(cv, MARGIN, y, "WHERE IT HAPPENED")
    map_x, map_y, map_w, map_h = MARGIN, y, 440, 145
    pins = [(h["lon"], h["lat"]) for h in HEROES] + \
           [(c["lon"], c["lat"]) for c in SMALL]
    draw_map(cv, map_x, map_y, map_w, map_h, pins)
    lx = map_x + map_w + 16
    for i, name in enumerate(MAP_LEGEND):
        col = 0 if i < 7 else 1
        row = i if i < 7 else i - 7
        tx = lx + col * 260
        ty = map_y + 6 + row * 20
        cv.circle(tx + 7, ty + 3, 8, RED)
        draw_text_center(cv, tx + 7, ty, str(i + 1), 1, WHITE)
        draw_text(cv, tx + 20, ty, name, 1, INK)
    y = map_y + map_h + 4
    # --- ALSO list, 2 columns
    y = section_head(cv, MARGIN, y, "ALSO ON SUNDAY 29 NOVEMBER")
    col_w = (CW - 2 * 16) // 3
    for i, (txt, src) in enumerate(ALSO):
        col = i // 13
        row = i % 13
        ax = MARGIN + col * (col_w + 16)
        ay = y + row * 9
        draw_text(cv, ax, ay,
                  "%d. %s (%s)" % (14 + i, txt, src), 1, INK)
    y += 13 * 9 + 4
    # --- DATE CHECK box
    cv.rect(MARGIN, y, CW, 62, RED, 2)
    draw_text_bold(cv, MARGIN + 8, y + 5,
                   "DATE CHECK: WHAT WE LEFT OUT - AND WHY", 1, RED)
    for i, item in enumerate(LEFT_OUT):
        col = 0 if i < 5 else 1
        row = i if i < 5 else i - 5
        ax = MARGIN + 8 + col * (col_w + 16)
        ay = y + 20 + row * 9
        draw_text(cv, ax, ay, "• " + item, 1, INK)
    y += 66
    # --- footer: status legend
    draw_text_center(
        cv, W // 2, y,
        "OFFICIAL = official body  ·  CONFIRMED = multiple outlets  ·  "
        "REPORTED = single source  ·  CLAIM = party claim",
        1, GREY)
    y += 10
    return cv, y


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if not out_dir:
        out_dir = "/output" if os.path.isdir("/output") else "."
    os.makedirs(out_dir, exist_ok=True)
    cv, end_y = build()
    path = os.path.join(out_dir, "entry.png")
    size = write_png(cv, path)
    total = len(HEROES) + len(SMALL) + len(ALSO)
    print("wrote %s (%d bytes), content ends at y=%d of %d, "
          "stories=%d (heroes %d + cards %d + also %d), regions=%d"
          % (path, size, end_y, H, total, len(HEROES), len(SMALL),
             len(ALSO), len(REGIONS)))


if __name__ == "__main__":
    main()
