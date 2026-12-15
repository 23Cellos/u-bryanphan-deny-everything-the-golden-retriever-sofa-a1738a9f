#!/usr/bin/env python3
"""Deny Everything: The Golden Retriever Sofa Cushion Contest.

Draws one editorial cartoon (1024x1024 PNG) with the Python standard
library only: a golden retriever sits statue-proud in the middle of a
burst sofa cushion, white fluff everywhere, giving a sideways,
innocent glance while insisting "IT WASN'T ME."

Run as:  python3 -P -s main.py            -> /output/entry.png
         python3 -P -s main.py other.png  -> other.png (local testing)
"""

import math
import os
import struct
import sys
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor for anti-aliased edges

# --- limited, punchy editorial palette -------------------------------------
INK = (46, 32, 24)          # dark brown outlines / lettering
WALL = (169, 220, 232)      # pale sky wall
HALO = (255, 233, 168)      # pale sun disc behind the dog
FLOOR = (184, 106, 68)      # warm floorboards
FLOOR_LINE = (146, 76, 42)
SOFA = (21, 145, 129)       # teal sofa
SOFA_LIGHT = (26, 154, 137)
SOFA_DARK = (14, 110, 100)
CRATER = (107, 74, 47)      # shadow inside the burst cushion
GOLD = (240, 172, 62)       # golden retriever coat
GOLD_DEEP = (217, 142, 43)  # ears / tail
GOLD_PALE = (252, 227, 184)  # muzzle / chest ruff
WHITE = (255, 255, 255)     # cushion fluff
BROWN = (122, 74, 31)       # brows


def _catmull(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    return (
        0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
               + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
               + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3),
        0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
               + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
               + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3),
    )


def smooth_closed(points, samples=8):
    """Catmull-Rom spline through a closed loop of control points."""
    pts = list(points)
    n = len(pts)
    out = []
    for i in range(n):
        p0 = pts[(i - 1) % n]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n]
        for s in range(samples):
            out.append(_catmull(p0, p1, p2, p3, s / samples))
    return out


class Canvas:
    """Tiny supersampled rasteriser: spans for polygons/ellipses/capsules."""

    def __init__(self, size, ss, bg):
        self.ss = ss
        self.w = size * ss
        self.h = size * ss
        self.buf = bytearray(bytes(bg) * (self.w * self.h))

    def _span(self, y, x0, x1, colour):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        start = (y * self.w + x0) * 3
        self.buf[start:start + (x1 - x0 + 1) * 3] = bytes(colour) * (x1 - x0 + 1)

    def polygon(self, points, colour):
        ss = self.ss
        pts = [(x * ss, y * ss) for x, y in points]
        ys = [p[1] for p in pts]
        y_lo = max(0, int(math.floor(min(ys))))
        y_hi = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if y1 == y2:
                    continue
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    nodes.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, nodes[i], nodes[i + 1], colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        ss = self.ss
        cx, cy, rx, ry = cx * ss, cy * ss, rx * ss, ry * ss
        y_lo = max(0, int(math.floor(cy - ry)))
        y_hi = min(self.h - 1, int(math.ceil(cy + ry)))
        c = bytes(colour)
        for y in range(y_lo, y_hi + 1):
            dy = (y + 0.5 - cy) / ry if ry else 1.0
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            x0 = max(0, int(math.ceil(cx - dx)))
            x1 = min(self.w - 1, int(math.floor(cx + dx)))
            if x1 < x0:
                continue
            start = (y * self.w + x0) * 3
            self.buf[start:start + (x1 - x0 + 1) * 3] = c * (x1 - x0 + 1)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def rect(self, x, y, w, h, colour):
        ss = self.ss
        for yy in range(max(0, int(y * ss)), min(self.h, int((y + h) * ss))):
            self._span(yy, x * ss, (x + w) * ss, colour)

    def rounded_rect(self, x, y, w, h, r, colour):
        ss = self.ss
        x0, y0, x1, y1, rr = x * ss, y * ss, (x + w) * ss, (y + h) * ss, r * ss
        for yy in range(max(0, int(math.floor(y0))), min(self.h, int(math.ceil(y1)))):
            yc = yy + 0.5
            inset = 0.0
            if yc < y0 + rr:
                inset = rr - math.sqrt(max(0.0, rr * rr - (yc - (y0 + rr)) ** 2))
            elif yc > y1 - rr:
                inset = rr - math.sqrt(max(0.0, rr * rr - (yc - (y1 - rr)) ** 2))
            self._span(yy, x0 + inset, x1 - inset, colour)

    def thick_polyline(self, points, width, colour):
        """Round-capped, round-jointed stroke along a polyline."""
        hw = width / 2.0
        for i in range(len(points) - 1):
            x1, y1 = points[i]
            x2, y2 = points[i + 1]
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy)
            if length == 0:
                continue
            nx, ny = -dy / length * hw, dx / length * hw
            self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], colour)
            self.circle(x2, y2, hw, colour)
        if points:
            self.circle(points[0][0], points[0][1], hw, colour)

    # -- outlined variants: draw a slightly grown dark shape, then fill -----
    def outlined_polygon(self, points, fill, ow=7):
        cx = sum(p[0] for p in points) / len(points)
        cy = sum(p[1] for p in points) / len(points)
        grown = []
        for x, y in points:
            dx, dy = x - cx, y - cy
            d = math.hypot(dx, dy) or 1.0
            grown.append((x + dx / d * ow, y + dy / d * ow))
        self.polygon(grown, INK)
        self.polygon(points, fill)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, ow=7):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK)
        self.ellipse(cx, cy, rx, ry, fill)

    def outlined_rounded_rect(self, x, y, w, h, r, fill, ow=7):
        self.rounded_rect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
        self.rounded_rect(x, y, w, h, r, fill)

    def to_png_bytes(self):
        """Average SSxSS blocks down to SIZE x SIZE and PNG-encode."""
        ss = self.ss
        out = bytearray(SIZE * SIZE * 3)
        buf = self.buf
        w = self.w
        j = 0
        for oy in range(SIZE):
            row0 = oy * ss * w * 3
            rows = [row0 + k * w * 3 for k in range(ss)]
            for ox in range(SIZE):
                base = ox * ss * 3
                for ch in range(3):
                    total = 0
                    for r in rows:
                        for k in range(ss):
                            total += buf[r + base + k * 3 + ch]
                    out[j] = (total + ss * ss // 2) // (ss * ss)
                    j += 1
        raw = bytearray()
        stride = SIZE * 3
        for y in range(SIZE):
            raw.append(0)
            raw.extend(out[y * stride:(y + 1) * stride])
        ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# --- hand-built bold stroke lettering (unit space 0..88 wide, 0..100 tall) --
# char -> (strokes, dots, advance)
GLYPHS = {
    "A": ([[(4, 96), (44, 4), (84, 96)], [(24, 68), (64, 68)]], [], 88),
    "E": ([[(76, 4), (12, 4), (12, 96), (76, 96)], [(12, 50), (62, 50)]], [], 88),
    "I": ([[(20, 4), (68, 4)], [(44, 4), (44, 96)], [(20, 96), (68, 96)]], [], 88),
    "M": ([[(4, 96), (4, 8), (44, 62), (84, 8), (84, 96)]], [], 88),
    "N": ([[(4, 96), (4, 4), (84, 96), (84, 4)]], [], 88),
    "O": ([[(28, 4), (60, 4), (84, 28), (84, 72), (60, 96), (28, 96),
            (4, 72), (4, 28), (28, 4)]], [], 88),
    "S": ([[(76, 22), (58, 4), (32, 4), (12, 20), (12, 40), (30, 56),
            (58, 66), (76, 82), (64, 96), (32, 98), (12, 86)]], [], 88),
    "T": ([[(4, 4), (84, 4)], [(44, 4), (44, 96)]], [], 88),
    "W": ([[(4, 4), (18, 96), (44, 38), (70, 96), (84, 4)]], [], 88),
    "'": ([[(22, 4), (12, 34)]], [], 30),
    ".": ([], [(15, 88, 12)], 32),
    " ": ([], [], 42),
}


def draw_text(cv, text, centre_x, top_y, height, colour=INK):
    scale = height / 100.0
    tracking = 7.0
    total_units = 0.0
    for ch in text:
        total_units += GLYPHS[ch][2] + tracking
    total_units -= tracking
    x = centre_x - total_units * scale / 2.0
    width = height * 0.17
    for ch in text:
        strokes, dots, advance = GLYPHS[ch]
        for stroke in strokes:
            cv.thick_polyline(
                [(x + ux * scale, top_y + uy * scale) for ux, uy in stroke],
                width, colour)
        for dx, dy, dr in dots:
            cv.circle(x + dx * scale, top_y + dy * scale, dr * scale, colour)
        x += (advance + tracking) * scale


def puff(cv, cx, cy, s=1.0):
    """A small cloud of cushion fluff: dark rim pass, then white pass."""
    blobs = [(-24, 5, 20), (-9, -11, 24), (12, -12, 22), (25, 5, 19), (0, 9, 23)]
    for dx, dy, r in blobs:
        cv.circle(cx + dx * s, cy + dy * s, (r + 6) * s, INK)
    for dx, dy, r in blobs:
        cv.circle(cx + dx * s, cy + dy * s, r * s, WHITE)


def mirror(points):
    return [(1024 - x, y) for x, y in reversed(points)]


def draw_eye(cv, cx, cy, look_dx):
    cv.ellipse(cx, cy, 31, 36, INK)
    cv.ellipse(cx, cy, 26, 31, WHITE)
    cv.ellipse(cx + look_dx, cy + 4, 14, 19, INK)
    cv.circle(cx + look_dx - 5, cy - 3, 4.5, WHITE)
    # heavy innocent lid over the top of the eye
    lid = [(cx - 27, cy - 1), (cx - 20, cy - 27), (cx, cy - 36),
           (cx + 22, cy - 27), (cx + 27, cy - 1), (cx + 12, cy - 9),
           (cx, cy - 12), (cx - 12, cy - 9)]
    cv.polygon(lid, GOLD)
    cv.thick_polyline([(cx - 27, cy - 1), (cx - 10, cy - 10),
                       (cx + 10, cy - 10), (cx + 27, cy - 1)], 5, INK)
    # raised, pleading eyebrow
    cv.thick_polyline([(cx - 28, cy - 48), (cx - 4, cy - 61),
                       (cx + 25, cy - 52)], 7, BROWN)


def draw_scene(cv):
    # --- room -------------------------------------------------------------
    cv.rect(0, 0, SIZE, SIZE, WALL)
    cv.circle(512, 475, 352, HALO)                       # spotlight disc
    # small framed bone picture on the wall, balancing the speech bubble
    cv.outlined_rounded_rect(92, 86, 168, 134, 10, (231, 111, 81), 7)
    cv.rounded_rect(109, 103, 134, 100, 6, (255, 246, 224))
    for (kx, ky) in [(142, 140), (142, 166), (218, 140), (218, 166)]:
        cv.circle(kx, ky, 17, INK)
    cv.thick_polyline([(142, 153), (218, 153)], 21, INK)
    for (kx, ky) in [(142, 140), (142, 166), (218, 140), (218, 166)]:
        cv.circle(kx, ky, 12, GOLD_PALE)
    cv.thick_polyline([(142, 153), (218, 153)], 12, GOLD_PALE)
    cv.rect(0, 802, SIZE, 222, FLOOR)
    for ly in (862, 918, 974):
        cv.thick_polyline([(0, ly), (SIZE, ly)], 5, FLOOR_LINE)
    for (jx, jy) in [(300, 862), (700, 862), (180, 918), (520, 918),
                     (830, 918), (360, 974), (660, 974)]:
        cv.thick_polyline([(jx, jy), (jx, jy + 56)], 5, FLOOR_LINE)
    cv.rect(0, 758, SIZE, 46, (255, 246, 224))           # skirting board
    cv.thick_polyline([(0, 760), (SIZE, 760)], 5, INK)
    cv.ellipse(512, 858, 440, 40, (154, 86, 56))         # shadow under sofa

    # --- sofa shell ---------------------------------------------------------
    for fx in (165, 819):                                # feet
        cv.outlined_polygon([(fx, 832), (fx + 42, 832), (fx + 36, 878),
                             (fx + 6, 878)], (74, 48, 32), 6)
    cv.outlined_rounded_rect(108, 345, 808, 360, 70, SOFA, 9)       # backrest
    for px in (145, 534):                                # back cushions
        cv.outlined_rounded_rect(px, 380, 345, 258, 45, SOFA_LIGHT, 6)
        for (bx, by) in [(px + 62, 438), (px + 62, 578),
                         (px + 283, 438), (px + 283, 578)]:
            cv.circle(bx, by, 6, SOFA_DARK)
    cv.outlined_rounded_rect(105, 662, 814, 180, 40, SOFA_DARK, 9)  # seat base
    cv.outlined_rounded_rect(228, 622, 568, 98, 36, SOFA_LIGHT, 7)  # burst seat cushion
    for ax in (78, 791):                                 # rolled arms
        cv.outlined_rounded_rect(ax, 465, 155, 355, 70, SOFA_DARK, 9)
        cv.outlined_ellipse(ax + 77, 488, 71, 36, SOFA, 7)
        cv.thick_polyline([(ax + 40, 556), (ax + 40, 742),
                           (ax + 77, 762), (ax + 115, 742),
                           (ax + 115, 556)], 5, SOFA)
    cv.thick_polyline([(200, 768), (824, 768)], 6, SOFA_DARK)       # front seam

    # --- the burst: crater, peeled flaps, hanging front flap ---------------
    cv.outlined_ellipse(512, 672, 195, 58, CRATER, 7)
    # torn front flap of the burst cushion, hanging over the sofa front
    # (its top is tucked under the fluff mound drawn later)
    front_flap = [(400, 716), (628, 716), (614, 808), (584, 836),
                  (554, 814), (522, 842), (490, 818), (458, 840),
                  (424, 814), (404, 772)]
    cv.outlined_polygon(front_flap, SOFA_LIGHT, 8)
    cv.thick_polyline([(518, 758), (508, 786), (522, 810), (516, 834)], 5, INK)
    cv.thick_polyline([(430, 746), (598, 746)], 5, SOFA_DARK)

    # --- dog: tail, body, ears, head ---------------------------------------
    body = smooth_closed([(432, 428), (398, 502), (384, 582), (368, 662),
                          (392, 714), (466, 738), (560, 738), (636, 714),
                          (656, 650), (642, 570), (626, 500), (596, 428),
                          (548, 398), (476, 398)], 10)
    cv.outlined_polygon(body, GOLD, 8)

    left_ear = smooth_closed([(415, 200), (345, 215), (315, 270),
                              (320, 340), (345, 405), (380, 432),
                              (415, 418), (428, 350), (432, 265),
                              (432, 215)], 10)
    cv.outlined_polygon(left_ear, GOLD_DEEP, 8)
    cv.polygon(smooth_closed([(385, 255), (345, 285), (345, 355),
                              (365, 405), (392, 412), (400, 340),
                              (400, 275)], 8), (233, 185, 107))
    cv.outlined_polygon(mirror(left_ear), GOLD_DEEP, 8)
    cv.polygon(mirror(smooth_closed([(385, 255), (345, 285), (345, 355),
                                     (365, 405), (392, 412), (400, 340),
                                     (400, 275)], 8)), (233, 185, 107))

    head = smooth_closed([(512, 168), (408, 192), (358, 262), (366, 344),
                          (412, 416), (472, 452), (552, 452), (612, 416),
                          (658, 344), (666, 262), (616, 192)], 12)
    cv.outlined_polygon(head, GOLD, 9)

    # chest ruff (drawn before muzzle so the chin overlaps its top)
    ruff = [(480, 424), (474, 472), (492, 488), (470, 522), (496, 544),
            (478, 574), (500, 592), (512, 616), (524, 592), (546, 574),
            (528, 544), (554, 522), (532, 488), (550, 472), (544, 424),
            (512, 406)]
    cv.outlined_polygon(ruff, GOLD_PALE, 6)

    # muzzle, nose, mouth
    cv.outlined_ellipse(512, 386, 104, 64, GOLD_PALE, 6)
    cv.outlined_ellipse(512, 352, 31, 22, (43, 33, 28), 5)
    cv.ellipse(502, 344, 9, 6, WHITE)
    cv.thick_polyline([(485, 408), (506, 421), (536, 419), (559, 406)], 6, INK)
    for (wx, wy) in [(462, 378), (470, 396), (562, 378), (554, 396)]:
        cv.circle(wx, wy, 3.5, (180, 140, 100))

    draw_eye(cv, 444, 293, -11)     # sideways, innocent
    draw_eye(cv, 580, 293, -11)

    # --- fluff pile he sits in, over his hips -------------------------------
    # bumpy base shape, then a row of overlapping puffs along the top edge
    # and a row of hanging lobes spilling over the seat front
    mound = smooth_closed(
        [(262, 740), (258, 688), (294, 650), (336, 630), (380, 652),
         (422, 620), (468, 644), (512, 624), (556, 644), (602, 620),
         (644, 652), (688, 630), (730, 650), (766, 688), (762, 740),
         (714, 772), (650, 748), (588, 776), (512, 752), (436, 776),
         (374, 748), (310, 772)], 6)
    cv.outlined_polygon(mound, WHITE, 8)
    mound_blobs = [(288, 696, 46), (328, 652, 52), (382, 634, 56),
                   (442, 630, 54), (512, 642, 58), (582, 630, 54),
                   (642, 634, 56), (696, 652, 52), (736, 696, 46)]
    for (bx, by, br) in mound_blobs:
        cv.circle(bx, by, br + 7, INK)
    for (bx, by, br) in mound_blobs:
        cv.circle(bx, by, br, WHITE)

    # the burst cushion in two torn halves on the seat, either side of him
    left_top = [(228, 652), (266, 638), (308, 636), (334, 654),
                (318, 668), (336, 682), (314, 698), (234, 702)]
    left_front = [(234, 702), (314, 698), (326, 724), (312, 748),
                  (242, 746)]
    for pts, fill in [(left_top, SOFA_LIGHT), (left_front, SOFA_DARK),
                      (mirror(left_top), SOFA_LIGHT),
                      (mirror(left_front), SOFA_DARK)]:
        cv.outlined_polygon(pts, fill, 7)
    cv.circle(270, 670, 5, SOFA_DARK)      # cushion buttons on the halves
    cv.circle(754, 670, 5, SOFA_DARK)
    puff(cv, 338, 674, 0.5)         # stuffing at the torn inner edges
    puff(cv, 686, 674, 0.5)

    # front legs dead straight from shoulder to paw, statue-proud, planted
    # in the fluff: gold columns flanking the narrow chest ruff
    for (lx, px) in [(458, 453), (566, 561)]:
        cv.thick_polyline([(lx, 472), (px, 660)], 66, INK)
        cv.thick_polyline([(lx, 472), (px, 660)], 50, GOLD)
        paw = smooth_closed(
            [(px - 34, 672), (px - 26, 656), (px + 26, 656), (px + 34, 672),
             (px + 28, 688), (px - 28, 688)], 8)
        cv.outlined_polygon(paw, GOLD, 7)
        for dx in (-13, 9):
            cv.thick_polyline([(px + dx, 680), (px + dx, 690)], 3.5, INK)

    # --- scattered fluff: airborne, on the dog, and drifted on the floor ----
    puff(cv, 280, 558, 0.95)
    puff(cv, 744, 548, 0.95)
    puff(cv, 468, 182, 0.6)         # fluff landed on his head
    puff(cv, 574, 662, 0.35)        # ...and stuck to a paw (evidence!)
    puff(cv, 468, 792, 0.38)        # stuffing spilling over the torn front flap
    puff(cv, 562, 802, 0.32)

    def floor_drift(blobs):
        for (bx, by, br) in blobs:
            cv.ellipse(bx, by, br * 1.3 + 6, br * 0.78 + 6, INK)
        for (bx, by, br) in blobs:
            cv.ellipse(bx, by, br * 1.3, br * 0.78, WHITE)

    floor_drift([(200, 852, 28), (242, 860, 32), (286, 854, 29),
                 (328, 862, 26)])
    floor_drift([(672, 856, 28), (716, 864, 32), (760, 858, 29),
                 (804, 866, 26)])
    floor_drift([(448, 884, 26), (492, 892, 30), (536, 884, 26)])
    puff(cv, 360, 940, 0.5)         # fluff trail drifting toward the viewer
    puff(cv, 300, 974, 0.62)

    # --- speech bubble: the denial ------------------------------------------
    cv.thick_polyline([(652, 188), (662, 232), (714, 192)], 7, INK)
    cv.polygon([(660, 188), (664, 226), (706, 192)], WHITE)
    cv.outlined_rounded_rect(605, 36, 380, 158, 42, WHITE, 8)
    cv.polygon([(660, 188), (664, 226), (706, 192)], WHITE)
    draw_text(cv, "IT WASN'T", 795, 56, 46)
    draw_text(cv, "ME.", 795, 110, 60)


def main(argv):
    canvas = Canvas(SIZE, SS, WALL)
    draw_scene(canvas)
    png = canvas.to_png_bytes()
    path = argv[1] if len(argv) > 1 else "/output/entry.png"
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    print(f"wrote {path} ({len(png)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
