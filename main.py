#!/usr/bin/env python3
"""The Cutest Kitten -- a tiny ginger kitten in a basket, drawn from code.

Entry for the make.fun "Cutest Kitten Picture Showdown" bounty
(u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115).

The scene: a small ginger tabby kitten with big amber eyes peeks out of
a woven basket, front paws draped over the rim, a coral yarn ball at its
side and a little butterfly drifting above -- warm morning light, soft
cream background, nothing crowded, the kitten filling the frame so the
cuteness lands in the first second.

Pure Python 3 standard library. No fonts on disk, no image files, no
network. The program draws the whole picture from code -- a small vector
canvas with supersampling, then a hand-rolled PNG encoder -- and writes
one PNG to /output/entry.png (or $MAKEFUN_OUTPUT_DIR when set).

Running it twice writes byte-identical output; the program checks its
own output against a pinned SHA-256 and byte count before it reports
success.

Usage: mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
"""

import hashlib
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024
SS = 2                      # supersampling factor
BW = W * SS
BH = H * SS

# Pinned self-check: filled in after the first run, then verified on
# every run before the program prints success.
PIN_SHA = "40c1c6e64d7bc6ca1737964f00141b588f751a02ee425787aee53bcd550c58b7"
PIN_BYTES = 37871

# ---------------------------------------------------------------- palette

CREAM_TOP = (255, 246, 232)
CREAM_BOT = (255, 222, 172)
GLOW = (255, 240, 196)
GINGER = (242, 166, 90)
GINGER_DARK = (201, 122, 30)
GINGER_LIGHT = (255, 205, 140)
FUR_CREAM = (255, 232, 194)
PINK = (242, 160, 160)
PINK_DARK = (232, 126, 126)
BASKET = (169, 116, 63)
BASKET_DARK = (143, 94, 46)
BASKET_DEEP = (122, 78, 36)
RIM = (192, 138, 78)
RIM_LIGHT = (217, 168, 106)
OPENING = (112, 72, 38)
YARN = (228, 87, 74)
YARN_DARK = (199, 67, 56)
INK = (90, 58, 30)
WHITE = (255, 255, 255)
AMBER = (180, 100, 26)


# ---------------------------------------------------------------- canvas

class Canvas:
    """An RGB buffer drawn at SSx resolution, downsampled to W x H."""

    def __init__(self):
        self.buf = bytearray(BW * BH * 3)

    def _row(self, y):
        return y * BW * 3

    def fill_span(self, y, x0, x1, color):
        """Opaque horizontal span on one buffer row."""
        if y < 0 or y >= BH or x1 <= x0:
            return
        x0 = max(0, x0)
        x1 = min(BW, x1)
        if x1 <= x0:
            return
        base = self._row(y) + x0 * 3
        n = x1 - x0
        self.buf[base:base + n * 3] = bytes(color) * n

    def blend_span(self, y, x0, x1, color, alpha):
        """Horizontal span blended over the buffer with a fixed alpha."""
        if y < 0 or y >= BH or x1 <= x0 or alpha <= 0.0:
            return
        if alpha >= 1.0:
            self.fill_span(y, x0, x1, color)
            return
        x0 = max(0, x0)
        x1 = min(BW, x1)
        a = int(alpha * 255)
        inv = 255 - a
        buf = self.buf
        r, g, b = color
        base = self._row(y)
        for x in range(x0, x1):
            i = base + x * 3
            buf[i] = (r * a + buf[i] * inv) >> 8
            buf[i + 1] = (g * a + buf[i + 1] * inv) >> 8
            buf[i + 2] = (b * a + buf[i + 2] * inv) >> 8

    def fill_circle(self, cx, cy, r, color, alpha=1.0):
        """Filled circle; cx, cy, r in 1024-space, scaled by SS."""
        cx *= SS
        cy *= SS
        r *= SS
        r2 = r * r
        y0 = max(0, int(cy - r))
        y1 = min(BH - 1, int(cy + r) + 1)
        for y in range(y0, y1 + 1):
            dy = y - cy
            dx = int(math.sqrt(max(0.0, r2 - dy * dy)))
            self.blend_span(y, int(cx - dx), int(cx + dx) + 1, color, alpha)

    def fill_ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        cx *= SS
        cy *= SS
        rx *= SS
        ry *= SS
        y0 = max(0, int(cy - ry))
        y1 = min(BH - 1, int(cy + ry) + 1)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            dx = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
            self.blend_span(y, int(cx - dx), int(cx + dx) + 1, color, alpha)

    def fill_poly(self, pts, color, alpha=1.0):
        """Scanline polygon fill; pts in 1024-space."""
        pts = [(x * SS, y * SS) for (x, y) in pts]
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(BH - 1, int(max(ys)) + 1)
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.blend_span(y, int(xs[k]), int(xs[k + 1]) + 1,
                                color, alpha)

    def disc(self, cx, cy, r, color, alpha=1.0):
        """Small filled disc used for dots and thick-line caps."""
        self.fill_circle(cx, cy, r, color, alpha)

    def thick_line(self, x1, y1, x2, y2, width, color, alpha=1.0):
        """Line with round caps, drawn as discs along the segment."""
        length = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(length / max(1.0, width * 0.45)))
        for i in range(steps + 1):
            t = i / steps
            self.disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                      width / 2.0, color, alpha)

    def polyline(self, pts, width, color, alpha=1.0):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i][0], pts[i][1], pts[i + 1][0],
                            pts[i + 1][1], width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        """Elliptical arc from angle a0 to a1 (radians)."""
        steps = max(4, int(abs(a1 - a0) * max(rx, ry) / 6))
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=1.0):
        """Cubic bezier as a thick polyline."""
        pts = []
        for i in range(41):
            t = i / 40.0
            mt = 1.0 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        self.polyline(pts, width, color, alpha)

    def vertical_gradient(self, top, bottom):
        for y in range(BH):
            t = y / (BH - 1)
            c = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                      for i in range(3))
            self.fill_span(y, 0, BW, c)

    def radial_glow(self, cx, cy, radius, color, peak_alpha):
        """Soft radial glow; cx, cy, radius in 1024-space."""
        cx *= SS
        cy *= SS
        radius *= SS
        y0 = max(0, int(cy - radius))
        y1 = min(BH - 1, int(cy + radius) + 1)
        buf = self.buf
        r, g, b = color
        for y in range(y0, y1 + 1):
            dy = y - cy
            dx = int(math.sqrt(max(0.0, radius * radius - dy * dy)))
            x0 = max(0, int(cx - dx))
            x1 = min(BW, int(cx + dx) + 1)
            base = y * BW * 3
            for x in range(x0, x1):
                d = math.sqrt((x - cx) ** 2 + dy * dy) / radius
                a = int(peak_alpha * 255 * (1.0 - d) * (1.0 - d))
                if a <= 0:
                    continue
                inv = 255 - a
                i = base + x * 3
                buf[i] = (r * a + buf[i] * inv) >> 8
                buf[i + 1] = (g * a + buf[i + 1] * inv) >> 8
                buf[i + 2] = (b * a + buf[i + 2] * inv) >> 8

    def downsample(self):
        """2x2 box average down to W x H, returned as raw RGB rows."""
        out = bytearray(W * H * 3)
        src = self.buf
        for y in range(H):
            y2 = y * SS
            for x in range(W):
                x2 = x * SS
                acc = [0, 0, 0]
                for dy in range(SS):
                    base = (y2 + dy) * BW * 3 + x2 * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        acc[0] += src[i]
                        acc[1] += src[i + 1]
                        acc[2] += src[i + 2]
                o = (y * W + x) * 3
                n = SS * SS
                out[o] = acc[0] // n
                out[o + 1] = acc[1] // n
                out[o + 2] = acc[2] // n
        return out


# ---------------------------------------------------------------- picture

def body_half_width(y):
    """Basket body half-width at height y (1024-space)."""
    return 240.0 - (y - 650.0) * (62.0 / 250.0)


def draw(c):
    # --- warm morning background -------------------------------------
    c.vertical_gradient(CREAM_TOP, CREAM_BOT)
    c.radial_glow(330, 210, 430, GLOW, 0.55)

    # soft bokeh, fixed positions
    for (x, y, r, a) in [(180, 180, 46, 0.10), (860, 160, 34, 0.10),
                         (920, 420, 52, 0.08), (120, 620, 40, 0.08),
                         (880, 700, 30, 0.08), (300, 120, 26, 0.10)]:
        c.fill_circle(x, y, r, WHITE, a)

    # rug shadow under the basket
    c.fill_ellipse(512, 872, 320, 52, (214, 164, 110), 0.30)
    c.fill_ellipse(512, 862, 292, 40, (255, 244, 224), 0.55)

    # --- tail, curled up beside the basket (base hidden behind it) ---
    tail_pts = []
    for i in range(41):
        t = i / 40.0
        mt = 1.0 - t
        x = (mt ** 3 * 736 + 3 * mt * mt * t * 838
             + 3 * mt * t * t * 828 + t ** 3 * 788)
        y = (mt ** 3 * 790 + 3 * mt * mt * t * 716
             + 3 * mt * t * t * 606 + t ** 3 * 548)
        tail_pts.append((x, y))
    c.polyline(tail_pts, 52, GINGER)
    for t in (0.32, 0.55, 0.76):
        i = int(t * 40)
        x, y = tail_pts[i]
        x2, y2 = tail_pts[min(40, i + 2)]
        ang = math.atan2(y2 - y, x2 - x) + math.pi / 2
        c.thick_line(x - 24 * math.cos(ang), y - 24 * math.sin(ang),
                     x + 24 * math.cos(ang), y + 24 * math.sin(ang),
                     10, GINGER_DARK)
    c.disc(788, 548, 20, FUR_CREAM)

    # --- kitten: chest, head, ears, face ----------------------------
    c.fill_ellipse(512, 648, 118, 100, GINGER)
    c.fill_ellipse(512, 660, 88, 78, FUR_CREAM, 0.85)

    # ears (behind the head circle)
    c.fill_poly([(398, 352), (420, 216), (494, 332)], GINGER)
    c.fill_poly([(626, 352), (604, 216), (530, 332)], GINGER)
    c.fill_poly([(422, 330), (434, 252), (472, 322)], PINK)
    c.fill_poly([(602, 330), (590, 252), (552, 322)], PINK)

    # head
    c.fill_circle(512, 428, 148, GINGER)
    c.fill_ellipse(512, 452, 128, 112, GINGER_LIGHT, 0.45)

    # forehead stripes
    for (x, tilt) in [(470, -8), (512, 0), (554, 8)]:
        c.thick_line(x - 5, 330 + tilt * 0.4, x + 5, 356 + tilt * 0.4,
                     7, GINGER_DARK)

    # eyes: big, amber, bright highlights
    for ex in (452, 572):
        c.fill_ellipse(ex, 448, 28, 34, (255, 247, 234))
        c.fill_circle(ex, 450, 21, AMBER)
        c.fill_circle(ex, 452, 11, (20, 12, 8))
        c.fill_circle(ex - 7, 441, 6, WHITE)
        c.fill_circle(ex + 6, 458, 3, WHITE)
        c.arc(ex, 448, 28, 34, math.pi * 1.08, math.pi * 1.92, 4, INK)

    # muzzle, nose, mouth, blush, whiskers
    c.fill_ellipse(478, 528, 36, 26, FUR_CREAM)
    c.fill_ellipse(546, 528, 36, 26, FUR_CREAM)
    c.fill_poly([(498, 492), (526, 492), (512, 510)], PINK_DARK)
    c.arc(512, 512, 14, 12, math.pi * 0.15, math.pi * 0.85, 3, INK)
    c.fill_circle(418, 512, 16, PINK, 0.30)
    c.fill_circle(606, 512, 16, PINK, 0.30)
    for (x0, y0, x1, y1) in [(440, 505, 358, 490), (440, 520, 360, 522),
                             (442, 535, 368, 556)]:
        c.thick_line(x0, y0, x1, y1, 2, INK, 0.6)
        c.thick_line(1024 - x0, y0, 1024 - x1, y1, 2, INK, 0.6)

    # --- basket, woven, in front of the chest ------------------------
    c.fill_poly([(272, 650), (752, 650), (738, 758), (716, 884),
                 (690, 900), (512, 904), (334, 900), (308, 884),
                 (286, 758)], BASKET)
    # horizontal weave bands
    for i, y in enumerate((700, 750, 800, 850)):
        hw = body_half_width(y)
        hw2 = body_half_width(y + 26)
        col = BASKET_DARK if i % 2 == 0 else RIM
        c.fill_poly([(512 - hw, y), (512 + hw, y),
                     (512 + hw2, y + 26), (512 - hw2, y + 26)], col)
    # vertical slats
    for x in range(340, 700, 46):
        # slats as thin vertical spans, blended
        for y in range(662, 892, 2):
            hw = body_half_width(y)
            if abs(x - 512) < hw - 4:
                c.blend_span(y * SS, int((x - 4) * SS), int((x + 4) * SS),
                             BASKET_DEEP, 0.7)
                c.blend_span(y * SS + 1, int((x - 4) * SS),
                             int((x + 4) * SS), BASKET_DEEP, 0.7)

    # rim: outer ring, dark opening, front lip crescent
    c.fill_ellipse(512, 652, 252, 60, RIM)
    c.fill_ellipse(512, 652, 224, 42, OPENING)
    lip_outer = []
    lip_inner = []
    for deg in range(12, 169, 4):
        a = math.radians(deg)
        lip_outer.append((512 + 250 * math.cos(a), 652 + 58 * math.sin(a)))
        lip_inner.append((512 + 222 * math.cos(a), 652 + 38 * math.sin(a)))
    c.fill_poly(lip_outer + lip_inner[::-1], RIM)
    c.arc(512, 652, 236, 48, math.radians(18), math.radians(162),
          4, RIM_LIGHT, 0.8)

    # --- paws draped over the rim ------------------------------------
    for px in (432, 592):
        c.fill_ellipse(px, 682, 48, 32, FUR_CREAM)
        c.thick_line(px - 14, 700, px - 12, 714, 3, GINGER_DARK, 0.7)
        c.thick_line(px + 12, 700, px + 14, 714, 3, GINGER_DARK, 0.7)

    # --- yarn ball and a loose thread ----------------------------------
    c.fill_circle(812, 852, 64, YARN)
    c.fill_circle(824, 864, 56, YARN_DARK, 0.45)
    c.arc(812, 852, 64, 22, math.radians(200), math.radians(340), 4,
          YARN_DARK)
    c.arc(812, 852, 64, 40, math.radians(20), math.radians(160), 4,
          YARN_DARK)
    c.arc(812, 852, 40, 64, math.radians(250), math.radians(290), 4,
          YARN_DARK)
    c.bezier((756, 880), (700, 908), (646, 892), (604, 868), 4, YARN)
    c.arc(600, 862, 10, 10, math.radians(40), math.radians(300), 4, YARN)

    # --- butterfly above the kitten ------------------------------------
    for (wx, wy, rx, ry) in [(672, 258, 20, 14), (674, 282, 14, 10),
                             (704, 258, 20, 14), (702, 282, 14, 10)]:
        c.fill_ellipse(wx, wy, rx, ry, (246, 183, 60))
        c.fill_ellipse(wx, wy, rx - 6, ry - 4, (232, 126, 46))
    c.fill_ellipse(688, 272, 4, 12, INK)
    c.thick_line(688, 262, 678, 246, 2, INK)
    c.thick_line(688, 262, 698, 246, 2, INK)


# ---------------------------------------------------------------- PNG

def chunk(tag, payload):
    return (struct.pack(">I", len(payload)) + tag + payload
            + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))


def encode_png(rgb, w, h):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")

    c = Canvas()
    draw(c)
    png = encode_png(c.downsample(), W, H)

    if len(png) > 1048576:
        print("entry too large: %d bytes" % len(png), file=sys.stderr)
        return 1

    digest = hashlib.sha256(png).hexdigest()
    if PIN_SHA:
        if digest != PIN_SHA or len(png) != PIN_BYTES:
            print("output changed: sha256 %s (%d bytes), expected %s (%d)"
                  % (digest, len(png), PIN_SHA, PIN_BYTES), file=sys.stderr)
            return 1

    with open(out_path, "wb") as f:
        f.write(png)
    print("wrote %s (%d bytes, sha256 %s)" % (out_path, len(png), digest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
