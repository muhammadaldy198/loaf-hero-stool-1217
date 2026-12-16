#!/usr/bin/env python3
"""Loaf Achieved: a tiny flour-dusted robot hoists its first sourdough.

Pure standard library. Analytic shaded shapes painted back to front on a
1024x1024 canvas: warm bokeh kitchen, a stool-and-cookbooks tower that
makes the robot look tiny, a diagonal board, and a giant lopsided loaf
drooping off the low end while flour bursts around it.
"""
import math
import os
import random
import struct
import sys
import zlib

W = H = 1024


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(W - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 0.999:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            inv = 1.0 - alpha
            r, g, b = color
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = int(r * alpha + px[i] * inv)
                px[i + 1] = int(g * alpha + px[i + 1] * inv)
                px[i + 2] = int(b * alpha + px[i + 2] * inv)

    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, color, alpha)

    def vgrad(self, x0, y0, x1, y1, top, bottom):
        span_h = max(1.0, y1 - y0)
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, mix(top, bottom, (y - y0) / span_h))

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, top=None):
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            c = mix(top, color, (t + 1) / 2) if top else color
            self.span(y, cx - dx, cx + dx, c, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0, top=None):
        self.ellipse(cx, cy, r, r, color, alpha, top)

    def rrect(self, x0, y0, x1, y1, rad, color, alpha=1.0, top=None):
        for y in range(int(y0), int(y1) + 1):
            inset = 0.0
            if y < y0 + rad:
                d = (y0 + rad - y) / rad
                inset = rad * (1 - math.sqrt(max(0.0, 1 - d * d)))
            elif y > y1 - rad:
                d = (y - (y1 - rad)) / rad
                inset = rad * (1 - math.sqrt(max(0.0, 1 - d * d)))
            c = color
            if top:
                c = mix(top, color, (y - y0) / max(1.0, y1 - y0))
            self.span(y, x0 + inset, x1 - inset, c, alpha)

    def poly(self, pts, color, alpha=1.0, top=None):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay <= y < by) or (by <= y < ay):
                    nodes.append(ax + (y - ay) * (bx - ax) / (by - ay))
            nodes.sort()
            c = color
            if top:
                c = mix(top, color, (y - y0) / max(1.0, y1 - y0))
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], c, alpha)

    def capsule(self, ax, ay, bx, by, r, color, alpha=1.0):
        steps = max(2, int(math.hypot(bx - ax, by - ay) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circle(lerp(ax, bx, t), lerp(ay, by, t), r, color, alpha)

    def arc(self, cx, cy, r, a0, a1, width, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * r / 3))
        for i in range(steps + 1):
            a = lerp(a0, a1, i / steps)
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a),
                        width, color, alpha)

    def blob(self, cx, cy, rx, ry, rot, wobble, color, top=None, alpha=1.0):
        pts = []
        for i in range(72):
            a = i / 72 * 2 * math.pi
            w = 1 + wobble * math.sin(3 * a + 1.2) + 0.5 * wobble * math.sin(5 * a)
            x, y = rx * w * math.cos(a), ry * w * math.sin(a)
            pts.append((cx + x * math.cos(rot) - y * math.sin(rot),
                        cy + x * math.sin(rot) + y * math.cos(rot)))
        self.poly(pts, color, alpha, top)
        return pts

    def save_png(self, path):
        raw = bytearray()
        stride = W * 3
        for y in range(H):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        png += chunk(b"IEND", b"")
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(png)
        return len(png)


# 5x7 bitmap font for the chalk tag.
FONT = {
    "1": ["00100", "01100", "10100", "00100", "00100", "00100", "01110"],
    "S": ["01110", "10001", "10000", "01110", "00001", "10001", "01110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def draw_text(cv, text, cx, cy, scale, color):
    width = len(text) * 6 * scale - scale
    x = cx - width / 2
    for ch in text:
        glyph = FONT[ch]
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == "1":
                    cv.rect(x + col * scale, cy + row * scale,
                            x + (col + 1) * scale - 1,
                            cy + (row + 1) * scale - 1, color)
        x += 6 * scale


def kitchen(cv, rng):
    cv.vgrad(0, 0, W - 1, H - 1, (74, 44, 38), (36, 22, 26))
    # warm window glow, upper left
    for r, a in ((430, 0.10), (330, 0.12), (230, 0.14)):
        cv.circle(210, 210, r, (255, 190, 110), a)
    cv.rrect(70, 60, 350, 380, 26, (255, 214, 150), 0.85, top=(255, 240, 205))
    cv.rect(198, 60, 222, 380, (120, 74, 52))
    cv.rect(70, 208, 350, 232, (120, 74, 52))
    cv.rrect(70, 60, 350, 380, 26, (90, 52, 40), 0.0)
    # shelf with jars, right
    cv.rect(700, 300, 990, 322, (96, 58, 40))
    for jx, jw, jh, jc in ((730, 62, 110, (214, 164, 96)),
                           (815, 52, 88, (176, 96, 70)),
                           (890, 70, 126, (226, 190, 120))):
        cv.rrect(jx, 300 - jh, jx + jw, 300, 12, jc, 0.92,
                 top=mix(jc, (255, 240, 210), 0.45))
        cv.rect(jx + 6, 300 - jh - 16, jx + jw - 6, 300 - jh, (110, 66, 44))
    # hanging pans silhouettes
    for px, pr in ((620, 52), (760, 40)):
        cv.capsule(px, 0, px, 92, 6, (52, 34, 34))
        cv.circle(px, 92 + pr, pr, (64, 42, 42), 0.95)
        cv.circle(px, 92 + pr, pr - 12, (84, 56, 50), 0.95)
    # bokeh
    for _ in range(46):
        bx, by = rng.uniform(0, W), rng.uniform(0, 720)
        br = rng.uniform(9, 42)
        cv.circle(bx, by, br, (255, 196, 120), rng.uniform(0.04, 0.13))
    # counter / floor
    cv.vgrad(0, 880, W - 1, H - 1, (112, 66, 44), (66, 38, 30))
    cv.rect(0, 872, W - 1, 884, (150, 96, 60))
    cv.ellipse(512, 952, 360, 44, (30, 18, 18), 0.35)


def tower(cv):
    """Cookbooks + stool: the robot is tiny, it needed height."""
    books = [((330, 906, 694, 952), (150, 62, 58)),
             ((352, 862, 672, 908), (64, 96, 110)),
             ((374, 820, 650, 864), (196, 140, 66))]
    for (x0, y0, x1, y1), c in books:
        cv.rrect(x0, y0, x1, y1, 8, c, 1.0, top=mix(c, (255, 235, 200), 0.35))
        cv.rect(x0 + 14, y0 + 8, x1 - 14, y0 + 16, (245, 232, 205), 0.85)
        cv.rect(x0 + 14, y1 - 16, x1 - 14, y1 - 8, (245, 232, 205), 0.6)
    # stool seat + legs on top of the books
    cv.rrect(398, 782, 626, 812, 12, (168, 104, 60), 1.0, top=(214, 150, 92))
    for lx in (424, 578):
        cv.poly([(lx, 810), (lx + 24, 810), (lx + 34, 884), (lx + 4, 884)],
                (120, 72, 42))


def robot(cv):
    cx = 512
    metal, metal_top = (122, 148, 164), (205, 228, 238)
    dark = (38, 48, 60)
    # trembling legs, knees bent under the weight
    cv.capsule(cx - 52, 700, cx - 86, 748, 21, metal)
    cv.capsule(cx - 86, 748, cx - 70, 786, 19, metal)
    cv.capsule(cx + 52, 700, cx + 92, 744, 21, metal)
    cv.capsule(cx + 92, 744, cx + 78, 786, 19, metal)
    for fx in (cx - 70, cx + 78):  # feet planted on the stool
        cv.ellipse(fx, 790, 40, 15, dark)
        cv.ellipse(fx - 8, 784, 26, 9, (86, 104, 120))
    # body: rounded barrel in a flour-dusted apron
    cv.rrect(cx - 108, 566, cx + 108, 716, 52, metal, 1.0, top=metal_top)
    cv.poly([(cx - 84, 596), (cx + 84, 596), (cx + 100, 712),
             (cx - 100, 712)], (246, 240, 228), 1.0, top=(255, 252, 244))
    cv.capsule(cx - 84, 596, cx + 84, 596, 7, (214, 196, 170))
    cv.rrect(cx - 44, 656, cx + 44, 700, 10, (232, 220, 198))
    # apron flour splotches + a handprint
    rng = random.Random(7)
    for _ in range(26):
        cv.circle(cx + rng.uniform(-88, 88), rng.uniform(606, 706),
                  rng.uniform(4, 15), (255, 255, 252), 0.75)
    for dx, dy in ((0, 0), (-16, -12), (0, -18), (16, -12), (26, 2)):
        cv.circle(cx + 52 + dx, 636 + dy, 8, (255, 255, 252), 0.9)
    # arms hoisting: shoulders up to the board, elbows shaking
    for side in (-1, 1):
        sx, sy = cx + side * 100, 596
        ex, ey = cx + side * 168, 500
        hx = cx + side * 196
        hy = 336 if side < 0 else 384  # board sags to the right
        cv.capsule(sx, sy, ex, ey, 24, metal)
        cv.capsule(ex, ey, hx, hy, 21, metal)
        cv.circle(ex, ey, 26, metal_top)
        cv.circle(hx, hy, 27, metal, 1.0, top=metal_top)
        for f in (-1, 0, 1):  # fingers gripping the board edge
            cv.capsule(hx + f * 15, hy - 8, hx + f * 17, hy - 34, 7, metal)
        # tremble arcs
        cv.arc(ex, ey, 48, -0.7 if side > 0 else 2.4,
               0.7 if side > 0 else 3.8, 4, (255, 226, 170), 0.55)
    # neck + dome head, face tilted up at the loaf
    cv.rect(cx - 30, 540, cx + 30, 578, (96, 118, 134))
    cv.ellipse(cx, 462, 128, 112, metal, 1.0, top=metal_top)
    cv.ellipse(cx - 44, 408, 52, 30, (255, 255, 255), 0.5)
    for side in (-1, 1):  # ear caps
        cv.circle(cx + side * 128, 472, 26, (196, 120, 66), 1.0,
                  top=(240, 178, 110))
        cv.circle(cx + side * 128, 472, 12, (120, 70, 40))
    # antenna with a flour pompom
    cv.capsule(cx, 356, cx + 14, 306, 7, metal)
    cv.circle(cx + 16, 300, 17, (255, 250, 240))
    cv.circle(cx + 8, 292, 10, (255, 255, 255))
    # face screen
    cv.rrect(cx - 96, 404, cx + 96, 528, 46, (30, 40, 54), 1.0,
             top=(52, 70, 92))
    # left eye wide and glowing up; right eye squinting with pride
    for r, a in ((34, 0.25), (25, 0.4)):
        cv.circle(cx - 44, 452, r, (120, 230, 255), a)
    cv.ellipse(cx - 44, 452, 17, 22, (170, 245, 255))
    cv.circle(cx - 50, 440, 6, (255, 255, 255))
    cv.arc(cx + 46, 462, 24, math.pi * 1.12, math.pi * 1.88, 8,
           (170, 245, 255))
    # raised proud brows
    cv.arc(cx - 44, 424, 26, math.pi * 1.15, math.pi * 1.85, 6,
           (220, 240, 250))
    cv.arc(cx + 46, 424, 26, math.pi * 1.15, math.pi * 1.85, 6,
           (220, 240, 250))
    # open grin + cheeks
    cv.arc(cx, 478, 34, math.pi * 0.12, math.pi * 0.88, 9, (255, 214, 150))
    cv.ellipse(cx - 72, 492, 17, 11, (255, 150, 130), 0.65)
    cv.ellipse(cx + 72, 492, 17, 11, (255, 150, 130), 0.65)
    # flour dusted on the dome rim only, never over the face screen
    for _ in range(30):
        a = rng.uniform(math.pi * 1.08, math.pi * 1.92)
        fx = cx + 122 * math.cos(a) * rng.uniform(0.82, 1.0)
        fy = 462 + 108 * math.sin(a) * rng.uniform(0.82, 1.0)
        cv.circle(fx, fy, rng.uniform(3, 9), (255, 252, 246), 0.75)


def loaf_and_board(cv, rng):
    # board, tilted: high on the left, sagging to the right
    board = [(196, 272), (838, 350), (824, 394), (186, 314)]
    cv.poly([(x, y + 16) for x, y in board], (70, 42, 28), 0.45)
    cv.poly(board, (178, 118, 66), 1.0, top=(226, 170, 104))
    for t in (0.3, 0.55, 0.8):  # grain
        cv.capsule(lerp(210, 200, t), lerp(284, 306, t),
                   lerp(824, 812, t), lerp(362, 384, t), 3,
                   (140, 88, 48), 0.6)
    cv.circle(232, 302, 13, (96, 58, 34))  # handle hole
    # the loaf: giant dome leaning right, one lobe drooping off the board
    crust, crust_top = (176, 104, 44), (246, 186, 102)
    cv.blob(560, 212, 272, 138, 0.10, 0.035, crust, top=crust_top)
    cv.blob(812, 312, 92, 108, 0.5, 0.05, crust, top=crust_top)  # droop
    cv.blob(560, 250, 252, 104, 0.10, 0.03, (146, 82, 34), alpha=0.55)
    # golden crown highlight
    cv.ellipse(470, 140, 168, 58, (255, 216, 140), 0.45)
    cv.ellipse(430, 126, 96, 34, (255, 238, 190), 0.55)
    # flour dusting on the crust
    for _ in range(60):
        a = rng.uniform(math.pi * 1.05, math.pi * 1.95)
        fx = 560 + rng.uniform(60, 250) * math.cos(a)
        fy = 212 + rng.uniform(50, 128) * math.sin(a)
        cv.circle(fx, fy, rng.uniform(3, 12), (255, 250, 238), 0.65)
    # scoring slashes: pale opened cuts across the dome
    for sx, sy, ln in ((400, 162, 110), (540, 132, 130), (672, 158, 100)):
        pts = []
        for i in range(21):
            t = i / 20
            pts.append((sx + ln * (t - 0.5),
                        sy + 26 * math.sin(t * math.pi) + 34 * (t - 0.5)))
        for x, y in pts:
            cv.circle(x, y, 9, (250, 228, 180))
        for x, y in pts:
            cv.circle(x, y - 3, 5, (255, 244, 214))
    # a face-like crack on the drooping lobe: the loaf is also proud
    cv.arc(812, 292, 26, math.pi * 0.15, math.pi * 0.85, 6, (110, 62, 28))
    cv.circle(788, 268, 7, (110, 62, 28))
    cv.circle(838, 264, 7, (110, 62, 28))
    # crumbs tumbling off the low end
    for _ in range(26):
        cv.circle(rng.uniform(760, 920), rng.uniform(400, 640),
                  rng.uniform(3, 9), (232, 178, 104), 0.95)
    # chalk tag swinging from the board
    cv.capsule(286, 312, 268, 392, 4, (220, 200, 170))
    cv.rrect(146, 392, 392, 480, 14, (52, 64, 60), 1.0, top=(74, 92, 86))
    cv.rrect(158, 404, 380, 468, 10, (255, 255, 255), 0.0)
    draw_text(cv, "1ST LOAF!", 269, 414, 4, (255, 246, 220))


def flour_burst(cv, rng):
    for _ in range(90):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(240, 430)
        fx, fy = 512 + d * math.cos(a), 430 + d * 0.72 * math.sin(a)
        cv.circle(fx, fy, rng.uniform(4, 22), (255, 250, 240),
                  rng.uniform(0.10, 0.4))
    for _ in range(70):
        cv.circle(rng.uniform(120, 904), rng.uniform(120, 820),
                  rng.uniform(2, 6), (255, 252, 246), rng.uniform(0.4, 0.9))


def render(path):
    rng = random.Random(20261217)
    cv = Canvas()
    kitchen(cv, rng)
    tower(cv)
    robot(cv)
    loaf_and_board(cv, rng)
    flour_burst(cv, rng)
    # soft corner shading only; a hard vignette ring reads as a porthole
    for cx, cy in ((0, 0), (W, 0), (0, H), (W, H)):
        for r, a in ((420, 0.05), (320, 0.06), (220, 0.07)):
            cv.circle(cx, cy, r, (18, 9, 11), a)
    return cv.save_png(path)


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    render(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
