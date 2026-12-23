#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

A pure-stdlib program that paints one 1024x1024 picture: a big orange
tabby sitting very upright and very tidy beside a toppled red mug, a
coffee spill, and a trail of coffee paw-prints that definitely belongs
to some other cat.  Rendered at 2x and box-downscaled for smooth edges;
the PNG is encoded by hand (zlib + struct), no Pillow, no fonts.
"""

import math
import os
import struct
import sys
import zlib

SIZE = 1024
SS = 2  # supersampling factor


def lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class Canvas:
    """Tiny scanline rasteriser; all coordinates are in 1024-space."""

    def __init__(self, size):
        self.w = size * SS
        self.h = size * SS
        self.buf = bytearray(self.w * self.h * 3)

    # -- low level -----------------------------------------------------
    def _span(self, y, x0, x1, color, alpha=None):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha is None:
            self.buf[base:base + n * 3] = bytes(color) * n
        else:
            inv = 1.0 - alpha
            r, g, b = color
            buf = self.buf
            for i in range(base, base + n * 3, 3):
                buf[i] = int(buf[i] * inv + r * alpha)
                buf[i + 1] = int(buf[i + 1] * inv + g * alpha)
                buf[i + 2] = int(buf[i + 2] * inv + b * alpha)

    # -- shapes --------------------------------------------------------
    def vgrad(self, x0, y0, x1, y1, top, bottom):
        rows = max(1, int((y1 - y0) * SS))
        for i in range(rows + 1):
            y = int(y0 * SS) + i
            self._span(y, int(x0 * SS), int(x1 * SS),
                       lerp(top, bottom, i / rows))

    def rect(self, x0, y0, x1, y1, color, alpha=None):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self._span(y, int(x0 * SS), int(x1 * SS), color, alpha)

    def rrect(self, x0, y0, x1, y1, rad, color, alpha=None):
        self.rect(x0 + rad, y0, x1 - rad, y1, color, alpha)
        self.rect(x0, y0 + rad, x1, y1 - rad, color, alpha)
        for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                       (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
            self.ellipse(cx, cy, rad, rad, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=None):
        cyi, ryi = cy * SS, max(1.0, ry * SS)
        for y in range(int(cyi - ryi), int(cyi + ryi) + 1):
            t = (y - cyi) / ryi
            if abs(t) > 1.0:
                continue
            half = rx * SS * math.sqrt(1.0 - t * t)
            self._span(y, int(cx * SS - half), int(cx * SS + half),
                       color, alpha)

    def poly(self, pts, color, alpha=None):
        scaled = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in scaled]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(scaled)):
                x0, y0 = scaled[i]
                x1, y1 = scaled[(i + 1) % len(scaled)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(nodes[i]), int(nodes[i + 1]), color, alpha)

    def blob(self, cx, cy, rx, ry, wobble, phase, color, alpha=None):
        pts = []
        for i in range(72):
            a = 2.0 * math.pi * i / 72
            m = 1.0 + wobble * (0.6 * math.sin(3 * a + phase)
                                + 0.4 * math.sin(5 * a + phase * 2.0))
            pts.append((cx + rx * m * math.cos(a),
                        cy + ry * m * math.sin(a)))
        self.poly(pts, color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=None):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                         width / 2.0, width / 2.0, color, alpha)

    def polyline(self, pts, width, color, alpha=None):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=None):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color, alpha)

    def bezier(self, p0, p1, p2, p3, width, color, alpha=None):
        pts = []
        for i in range(41):
            t = i / 40.0
            u = 1.0 - t
            pts.append((
                u ** 3 * p0[0] + 3 * u * u * t * p1[0]
                + 3 * u * t * t * p2[0] + t ** 3 * p3[0],
                u ** 3 * p0[1] + 3 * u * u * t * p1[1]
                + 3 * u * t * t * p2[1] + t ** 3 * p3[1]))
        self.polyline(pts, width, color, alpha)

    # -- output --------------------------------------------------------
    def downscale(self):
        """Box-downscale the SSx buffer to SIZE x SIZE RGB bytes."""
        src, w = self.buf, self.w
        out = bytearray(SIZE * SIZE * 3)
        for y in range(SIZE):
            row0 = (2 * y) * w * 3
            row1 = (2 * y + 1) * w * 3
            dst = y * SIZE * 3
            for x in range(SIZE):
                s = x * 6
                d = dst + x * 3
                out[d] = (src[row0 + s] + src[row0 + s + 3]
                          + src[row1 + s] + src[row1 + s + 3] + 2) >> 2
                out[d + 1] = (src[row0 + s + 1] + src[row0 + s + 4]
                              + src[row1 + s + 1] + src[row1 + s + 4]
                              + 2) >> 2
                out[d + 2] = (src[row0 + s + 2] + src[row0 + s + 5]
                              + src[row1 + s + 2] + src[row1 + s + 5]
                              + 2) >> 2
        return bytes(out)


def write_png(path, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2,
                                         0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


# Palette -----------------------------------------------------------------
WALL_TOP = (250, 231, 199)
WALL_BOT = (243, 205, 155)
TABLE_TOP = (196, 128, 74)
TABLE_BOT = (138, 82, 40)
TABLE_LINE = (118, 66, 32)
SHADOW = (110, 60, 28)
FUR = (242, 150, 58)
FUR_DARK = (205, 105, 32)
FUR_DEEP = (168, 78, 24)
CREAM = (255, 240, 214)
PINK = (244, 139, 152)
NOSE = (226, 92, 110)
COFFEE = (74, 42, 20)
COFFEE_LITE = (122, 74, 38)
MUG = (196, 52, 44)
MUG_DARK = (148, 34, 30)
MUG_LITE = (226, 96, 82)


def paw_print(c, cx, cy, scale, angle, color, alpha=None):
    """One coffee paw-print: a pad plus four toes, rotated by angle."""
    ca, sa = math.cos(angle), math.sin(angle)

    def place(dx, dy):
        return (cx + (dx * ca - dy * sa) * scale,
                cy + (dx * sa + dy * ca) * scale)

    px, py = place(0, 8)
    c.ellipse(px, py, 17 * scale, 13 * scale, color, alpha)
    for dx, dy in ((-20, -8), (-7, -15), (7, -15), (20, -8)):
        tx, ty = place(dx, dy)
        c.ellipse(tx, ty, 7.5 * scale, 9.5 * scale, color, alpha)


def paint():
    c = Canvas(SIZE)

    # ---- room: warm wall, window light, table -------------------------
    c.vgrad(0, 0, SIZE, 640, WALL_TOP, WALL_BOT)
    # window, upper left
    c.rrect(64, 58, 368, 392, 18, (146, 96, 58))
    c.rrect(82, 76, 350, 374, 12, (206, 232, 238))
    c.vgrad(82, 76, 350, 374, (226, 242, 240), (178, 216, 226))
    c.ellipse(150, 150, 46, 46, (255, 236, 170))          # sun
    c.ellipse(272, 138, 58, 26, (250, 252, 248))          # clouds
    c.ellipse(310, 160, 44, 20, (250, 252, 248))
    c.ellipse(176, 344, 92, 38, (168, 205, 150))          # hills
    c.ellipse(284, 356, 64, 30, (146, 192, 132))
    c.rect(208, 76, 224, 374, (146, 96, 58))               # mullions
    c.rect(82, 214, 350, 230, (146, 96, 58))
    c.rrect(52, 388, 380, 410, 8, (170, 114, 68))         # sill
    # little plant on the sill
    c.poly([(300, 388), (344, 388), (336, 352), (308, 352)], (196, 92, 60))
    for dx, dy, r in ((-16, -26, 17), (2, -40, 20), (20, -24, 16),
                      (-4, -18, 15)):
        c.ellipse(322 + dx, 352 + dy, r, r * 0.8, (92, 158, 92))
    # picture frame on the right wall: a very suspicious fish portrait
    c.rrect(788, 84, 956, 268, 10, (146, 96, 58))
    c.rrect(802, 98, 942, 254, 6, (252, 244, 224))
    c.ellipse(862, 176, 52, 30, (96, 164, 196))
    c.poly([(906, 176), (936, 150), (936, 202)], (96, 164, 196))
    c.ellipse(838, 168, 6, 6, (40, 50, 60))
    c.arc(830, 182, 10, 8, 0.4, 2.4, 4, (40, 50, 60))
    # shaft of window light falling toward the table
    c.poly([(120, 392), (360, 392), (620, 700), (300, 700)],
           (255, 240, 200), alpha=0.20)
    # table
    c.vgrad(0, 632, SIZE, SIZE, TABLE_TOP, TABLE_BOT)
    c.rect(0, 624, SIZE, 640, (214, 150, 92))
    for y in (716, 812, 908):
        c.rect(0, y, SIZE, y + 5, TABLE_LINE)
        c.rect(0, y + 5, SIZE, y + 8, (170, 104, 56))
    for x, y in ((180, 716), (700, 812), (420, 908), (880, 716)):
        c.rect(x, y - 84, x + 5, y, TABLE_LINE)

    # ---- saucer, untouched, standing by for contrast ------------------
    c.ellipse(352, 716, 96, 26, SHADOW)
    c.ellipse(348, 704, 98, 27, (238, 240, 236))
    c.ellipse(348, 702, 70, 18, (206, 216, 214))
    c.ellipse(348, 701, 44, 11, (226, 232, 230))

    # ---- shadows -------------------------------------------------------
    c.ellipse(664, 962, 252, 46, SHADOW)                  # under the cat
    c.ellipse(292, 884, 190, 34, SHADOW)                  # under the mug

    # ---- the spill -----------------------------------------------------
    c.blob(238, 918, 196, 66, 0.16, 1.3, COFFEE)
    c.blob(150, 884, 104, 44, 0.20, 4.0, COFFEE)
    c.blob(330, 946, 120, 40, 0.18, 2.2, COFFEE)
    c.blob(238, 910, 150, 46, 0.14, 0.6, COFFEE_LITE)
    c.blob(226, 902, 104, 30, 0.12, 2.9, COFFEE)
    for x, y, r in ((52, 846, 10), (96, 820, 7), (420, 900, 9),
                    (452, 946, 6), (70, 966, 8), (368, 856, 6),
                    (128, 992, 7), (486, 884, 5)):
        c.ellipse(x, y, r, r * 0.62, COFFEE)
    # glossy streaks on the puddle
    c.arc(196, 906, 92, 26, 3.4, 5.6, 7, (255, 226, 190), alpha=0.5)
    c.arc(300, 934, 62, 17, 3.6, 5.4, 6, (255, 226, 190), alpha=0.45)

    # ---- the toppled mug (mouth to the left, base toward the cat) -----
    # handle, arcing up off the top side
    c.arc(356, 742, 52, 58, math.pi * 0.95, math.pi * 2.05, 26, MUG_DARK)
    c.arc(356, 742, 52, 58, math.pi * 1.05, math.pi * 1.95, 15, MUG)
    # body
    c.poly([(212, 716), (404, 730), (404, 850), (212, 864)], MUG)
    c.ellipse(404, 790, 34, 60, MUG_DARK)                 # base
    c.ellipse(404, 790, 24, 48, MUG)
    # cream band + paw motif near the base
    c.poly([(352, 727), (382, 728), (382, 852), (352, 853)], CREAM)
    paw_print(c, 367, 792, 0.62, 0.0, MUG)
    # shading + highlight along the body
    c.poly([(212, 828), (404, 818), (404, 850), (212, 864)], MUG_DARK)
    c.poly([(212, 716), (404, 730), (404, 752), (212, 740)], MUG_LITE)
    # rim and the coffee still inside it
    c.ellipse(212, 790, 44, 76, CREAM)
    c.ellipse(210, 790, 35, 66, MUG_DARK)
    c.ellipse(208, 792, 29, 58, COFFEE)
    c.ellipse(202, 768, 14, 30, COFFEE_LITE)
    # a drip escaping the rim into the puddle
    c.bezier((196, 852), (188, 880), (196, 896), (190, 916), 13, COFFEE)
    c.ellipse(190, 922, 12, 8, COFFEE)

    # scattered coffee beans
    for x, y, a in ((462, 830, 0.5), (500, 862, -0.4), (96, 772, 0.9),
                    (540, 806, 0.2)):
        c.ellipse(x, y, 15, 10, (96, 56, 28))
        c.line(x - 11 * math.cos(a), y - 11 * math.sin(a),
               x + 11 * math.cos(a), y + 11 * math.sin(a), 4, COFFEE)

    # steam curls rising off the fresh spill
    for x0, sway in ((132, 20), (206, -16)):
        c.bezier((x0, 838), (x0 + sway, 792), (x0 - sway, 752),
                 (x0 + sway // 2, 706), 7, (255, 252, 246), alpha=0.38)

    # ---- the cat --------------------------------------------------------
    cx = 664
    # ears (behind the head)
    for sgn in (-1, 1):
        ex = cx + sgn * 118
        c.poly([(ex - 62, 356), (ex + sgn * 26, 196), (ex + 72, 330)],
               FUR_DEEP)
        c.poly([(ex - 48, 348), (ex + sgn * 22, 216), (ex + 58, 326)], FUR)
        c.poly([(ex - 26, 332), (ex + sgn * 16, 244), (ex + 36, 320)], PINK)
    # haunches and body, with a deep-orange silhouette edge
    c.ellipse(cx, 806, 222, 178, FUR_DEEP)
    c.ellipse(cx, 800, 212, 170, FUR)
    c.poly([(cx - 150, 640), (cx + 150, 640), (cx + 196, 880),
            (cx - 196, 880)], FUR)
    c.ellipse(cx, 760, 176, 158, FUR)
    # cream belly / chest bib
    c.ellipse(cx, 796, 104, 138, CREAM)
    c.ellipse(cx, 664, 84, 66, CREAM)
    # body stripes down both flanks
    for sgn in (-1, 1):
        for yy in (706, 772, 838):
            c.arc(cx + sgn * 138, yy, 38, 22,
                  -0.55 if sgn > 0 else math.pi - 0.85,
                  0.85 if sgn > 0 else math.pi + 0.55, 14, FUR_DARK)
    # tail curled tidily around the front, ringed
    tail = [(cx + 196, 872), (cx + 214, 930), (cx + 120, 968),
            (cx - 30, 976), (cx - 168, 962), (cx - 222, 922)]
    c.polyline(tail, 56, FUR_DEEP)
    c.polyline(tail, 44, FUR)
    for tx, ty in ((cx + 196, 916), (cx + 96, 958), (cx - 52, 964),
                   (cx - 176, 944)):
        c.line(tx - 8, ty - 20, tx + 8, ty + 20, 15, FUR_DARK)
    c.ellipse(cx - 222, 920, 26, 21, FUR_DARK)            # tail tip
    # front legs, paws neatly together (suspiciously tidy)
    for sgn in (-1, 1):
        lx = cx + sgn * 52
        c.poly([(lx - 31, 700), (lx + 31, 700), (lx + 35, 942),
                (lx - 35, 942)], FUR)
        c.poly([(lx - 24, 712), (lx - 2, 712), (lx - 4, 942),
                (lx - 28, 942)], lerp(FUR, CREAM, 0.3))
        c.ellipse(lx, 706, 37, 27, FUR)                   # shoulder
        c.arc(lx, 800, 29, 15, 0.15, math.pi - 0.15, 11, FUR_DARK)
        c.ellipse(lx, 948, 46, 27, FUR)
        c.ellipse(lx, 942, 40, 21, lerp(FUR, CREAM, 0.3))
        for toe in (-16, 0, 16):
            c.line(lx + toe, 934, lx + toe, 956, 5, FUR_DEEP)
    # ...except one paw, which is coffee-stained
    c.blob(cx - 70, 954, 24, 13, 0.25, 1.0, COFFEE, alpha=0.8)
    c.ellipse(cx - 48, 940, 8, 6, COFFEE, alpha=0.75)

    # head
    c.ellipse(cx, 452, 188, 172, FUR_DEEP)
    c.ellipse(cx, 446, 178, 163, FUR)
    # cheek fluff
    for sgn in (-1, 1):
        c.poly([(cx + sgn * 150, 470), (cx + sgn * 206, 520),
                (cx + sgn * 146, 548)], FUR)
    # cream muzzle
    c.ellipse(cx, 540, 104, 66, CREAM)
    # forehead stripes
    for dx, tilt in ((-58, -0.35), (0, 0.0), (58, 0.35)):
        c.line(cx + dx, 300, cx + dx + tilt * 60, 356, 17, FUR_DARK)
    for sgn in (-1, 1):                                   # cheek stripes
        c.line(cx + sgn * 150, 452, cx + sgn * 112, 470, 13, FUR_DARK)
        c.line(cx + sgn * 148, 496, cx + sgn * 114, 504, 13, FUR_DARK)
    # blush
    for sgn in (-1, 1):
        c.ellipse(cx + sgn * 122, 528, 34, 19, PINK, alpha=0.45)

    # HUGE wide innocent eyes, staring straight at the viewer
    for sgn in (-1, 1):
        ex = cx + sgn * 74
        c.ellipse(ex, 448, 57, 68, (255, 255, 252))
        c.ellipse(ex, 452, 44, 56, (74, 160, 96))         # green iris
        c.ellipse(ex, 452, 34, 46, (52, 128, 74))
        c.ellipse(ex, 454, 25, 37, (24, 20, 18))          # pupil
        c.ellipse(ex - 13, 424, 13, 16, (255, 255, 255))  # highlights
        c.ellipse(ex + 14, 476, 7, 9, (255, 255, 255))
        c.arc(ex, 448, 57, 68, math.pi * 1.08, math.pi * 1.92, 9, FUR_DEEP)
    # raised brows: who, me?
    for sgn in (-1, 1):
        ex = cx + sgn * 74
        c.arc(ex, 392, 46, 30, math.pi * 1.12, math.pi * 1.88, 10, FUR_DEEP)
    # pink nose and a tiny, flat, unbothered mouth
    c.poly([(cx - 21, 516), (cx + 21, 516), (cx, 540)], NOSE)
    c.ellipse(cx - 7, 521, 7, 4, (255, 190, 198))
    c.line(cx, 540, cx, 552, 6, FUR_DEEP)
    c.line(cx - 24, 556, cx + 24, 556, 7, FUR_DEEP)
    # whiskers
    for sgn in (-1, 1):
        for dy, tilt in ((-14, -26), (2, -4), (18, 20)):
            c.line(cx + sgn * 62, 532 + dy, cx + sgn * 196,
                   532 + dy + tilt, 5, (255, 248, 232), alpha=0.9)

    # ---- the evidence: coffee paw-prints leading to the cat -----------
    paw_print(c, 446, 880, 1.05, 0.55, COFFEE, alpha=0.85)
    paw_print(c, 494, 928, 1.1, 0.4, COFFEE, alpha=0.7)

    # gentle vignette
    for i in range(26):
        t = i / 26.0
        inset = int(120 * t)
        c.rect(0, 0, SIZE, 4 + inset // 6, (96, 52, 24),
               alpha=0.012 * (1 - t))

    return c


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    if len(sys.argv) > 1:
        path = sys.argv[1]
    else:
        path = os.path.join(out_dir, "entry.png")
        if not os.path.isdir(out_dir):
            path = os.path.join(os.getcwd(), "entry.png")
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    write_png(path, paint().downscale())
    print("wrote", path)


if __name__ == "__main__":
    main()
