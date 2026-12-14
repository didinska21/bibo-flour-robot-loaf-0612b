#!/usr/bin/env python3
"""Bibo the flour-dusted kitchen robot, proudly presenting a giant loaf.

Pure standard library. Renders at 2048x2048 (supersampling) and box-downsamples
to a 1024x1024 PNG written to /output/entry.png. No PIL, no randomness from
the clock: every speckle comes from a fixed-seed LCG, so the image is
byte-for-byte deterministic.
"""

import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
OUT = 1024
W = H = OUT * SS       # internal canvas: 2048x2048

fb = bytearray(W * H * 3)

# ---------------------------------------------------------------- palette
INK      = (91, 52, 35)     # warm brown outline
CREAM    = (255, 243, 219)  # robot shell
CREAM_SH = (240, 214, 175)  # robot shading
APRON    = (255, 252, 245)
TEAL     = (23, 63, 63)     # face screen
TEAL_LT  = (47, 122, 114)
AMBER    = (255, 176, 32)
AMBER_DK = (217, 119, 6)
PINK     = (255, 138, 128)
CRUST    = (201, 123, 53)
CRUST_DK = (156, 84, 32)
CRUST_LT = (232, 168, 86)
SCORE    = (255, 236, 196)
WOOD     = (176, 116, 64)
WOOD_DK  = (133, 82, 42)
WOOD_LT  = (205, 152, 92)
TERRA    = (199, 84, 52)
WHITE    = (255, 255, 255)


# ---------------------------------------------------------------- helpers
def _span(y, x0, x1, color, alpha=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    base = y * W * 3
    if alpha >= 255:
        seg = bytes(color) * (x1 - x0 + 1)
        fb[base + x0 * 3: base + (x1 + 1) * 3] = seg
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = color
        i = base + x0 * 3
        for _ in range(x0, x1 + 1):
            fb[i]     = int(fb[i]     * ia + r * a)
            fb[i + 1] = int(fb[i + 1] * ia + g * a)
            fb[i + 2] = int(fb[i + 2] * ia + b * a)
            i += 3


def ellipse(cx, cy, rx, ry, color, alpha=255):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0, y1 = int(cy - ry), int(cy + ry)
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry if ry else 0.0
        if abs(t) > 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        _span(y, int(cx - dx), int(cx + dx), color, alpha)


def ellipse_ol(cx, cy, rx, ry, color, ol=INK, ow=5, alpha=255):
    ellipse(cx, cy, rx + ow, ry + ow, ol, alpha)
    ellipse(cx, cy, rx, ry, color, alpha)


def rrect(x, y, w, h, r, color, alpha=255):
    x, y, w, h, r = x * SS, y * SS, w * SS, h * SS, r * SS
    for yy in range(int(y), int(y + h) + 1):
        dy = 0
        if yy < y + r:
            dy = (y + r) - yy
        elif yy > y + h - r:
            dy = yy - (y + h - r)
        inset = 0
        if dy > 0:
            inset = r - math.sqrt(max(0.0, r * r - dy * dy))
        _span(yy, int(x + inset), int(x + w - inset), color, alpha)


def rrect_ol(x, y, w, h, r, color, ol=INK, ow=5, alpha=255):
    rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, ol, alpha)
    rrect(x, y, w, h, r, color, alpha)


def poly(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, int(xs[i]), int(xs[i + 1]), color, alpha)


def capsule(x1, y1, x2, y2, width, color, alpha=255):
    x1, y1, x2, y2 = x1 * SS, y1 * SS, x2 * SS, y2 * SS
    r = width * SS / 2.0
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for y in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
        # scanline vs thick segment: sample the row's x-extent by walking
        # the projection; cheap enough at this canvas size via span tests
        # on candidate endpoints, so instead do a bounded per-pixel test.
        xa = int(min(x1, x2) - r)
        xb = int(max(x1, x2) + r)
        run = None
        for x in range(xa, xb + 1):
            t = ((x - x1) * dx + (y - y1) * dy) / length2
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            px, py = x1 + t * dx, y1 + t * dy
            inside = (x - px) ** 2 + (y - py) ** 2 <= r * r
            if inside and run is None:
                run = x
            elif not inside and run is not None:
                _span(y, run, x - 1, color, alpha)
                run = None
        if run is not None:
            _span(y, run, xb, color, alpha)


def capsule_ol(x1, y1, x2, y2, width, color, ol=INK, ow=5, alpha=255):
    capsule(x1, y1, x2, y2, width + 2 * ow, ol, alpha)
    capsule(x1, y1, x2, y2, width, color, alpha)


def stamp(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def stroke(points, width, color, alpha=255, closed=False):
    pts = list(points)
    if closed:
        pts.append(pts[0])
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                width, color, alpha)
    for x, y in pts:
        stamp(x, y, width / 2.0, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=255):
    steps = max(12, int(abs(a1 - a0) / 4))
    pts = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    stroke(pts, width, color, alpha)


def bezier(p0, p1, p2, p3, width, color, alpha=255):
    pts = []
    for i in range(41):
        t = i / 40.0
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    stroke(pts, width, color, alpha)


def blob(control, color, alpha=255):
    """Closed Catmull-Rom spline through control points, filled."""
    pts = []
    n = len(control)
    for i in range(n):
        p0 = control[(i - 1) % n]
        p1 = control[i]
        p2 = control[(i + 1) % n]
        p3 = control[(i + 2) % n]
        for j in range(14):
            t = j / 14.0
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            pts.append((x, y))
    poly(pts, color, alpha)
    return pts


def sparkle(cx, cy, r, color, alpha=255):
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.34
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    poly(pts, color, alpha)


class LCG:
    def __init__(self, seed):
        self.s = seed

    def next(self):
        self.s = (1103515245 * self.s + 12345) & 0x7FFFFFFF
        return self.s / 0x7FFFFFFF

    def range(self, lo, hi):
        return lo + (hi - lo) * self.next()


# ---------------------------------------------------------------- scene
def background():
    top, bot = (255, 222, 178), (255, 183, 133)
    for y in range(H):
        t = y / H
        c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        _span(y, 0, W - 1, c)
    # soft light wash from the window, upper left
    ellipse(210, 250, 330, 300, (255, 240, 200), alpha=70)
    ellipse(210, 250, 210, 190, (255, 246, 214), alpha=70)
    # faint tile dots on the wall, kept very quiet
    for gy in range(120, 900, 92):
        for gx in range(70 + (46 if (gy // 92) % 2 else 0), 990, 92):
            stamp(gx, gy, 5, (255, 205, 160), alpha=90)


def window():
    # frame + glowing panes, upper left
    rrect_ol(46, 66, 238, 316, 26, (255, 241, 199), ow=7)
    # sun and soft hills inside
    ellipse(128, 168, 46, 46, (255, 205, 92))
    ellipse(128, 168, 64, 64, (255, 214, 120), alpha=90)
    blob([(52, 330), (130, 282), (210, 318), (282, 292), (282, 378), (52, 378)],
         (250, 190, 128), alpha=160)
    # pane cross
    capsule(165, 72, 165, 376, 13, INK)
    capsule(52, 224, 278, 224, 13, INK)
    # terracotta curtain scallops along the top
    for i in range(5):
        ellipse(72 + i * 47, 82, 30, 26, TERRA)
    rrect(46, 58, 238, 26, 12, TERRA)
    stroke([(46, 84), (284, 84)], 6, INK)


def shelf():
    # one small shelf, upper right: three jars and a plant, nothing more
    jars = [(838, 128, 46, 78, (250, 226, 190), TERRA),
            (896, 108, 52, 98, (255, 240, 210), TEAL_LT),
            (958, 138, 42, 68, (248, 214, 170), AMBER_DK)]
    for x, y, w, h, fill, lid in jars:
        rrect_ol(x, y, w, h, 12, fill, ow=4)
        rrect(x - 3, y - 16, w + 6, 20, 8, lid)
        ellipse(x + w / 2, y + h * 0.62, w * 0.3, h * 0.26, WHITE, alpha=110)
    # little plant pot at the shelf's left end
    poly([(782, 176), (824, 176), (816, 210), (790, 210)], TERRA)
    stroke([(782, 176), (824, 176), (816, 210), (790, 210)], 5, INK, closed=True)
    for dx, dy in [(-16, -34), (0, -46), (17, -32)]:
        capsule(803, 178, 803 + dx, 178 + dy, 9, (86, 150, 92))
        ellipse(803 + dx, 174 + dy, 13, 9, (104, 172, 106))
    # shelf board
    rrect_ol(766, 208, 238, 20, 8, WOOD, ow=4)
    capsule(786, 228, 786, 252, 10, WOOD_DK)
    capsule(980, 228, 980, 252, 10, WOOD_DK)


def counter():
    rrect(-10, 922, 1044, 112, 6, WOOD)
    capsule(0, 924, 1024, 924, 10, WOOD_LT)
    capsule(0, 926, 1024, 926, 5, INK)
    for x in range(90, 1024, 150):
        capsule(x, 952, x + 84, 952, 6, WOOD_DK, alpha=120)
    # small flour bowl, lower left; flour pile, lower right
    ellipse(128, 946, 86, 20, INK, alpha=60)
    blob([(56, 902), (200, 902), (182, 950), (74, 950)], TEAL_LT)
    stroke([(56, 902), (200, 902), (182, 950), (74, 950)], 6, INK, closed=True)
    ellipse(128, 900, 72, 17, WHITE)
    ellipse(128, 892, 40, 15, WHITE)
    blob([(812, 948), (862, 906), (918, 948)], WHITE)
    ellipse(865, 950, 78, 13, WHITE, alpha=200)
    stamp(800, 940, 7, WHITE, alpha=200)
    stamp(934, 936, 6, WHITE, alpha=200)


def loaf_and_board():
    # ---- board: long wooden board tilted downhill to the right
    board = [(138, 452), (902, 512), (890, 552), (150, 492)]
    poly([(x, y + 14) for x, y in board], INK, alpha=70)      # soft shadow
    poly(board, WOOD)
    stroke(board, 9, INK, closed=True)
    # wood grain following the tilt
    for t in (0.32, 0.58, 0.82):
        y1 = 452 + 40 * t
        y2 = 512 + 40 * t
        capsule(176, y1, 866, y2, 6, WOOD_DK, alpha=130)
    ellipse(196, 476, 13, 9, WOOD_DK)                          # knot
    ellipse(196, 476, 6, 4, WOOD_LT)
    # handle hole at the high (left) end
    ellipse(168, 466, 11, 8, (255, 214, 170))
    stroke([(157, 466), (179, 466)], 4, INK)

    # ---- the loaf: giant, lopsided, sagging over the low end
    shape = [
        (252, 452), (232, 356), (262, 262), (356, 192), (492, 158),
        (628, 168), (748, 214), (836, 292), (878, 386), (866, 478),
        (806, 528), (736, 512), (694, 470), (604, 478), (478, 472),
        (356, 470), (288, 466),
    ]
    # contact shadow where the loaf's weight meets the board
    ellipse(548, 478, 300, 26, INK, alpha=80)
    # outline pass: same blob nudged outward via a darker underlay
    cx, cy = 552, 332
    under = [(cx + (x - cx) * 1.022, cy + (y - cy) * 1.045) for x, y in shape]
    blob(under, INK)
    pts = blob(shape, CRUST)
    # baked shading: darker belly, lighter crown
    blob([(306, 462), (478, 480), (664, 484), (800, 512), (848, 464),
          (700, 446), (480, 442), (334, 440)], CRUST_DK, alpha=120)
    blob([(306, 272), (428, 196), (562, 180), (688, 208), (638, 258),
          (472, 256), (356, 298)], CRUST_LT, alpha=130)
    # sagging fold creases on the drooping right cheek
    arc(802, 410, 54, 72, -58, 96, 8, CRUST_DK, alpha=170)
    arc(756, 422, 45, 58, -52, 92, 7, CRUST_DK, alpha=140)
    arc(706, 448, 38, 40, -40, 90, 6, CRUST_DK, alpha=110)
    # cream scoring: wide leaf-shaped slashes that open along the dome
    slashes = [((348, 312), (438, 236)), ((482, 282), (578, 202)),
               ((616, 292), (706, 224))]
    for (x1, y1), (x2, y2) in slashes:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        # shadow lip under each slash
        blob([(x1, y1 + 10), (mx - 6, my - 22), (x2, y2 + 10),
              (mx + 16, my + 26)], CRUST_DK, alpha=200)
        blob([(x1, y1), (mx - 8, my - 30), (x2, y2), (mx + 14, my + 18)],
             SCORE)
        bezier((x1 + 12, y1 - 4), (mx, my - 14), (mx + 8, my + 2),
               (x2 - 12, y2 + 4), 6, (238, 205, 150))
    # flour dusting: pale patches + speckles on the crown
    rng = LCG(20261214)
    for _ in range(9):
        x = rng.range(300, 760)
        y = rng.range(185, 300)
        ellipse(x, y, rng.range(26, 58), rng.range(10, 20), WHITE, alpha=64)
    for _ in range(130):
        x = rng.range(270, 836)
        # dusting settles on the crown, thinning toward the belly
        y = 176 + 250 * (rng.next() ** 1.7)
        if ((x - 552) / 318) ** 2 + ((y - 330) / 168) ** 2 < 0.92:
            stamp(x, y, rng.range(2.0, 4.6), WHITE, alpha=165)
    # steam curls
    for x, sway in [(420, -26), (552, 22), (676, -18)]:
        bezier((x, 138), (x + sway, 104), (x - sway, 82), (x + sway * 0.6, 48),
               15, WHITE, alpha=150)
    # sparkles of triumph
    sparkle(150, 430, 22, AMBER)
    sparkle(932, 368, 24, AMBER)
    sparkle(716, 96, 17, (255, 205, 92))
    return pts


def robot():
    # ---- arms first (behind head/body), raised to grip the board
    # left arm: shoulder -> elbow -> hand under the board's high end
    capsule_ol(312, 786, 182, 700, 58, CREAM, ow=6)
    capsule_ol(182, 700, 262, 478, 54, CREAM, ow=6)
    # right arm: long reach up to the board's low end
    capsule_ol(522, 786, 696, 692, 58, CREAM, ow=6)
    capsule_ol(696, 692, 752, 530, 54, CREAM, ow=6)
    # teal elbow joints
    ellipse_ol(182, 700, 34, 34, TEAL_LT, ow=5)
    ellipse_ol(696, 692, 34, 34, TEAL_LT, ow=5)
    stamp(182, 700, 11, AMBER)
    stamp(696, 692, 11, AMBER)
    # mitten hands gripping under the board, finger bumps over its edge
    ellipse_ol(266, 484, 40, 34, CREAM, ow=6)
    ellipse_ol(756, 540, 40, 34, CREAM, ow=6)
    for hx, hy in [(238, 458), (268, 466), (296, 474),
                   (728, 514), (758, 522), (786, 530)]:
        ellipse_ol(hx, hy, 13, 12, CREAM, ow=4)

    # ---- body + apron
    blob([(272, 928), (264, 812), (306, 740), (528, 740), (570, 812),
          (562, 928)], CREAM)
    stroke([(272, 928), (264, 812), (306, 740), (528, 740), (570, 812),
            (562, 928)], 8, INK, closed=True)
    # apron: white bib trapezoid with outlined straps and a pocket
    poly([(338, 764), (496, 764), (532, 928), (302, 928)], APRON)
    stroke([(338, 764), (496, 764), (532, 928), (302, 928)], 7, INK, closed=True)
    capsule(320, 848, 514, 848, 9, (232, 220, 200))     # waist tie line
    rrect_ol(378, 862, 78, 56, 12, (255, 248, 232), ow=5)
    arc(417, 888, 24, 16, 15, 165, 6, TEAL_LT)          # pocket stitch smile
    # terracotta neckerchief, worn over the apron bib so it stays visible
    poly([(362, 772), (472, 772), (417, 840)], TERRA)
    stroke([(362, 772), (472, 772), (417, 840)], 6, INK, closed=True)
    ellipse_ol(417, 772, 18, 15, TERRA, ow=5)

    # ---- head
    ellipse_ol(228, 642, 40, 46, TEAL_LT, ow=6)         # ear caps
    ellipse_ol(606, 642, 40, 46, TEAL_LT, ow=6)
    stamp(228, 642, 15, AMBER)
    stamp(606, 642, 15, AMBER)
    rrect_ol(240, 518, 354, 244, 84, CREAM, ow=7)
    # soft cheek shading + flour dust on the shell
    ellipse(292, 724, 52, 30, CREAM_SH, alpha=120)
    ellipse(548, 724, 52, 30, CREAM_SH, alpha=120)
    # face screen
    rrect_ol(278, 552, 278, 184, 62, TEAL, ol=(14, 42, 42), ow=5)
    poly([(316, 556), (404, 556), (344, 732), (292, 700)], WHITE, alpha=26)

    # ---- THE one eye: big amber, squinting proudly, glancing up at the loaf
    ellipse(438, 620, 98, 78, AMBER, alpha=52)          # glow halo
    ellipse(438, 620, 78, 60, AMBER, alpha=70)
    ellipse_ol(438, 622, 64, 36, AMBER, ol=AMBER_DK, ow=4)
    ellipse(466, 616, 22, 25, (64, 36, 10))             # pupil, up-right
    stamp(476, 606, 9, WHITE)                           # highlight
    stamp(454, 628, 5, WHITE, alpha=220)
    # proud squint: narrow almond, heavy upper lid line, lifted lower lid
    arc(438, 620, 65, 38, 196, 344, 13, (255, 214, 130))
    arc(438, 634, 55, 30, 22, 158, 9, AMBER_DK, alpha=200)

    # hopeful smile below the eye, a little lopsided toward the loaf
    arc(436, 682, 42, 30, 18, 158, 11, (168, 240, 214))
    stamp(478, 694, 7, (168, 240, 214))
    # blush, bright enough to read on the teal screen
    ellipse(326, 682, 27, 14, (255, 150, 140), alpha=205)
    ellipse(532, 682, 27, 14, (255, 150, 140), alpha=205)

    # ---- flour splatter: head, apron, arms
    rng = LCG(77031)
    spots = [(282, 542, 10), (560, 540, 9), (584, 700, 10),
             (356, 806, 15), (478, 796, 12), (402, 912, 11),
             (330, 884, 10), (500, 884, 11), (206, 660, 9), (672, 676, 10)]
    for x, y, r in spots:
        for _ in range(6):
            stamp(x + rng.range(-r, r), y + rng.range(-r * 0.6, r * 0.6),
                  rng.range(3, r * 0.55), WHITE, alpha=215)
    # falling flour dust around the board
    for _ in range(70):
        x = rng.range(150, 900)
        y = rng.range(470, 640)
        stamp(x, y, rng.range(2, 4.6), WHITE, alpha=150)


def render():
    background()
    window()
    shelf()
    counter()
    # robot shadow on the counter before the robot itself
    ellipse(418, 940, 210, 26, INK, alpha=55)
    robot()
    # counter front occludes the body's spline overshoot below the top edge
    rrect(238, 930, 364, 96, 6, WOOD)
    capsule(330, 952, 414, 952, 6, WOOD_DK, alpha=120)
    ellipse(418, 942, 200, 20, INK, alpha=45)
    loaf_and_board()
    # hands re-grip over the board edge so the hold reads clearly
    for hx, hy in [(238, 458), (268, 466), (296, 474),
                   (728, 514), (758, 522), (786, 530)]:
        ellipse_ol(hx, hy, 13, 12, CREAM, ow=4)


# ---------------------------------------------------------------- output
def downsample():
    out = bytearray(OUT * OUT * 3)
    stride = W * 3
    for y in range(OUT):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * OUT * 3
        for x in range(OUT):
            i = x * 6
            j = o + x * 3
            out[j]     = (fb[r0 + i]     + fb[r0 + i + 3] +
                          fb[r1 + i]     + fb[r1 + i + 3]) >> 2
            out[j + 1] = (fb[r0 + i + 1] + fb[r0 + i + 4] +
                          fb[r1 + i + 1] + fb[r1 + i + 4]) >> 2
            out[j + 2] = (fb[r0 + i + 2] + fb[r0 + i + 5] +
                          fb[r1 + i + 2] + fb[r1 + i + 5]) >> 2
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = OUT * 3
    for y in range(OUT):
        raw.append(0)  # filter: none
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    render()
    pixels = downsample()
    os.makedirs("/output", exist_ok=True)
    size = write_png("/output/entry.png", pixels)
    print(f"wrote /output/entry.png {OUT}x{OUT} {size} bytes")


if __name__ == "__main__":
    main()
