#!/usr/bin/env python3
"""Wordless cat crime scene: proud cat, overturned pot, evidence everywhere.
Deterministic, stdlib only, no assets, no fonts, no randomness.
Renders a 1024x1024 PNG to /output/entry.png (or $1 if given)."""
import math, os, struct, sys, zlib

S = 2                      # supersample factor for smooth edges
W = 1024                   # final image size (square, per RULES)
N = W * S                  # internal canvas size

def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))

def shade(c, f):
    return tuple(max(0, min(255, round(v * f))) for v in c)

class Canvas:
    def __init__(self):
        self.buf = bytearray(N * N * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= N:
            return
        x0 = max(0, x0); x1 = min(N - 1, x1)
        if x1 < x0:
            return
        i = (y * N + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def blend_span(self, y, x0, x1, col, alpha):
        if y < 0 or y >= N:
            return
        x0 = max(0, x0); x1 = min(N - 1, x1)
        for x in range(x0, x1 + 1):
            i = (y * N + x) * 3
            for k in range(3):
                self.buf[i + k] = round(self.buf[i + k] * (1 - alpha) + col[k] * alpha)

    def rect(self, x, y, w, h, col):
        for yy in range(round(y * S), round((y + h) * S)):
            self.span(yy, round(x * S), round((x + w) * S) - 1, col)

    def grad(self, x, y, w, h, top, bottom):
        rows = max(1, round(h * S))
        for r in range(rows):
            self.span(round(y * S) + r, round(x * S),
                      round((x + w) * S) - 1, mix(top, bottom, r / rows))

    def poly(self, pts, col, alpha=1.0):
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        for yy in range(max(0, int(min(ys))), min(N - 1, int(max(ys)) + 1)):
            xs = []
            for i in range(len(p)):
                x1, y1 = p[i]; x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if alpha >= 1.0:
                    self.span(yy, round(xs[i]), round(xs[i + 1]), col)
                else:
                    self.blend_span(yy, round(xs[i]), round(xs[i + 1]), col, alpha)

    def ell(self, cx, cy, rx, ry, col, rot=0.0, alpha=1.0):
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(56):
            a = 2 * math.pi * i / 56
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.poly(pts, col, alpha)

    def circ(self, cx, cy, r, col, alpha=1.0):
        self.ell(cx, cy, r, r, col, 0.0, alpha)

    def ring(self, cx, cy, r, wdt, col, a0=0.0, a1=2 * math.pi):
        steps = max(8, int(abs(a1 - a0) * r / 3))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circ(cx + r * math.cos(a), cy + r * math.sin(a), wdt / 2, col)

    def line(self, x1, y1, x2, y2, wdt, col):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.circ(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, wdt / 2, col)

    def curve(self, pts, wdt, col):
        # Catmull-Rom spline through pts, stamped as a thick line.
        p = [pts[0]] + list(pts) + [pts[-1]]
        for i in range(len(p) - 3):
            for j in range(24):
                t = j / 24; t2, t3 = t * t, t * t * t
                xy = []
                for k in range(2):
                    xy.append(0.5 * ((2 * p[i + 1][k]) +
                              (-p[i][k] + p[i + 2][k]) * t +
                              (2 * p[i][k] - 5 * p[i + 1][k] + 4 * p[i + 2][k] - p[i + 3][k]) * t2 +
                              (-p[i][k] + 3 * p[i + 1][k] - 3 * p[i + 2][k] + p[i + 3][k]) * t3))
                self.circ(xy[0], xy[1], wdt / 2, col)

    def rrect(self, x, y, w, h, r, col):
        pts = []
        for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                           (x + r, y + h - r, 90), (x + r, y + r, 180)):
            for i in range(9):
                a = math.radians(a0 + 90 * i / 8)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(pts, col)

    def tri(self, a, b, c, col):
        self.poly([a, b, c], col)

    def star(self, cx, cy, r, col, rot=-math.pi / 2):
        pts = []
        for i in range(10):
            rr = r if i % 2 == 0 else r * 0.45
            a = rot + math.pi * i / 5
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        self.poly(pts, col)

    def leaf(self, cx, cy, ln, wd, ang, col):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((cx + math.cos(ang) * ln * (t - 0.5) -
                        math.sin(ang) * wd * math.sin(math.pi * t),
                        cy + math.sin(ang) * ln * (t - 0.5) +
                        math.cos(ang) * wd * math.sin(math.pi * t)))
        for i in range(24, -1, -1):
            t = i / 24
            pts.append((cx + math.cos(ang) * ln * (t - 0.5) +
                        math.sin(ang) * wd * math.sin(math.pi * t),
                        cy + math.sin(ang) * ln * (t - 0.5) -
                        math.cos(ang) * wd * math.sin(math.pi * t)))
        self.poly(pts, col)

    def save(self, path):
        raw = bytearray()
        src = self.buf
        for y in range(W):
            raw.append(0)
            r0 = (2 * y) * N * 3; r1 = r0 + N * 3
            for x in range(W):
                i = r0 + 6 * x; j = r1 + 6 * x
                raw += bytes(((src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2,
                              (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4]) >> 2,
                              (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5]) >> 2))
        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
        png = (b"\x89PNG\r\n\x1a\n" +
               chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)) +
               chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
               chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)
        return len(png)

# Palette: cosy living room, late-afternoon light.
WALL   = (246, 226, 196); WALL_D = (232, 204, 168)
FLOOR  = (176, 124, 82);  FLOOR_D = (146, 100, 64)
RUG    = (178, 62, 58);   RUG_D  = (148, 46, 46);  CREAM = (250, 240, 220)
INK    = (58, 42, 38)
FUR    = (240, 150, 62);  FUR_D  = (214, 116, 42); FUR_L = (252, 196, 128)
PINK   = (244, 150, 150)
SOIL   = (84, 58, 40);    SOIL_D = (62, 42, 28)
POT    = (196, 96, 62);   POT_D  = (160, 72, 44)
LEAF   = (74, 150, 84);   LEAF_D = (52, 118, 64)
COFFEE = (96, 58, 34);    MUG    = (58, 128, 160)
YELLOW = (250, 204, 52)

def paw(c, x, y, s, ang, col):
    """One muddy paw print: main pad plus four toe beans."""
    ca, sa = math.cos(ang), math.sin(ang)
    def rot(dx, dy):
        return x + dx * ca - dy * sa, y + dx * sa + dy * ca
    px, py = rot(0, 6 * s)
    c.ell(px, py, 13 * s, 10 * s, col, ang)
    for dx, dy in ((-15, -6), (-5, -12), (6, -12), (15, -6)):
        px, py = rot(dx * s, dy * s)
        c.ell(px, py, 5.5 * s, 7 * s, col, ang)

def evidence_tent(c, x, y, s=1.0):
    """Plain yellow evidence marker tent (no numbers: wordless scene)."""
    c.ell(x, y + 34 * s, 34 * s, 7 * s, (0, 0, 0), 0, 0.16)
    c.poly([(x - 32 * s, y + 34 * s), (x - 4 * s, y - 30 * s),
            (x + 8 * s, y - 30 * s), (x + 20 * s, y + 34 * s)], YELLOW)
    c.poly([(x + 8 * s, y - 30 * s), (x + 20 * s, y + 34 * s),
            (x + 36 * s, y + 34 * s)], shade(YELLOW, 0.78))
    c.circ(x - 4 * s, y + 2 * s, 8 * s, INK)
    c.circ(x - 4 * s, y + 2 * s, 4.5 * s, YELLOW)

def room(c):
    c.grad(0, 0, W, 700, WALL, WALL_D)
    # Wallpaper dots, quiet pattern.
    for gy in range(46, 680, 92):
        for gx in range(46 + (46 if (gy // 92) % 2 else 0), 1024, 92):
            c.circ(gx, gy, 5, mix(WALL, WALL_D, 0.75))
    # Window with afternoon sky, left; curtains tied back.
    c.rrect(58, 62, 300, 400, 14, (122, 88, 62))
    c.grad(78, 82, 260, 360, (168, 214, 238), (226, 242, 248))
    c.circ(282, 150, 34, (255, 222, 110))                    # sun
    for cx, cy, r in ((140, 160, 30), (178, 148, 38), (216, 162, 28),
                       (128, 330, 24), (162, 320, 30)):
        c.ell(cx, cy, r, r * 0.55, (252, 252, 250))
    c.rect(198, 82, 12, 360, (122, 88, 62))
    c.rect(78, 252, 260, 12, (122, 88, 62))
    for sx in (58, 318):                                     # curtains
        c.poly([(sx, 52), (sx + 40, 52), (sx + 30, 300), (sx + 44, 452),
                (sx + 6, 452), (sx + 16, 300)], (196, 84, 84))
        c.ell(sx + 24, 306, 22, 10, (160, 62, 62))
    c.rect(44, 452, 328, 18, (140, 102, 70))                  # sill
    # A second, still-upright plant on the sill: the survivor.
    c.poly([(118, 452), (128, 404), (176, 404), (186, 452)], (84, 140, 150))
    c.rect(122, 392, 60, 16, (66, 116, 126))
    for ang, ln in ((-2.2, 78), (-1.7, 96), (-1.2, 88), (-0.8, 70)):
        c.leaf(152 + math.cos(ang) * ln / 2, 392 + math.sin(ang) * ln / 2,
               ln, 15, ang, LEAF)
    # Picture frames on the wall, one knocked crooked by the incident.
    c.rrect(470, 96, 150, 118, 8, (122, 88, 62))
    c.rect(484, 110, 122, 90, (214, 232, 226))
    c.circ(528, 146, 20, (255, 210, 96))
    c.poly([(484, 200), (536, 152), (574, 186), (606, 160), (606, 200)], LEAF_D)
    c.poly([(688, 128), (812, 104), (832, 208), (708, 232)], (122, 88, 62))
    c.poly([(702, 140), (800, 122), (814, 196), (716, 214)], (246, 226, 210))
    c.ell(758, 168, 30, 22, FUR, -0.18)                      # portrait of the suspect
    c.tri((736, 152), (742, 128), (756, 148), FUR)
    c.tri((766, 146), (784, 126), (786, 152), FUR)
    c.circ(748, 166, 4, INK); c.circ(770, 162, 4, INK)
    # Shelf with books and a vase that somehow survived.
    c.rect(856, 250, 150, 14, (140, 102, 70))
    for i, col in enumerate(((178, 62, 58), (58, 128, 160), (240, 180, 70),
                             (96, 160, 110), (150, 96, 170))):
        c.rect(864 + i * 22, 196 + (i % 2) * 8, 18, 54 - (i % 2) * 8, col)
    c.ell(978, 222, 17, 28, (84, 140, 150))
    c.rect(970, 188, 16, 14, (84, 140, 150))
    # Floor boards and the big rug the crime happened on.
    c.grad(0, 700, W, 324, FLOOR, FLOOR_D)
    for fx in range(0, 1025, 128):
        c.line(fx, 700, fx - 60, 1024, 4, shade(FLOOR, 0.82))
    c.rect(0, 692, W, 12, (196, 160, 120))                    # skirting
    c.ell(512, 884, 478, 128, RUG_D)
    c.ell(512, 878, 462, 120, RUG)
    c.ell(512, 878, 398, 96, mix(RUG, CREAM, 0.16))
    c.ell(512, 878, 330, 74, RUG)
    for i in range(28):                                      # rug border diamonds
        a = 2 * math.pi * i / 28
        x, y = 512 + 430 * math.cos(a), 878 + 107 * math.sin(a)
        c.poly([(x, y - 9), (x + 9, y), (x, y + 9), (x - 9, y)], CREAM)

def mess(c):
    """The crime scene itself: pot, soil, plant, coffee, shards, prints."""
    # Coffee puddle spreading from the tipped mug (left foreground).
    c.ell(196, 946, 168, 40, COFFEE)
    c.ell(120, 928, 96, 28, shade(COFFEE, 1.18))
    c.ell(300, 958, 82, 24, shade(COFFEE, 0.9))
    for x, y, r in ((64, 966, 10), (356, 930, 8), (388, 956, 6), (96, 900, 7)):
        c.ell(x, y, r, r * 0.5, COFFEE)
    c.ell(190, 940, 90, 16, mix(COFFEE, CREAM, 0.35))        # milky swirl
    # Tipped mug on its side, handle up, last drops escaping.
    c.poly([(150, 872), (252, 846), (282, 922), (182, 950)], MUG)
    c.ell(266, 884, 20, 40, shade(MUG, 0.72), 0.35)          # mug mouth
    c.ell(266, 884, 13, 30, COFFEE, 0.35)
    c.ring(168, 902, 30, 13, MUG, math.pi * 0.55, math.pi * 1.55)
    c.poly([(176, 884), (232, 868), (240, 892), (186, 908)], CREAM)  # stripe
    # Soil spill: a fat fan pouring out of the overturned pot.
    c.ell(742, 922, 238, 58, SOIL)
    c.ell(660, 904, 150, 42, shade(SOIL, 1.16))
    c.ell(852, 946, 140, 38, SOIL_D)
    for x, y, r in ((560, 940, 26), (618, 966, 20), (906, 906, 22),
                    (952, 950, 16), (700, 972, 18), (520, 906, 14)):
        c.ell(x, y, r, r * 0.55, SOIL_D)
    for x, y in ((620, 916), (700, 938), (790, 912), (846, 940), (668, 956),
                 (760, 962), (884, 928), (586, 944)):        # soil crumbs
        c.circ(x, y, 6, mix(SOIL, CREAM, 0.25))
    # The fallen plant, roots up, leaves sprawled in defeat.
    c.curve([(812, 884), (768, 852), (716, 858), (676, 884)], 13, LEAF_D)
    for ang, ln, col in ((-2.9, 120, LEAF), (-2.4, 140, LEAF_D), (-1.9, 128, LEAF),
                         (-1.4, 104, LEAF_D), (3.0, 96, LEAF), (-0.9, 84, LEAF)):
        bx, by = 724 + math.cos(ang) * 30, 866 + math.sin(ang) * 18
        c.leaf(bx + math.cos(ang) * ln / 2, by + math.sin(ang) * ln / 2,
               ln, 24, ang, col)
        c.line(bx, by, bx + math.cos(ang) * ln * 0.92,
               by + math.sin(ang) * ln * 0.92, 4, LEAF_D)
    for i in range(7):                                       # exposed roots
        a = -0.5 + i * 0.28
        c.curve([(826, 892), (826 + 34 * math.cos(a), 892 + 22 * math.sin(a)),
                 (826 + 62 * math.cos(a + 0.3), 900 + 34 * math.sin(a))],
                5, (196, 168, 128))
    # Overturned terracotta pot on its side, rim toward viewer.
    c.poly([(806, 820), (948, 776), (972, 884), (830, 928)], POT)
    c.poly([(806, 820), (948, 776), (958, 812), (820, 856)], shade(POT, 1.14))
    c.ell(962, 830, 34, 58, POT_D, 0.28)                      # pot base
    c.ell(818, 874, 30, 56, shade(POT, 1.2), 0.28)           # rim
    c.ell(818, 874, 20, 44, SOIL_D, 0.28)                     # dark mouth
    c.line(846, 838, 934, 806, 7, POT_D)                      # crack
    c.line(888, 822, 906, 856, 6, POT_D)
    # Broken shards scattered around.
    for pts in ([(742, 968), (786, 950), (800, 978), (756, 986)],
                [(918, 968), (958, 956), (966, 984), (928, 990)],
                [(646, 878), (680, 868), (686, 890), (654, 896)],
                [(872, 884), (900, 900), (882, 918), (856, 902)]):
        c.poly(pts, POT)
        c.poly([pts[0], pts[1], pts[2]], shade(POT, 1.18))
    # Muddy paw-print trail: from the pot, straight to the suspect.
    trail = [(688, 896, 1.0, -1.9), (626, 922, 0.95, -1.6), (566, 904, 0.95, -1.95),
             (512, 928, 0.9, -1.65), (470, 906, 0.85, -1.9)]
    for x, y, s, a in trail:
        paw(c, x, y, s, a, SOIL_D)
    paw(c, 330, 918, 0.8, -2.2, COFFEE)                       # coffee prints too
    paw(c, 382, 890, 0.8, -1.8, COFFEE)
    # Evidence tents marking each clue.
    evidence_tent(c, 596, 920, 1.0)
    evidence_tent(c, 934, 902, 0.85)
    evidence_tent(c, 128, 884, 0.9)

def cat(c):
    """The suspect: sitting tall, chin high, eyes shut in innocence.
    Soil on one paw, a leaf on the head, coffee on the whiskers."""
    cx = 404
    c.ell(cx + 6, 884, 168, 30, (0, 0, 0), 0, 0.18)          # shadow
    # Tail curled around the side, tip twitching with guilt.
    c.curve([(cx + 118, 856), (cx + 196, 862), (cx + 224, 816),
             (cx + 196, 782)], 44, FUR)
    c.curve([(cx + 196, 782), (cx + 182, 756), (cx + 196, 734)], 38, FUR_D)
    for tx, ty in ((cx + 206, 830), (cx + 214, 800)):         # tail stripes
        c.line(tx - 14, ty + 10, tx + 14, ty - 12, 10, FUR_D)
    # Haunches and proud upright body.
    c.ell(cx - 96, 800, 78, 88, FUR, 0.25)
    c.ell(cx + 96, 800, 78, 88, FUR, -0.25)
    c.ell(cx, 700, 122, 176, FUR)
    c.ell(cx, 736, 76, 128, FUR_L)                            # cream chest
    for i, yy in enumerate((596, 640, 684)):                  # chest fluff scallops
        c.ell(cx - 30 + (i % 2) * 60, yy, 34, 20, FUR_L)
    for sx in (-1, 1):                                        # flank stripes
        for yy in (640, 692, 744):
            c.curve([(cx + sx * 112, yy), (cx + sx * 84, yy + 12),
                     (cx + sx * 58, yy + 6)], 11, FUR_D)
    # Front legs straight as pillars of innocence; paws side by side.
    for sx in (-1, 1):
        c.rrect(cx + sx * 52 - 26, 716, 52, 152, 24, FUR)
        c.ell(cx + sx * 52, 872, 40, 22, FUR_L)
        for tx in (-14, 0, 14):
            c.line(cx + sx * 52 + tx, 858, cx + sx * 52 + tx, 876, 4, FUR_D)
    # Right paw is caked in soil. The cat has not noticed. Allegedly.
    c.ell(cx + 52, 874, 38, 20, SOIL)
    for x, y, r in ((cx + 30, 862, 9), (cx + 58, 856, 7), (cx + 76, 868, 8),
                    (cx + 44, 884, 6)):
        c.circ(x, y, r, SOIL_D)
    c.ell(cx - 118, 868, 44, 22, FUR_L)                       # back feet peeking out
    c.ell(cx + 122, 868, 44, 22, FUR_L)
    # Head held high, chin lifted toward the ceiling.
    hy = 470
    c.tri((cx - 108, hy - 58), (cx - 96, hy - 168), (cx - 30, hy - 104), FUR)
    c.tri((cx + 108, hy - 58), (cx + 96, hy - 168), (cx + 30, hy - 104), FUR)
    c.tri((cx - 92, hy - 76), (cx - 88, hy - 138), (cx - 48, hy - 100), PINK)
    c.tri((cx + 92, hy - 76), (cx + 88, hy - 138), (cx + 48, hy - 100), PINK)
    c.ell(cx, hy, 128, 112, FUR)
    c.ell(cx, hy + 52, 82, 58, FUR_L)                         # muzzle
    for dx in (-44, -16, 16, 44):                             # forehead stripes
        c.line(cx + dx, hy - 104, cx + dx * 0.8, hy - 66, 10, FUR_D)
    for sx in (-1, 1):                                        # cheek stripes
        c.line(cx + sx * 120, hy + 6, cx + sx * 88, hy + 16, 9, FUR_D)
        c.line(cx + sx * 116, hy + 40, cx + sx * 86, hy + 44, 9, FUR_D)
    # Eyes serenely closed: the face of a cat that did NOTHING.
    for sx in (-1, 1):
        c.ring(cx + sx * 52, hy - 18, 26, 9, INK,
               math.pi * 0.12, math.pi * 0.88)
        c.line(cx + sx * 80, hy - 34, cx + sx * 62, hy - 44, 7, INK)  # brow
    # Nose, tiny smug mouth, one fang of confidence.
    c.poly([(cx - 15, hy + 30), (cx + 15, hy + 30), (cx, hy + 46)], PINK)
    c.curve([(cx, hy + 46), (cx - 4, hy + 60), (cx - 26, hy + 62),
             (cx - 40, hy + 52)], 6, INK)
    c.curve([(cx, hy + 46), (cx + 6, hy + 62), (cx + 30, hy + 62),
             (cx + 44, hy + 50)], 6, INK)
    c.tri((cx + 30, hy + 60), (cx + 42, hy + 58), (cx + 36, hy + 78), CREAM)
    # Whiskers, the right ones dipped in coffee.
    for sx in (-1, 1):
        for dy, tilt in ((-6, -16), (8, 0), (22, 16)):
            col = COFFEE if sx > 0 else (252, 248, 240)
            c.curve([(cx + sx * 58, hy + 34 + dy),
                     (cx + sx * 128, hy + 30 + dy + tilt * 0.4),
                     (cx + sx * 196, hy + 26 + dy + tilt)], 5, col)
    # Blush of pure innocence.
    c.ell(cx - 88, hy + 34, 24, 13, PINK, 0, 0.55)
    c.ell(cx + 88, hy + 34, 24, 13, PINK, 0, 0.55)
    # A leaf landed on the head during the incident. Still there.
    c.leaf(cx + 58, hy - 128, 84, 20, -0.7, LEAF)
    c.line(cx + 30, hy - 104, cx + 88, hy - 152, 4, LEAF_D)
    c.circ(cx - 70, hy - 96, 8, SOIL)                         # soil smudge
    c.circ(cx - 56, hy - 84, 5, SOIL_D)
    # Sparkles of virtue around the halo of innocence.
    for x, y, r in ((cx - 196, hy - 120, 17), (cx + 206, hy - 84, 13),
                    (cx - 222, hy + 30, 11), (cx + 188, hy + 96, 10)):
        c.star(x, y, r, YELLOW)
    for i in range(41):                                       # tilted halo of innocence
        a = 2 * math.pi * i / 40
        c.circ(cx + 66 * math.cos(a), hy - 188 + 17 * math.sin(a), 6, YELLOW)

def main():
    c = Canvas()
    room(c)
    mess(c)
    cat(c)
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    print("wrote", out, c.save(out), "bytes")

if __name__ == "__main__":
    main()
