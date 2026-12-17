#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first latte art.

Pure-stdlib deterministic renderer. Draws a 1024x1024 scene at 2x
supersampling with scanline shape fills, box-downscales for
anti-aliasing, and encodes the PNG by hand (zlib + struct).
"""

import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
SIZE = 1024            # final canvas edge
W = SIZE * SS          # working canvas edge


def C(hexstr):
    """'#rrggbb' -> (r, g, b)."""
    return (int(hexstr[1:3], 16), int(hexstr[3:5], 16), int(hexstr[5:7], 16))


# Palette: warm morning cafe.
CREAM = C("#f7e8cf")
PEACH = C("#f6d9b8")
GLOW = C("#fff3d6")
GLOW2 = C("#ffe6bd")
WOOD = C("#a9744f")
WOOD_D = C("#8a5a3c")
WOOD_L = C("#c08a5e")
BROWN = C("#8a5a38")
BROWN_D = C("#6f4527")
BROWN_L = C("#a9764b")
FACE = C("#f3dfc0")
BELLY = C("#f8ecd4")
INK = C("#3a2a1e")
TEAL = C("#4f8f86")
TEAL_D = C("#3c7268")
TEAL_L = C("#6fae9f")
SAGE = C("#7fae9a")
STEEL = C("#c9d2d6")
STEEL_D = C("#93a5ad")
STEEL_L = C("#eef4f6")
COFFEE = C("#5a3822")
COFFEE_L = C("#7a4e2e")
MILK = C("#fffaf0")
PINK = C("#f2a49b")
ORANGE = C("#e8933c")
LAMP = C("#e8a04c")
LEAF = C("#6d9c5f")
LILAC = C("#9a8fc7")


class Canvas:
    def __init__(self):
        self.rows = [bytearray(W * 3) for _ in range(W)]

    # -- low level -----------------------------------------------------
    def span(self, y, x0, x1, col, alpha=1.0):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        row = self.rows[y]
        if alpha >= 1.0:
            row[x0 * 3:(x1 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
        else:
            ia = 1.0 - alpha
            r, g, b = col
            for x in range(x0, x1 + 1):
                i = x * 3
                row[i] = int(row[i] * ia + r * alpha)
                row[i + 1] = int(row[i + 1] * ia + g * alpha)
                row[i + 2] = int(row[i + 2] * ia + b * alpha)

    # -- shapes (coordinates in final-image space) ---------------------
    def rect(self, x, y, w, h, col, alpha=1.0):
        y0, y1 = int(y * SS), int((y + h) * SS)
        x0, x1 = int(x * SS), int((x + w) * SS) - 1
        for yy in range(y0, y1):
            self.span(yy, x0, x1, col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for yy in range(y0, y1 + 1):
            t = (yy - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(yy, int(cx - dx), int(cx + dx), col, alpha)

    def rot_ellipse(self, cx, cy, rx, ry, deg, col, alpha=1.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        ext = math.hypot(rx, ry)
        for yy in range(int(cy - ext), int(cy + ext) + 1):
            if yy < 0 or yy >= W:
                continue
            dy = yy - cy
            # x-range where the rotated ellipse can intersect this row
            # (solve quadratic for the boundary, then fill between roots)
            # ((dx*ca+dy*sa)/rx)^2 + ((-dx*sa+dy*ca)/ry)^2 = 1
            A = (ca / rx) ** 2 + (sa / ry) ** 2
            B = 2.0 * dy * ca * sa * (1.0 / rx ** 2 - 1.0 / ry ** 2)
            Cc = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1.0
            disc = B * B - 4 * A * Cc
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            x0 = cx + (-B - sq) / (2 * A)
            x1 = cx + (-B + sq) / (2 * A)
            self.span(yy, int(x0), int(x1), col, alpha)

    def polygon(self, pts, col, alpha=1.0):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, int(xs[i]), int(xs[i + 1]), col, alpha)

    def rrect(self, x, y, w, h, r, col, alpha=1.0):
        self.rect(x + r, y, w - 2 * r, h, col, alpha)
        self.rect(x, y + r, w, h - 2 * r, col, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, col, alpha)

    def stamp(self, cx, cy, r, col, alpha=1.0):
        self.ellipse(cx, cy, r, r, col, alpha)

    def thick_line(self, p0, p1, width, col, alpha=1.0):
        dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        steps = max(1, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.stamp(p0[0] + (p1[0] - p0[0]) * t,
                       p0[1] + (p1[1] - p0[1]) * t, width / 2, col, alpha)

    def polyline(self, pts, width, col, alpha=1.0):
        for i in range(len(pts) - 1):
            self.thick_line(pts[i], pts[i + 1], width, col, alpha)

    def bezier(self, p0, p1, p2, p3, w0, w1, col, alpha=1.0):
        steps = 90
        for i in range(steps + 1):
            t = i / steps
            mt = 1 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            self.stamp(x, y, (w0 + (w1 - w0) * t) / 2, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=1.0):
        steps = 70
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.thick_line(prev, p, width, col, alpha)
            prev = p


def heart_points(cx, cy, scale, shear, squash=1.0):
    """Parametric heart, sheared sideways so it looks poured, not printed."""
    pts = []
    for i in range(80):
        t = 2 * math.pi * i / 80
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        # lopsided: stretch the left lobe, pinch the right one
        if x < 0:
            x *= 1.35
            y = y * 1.08 + 1.2
        else:
            x *= 0.62
            y = y * 0.82 - 0.6
        px = cx + (x + shear * y) * scale
        py = cy - y * scale * squash
        pts.append((px, py))
    return pts


def draw(cv):
    # ---- background: cream wall, morning glow -------------------------
    for i in range(64):
        t = i / 63
        col = tuple(int(CREAM[k] + (PEACH[k] - CREAM[k]) * t) for k in range(3))
        cv.rect(0, i * 16, SIZE, 16, col)
    cv.ellipse(500, 400, 392, 392, GLOW2, 0.55)
    cv.ellipse(500, 400, 330, 330, GLOW, 0.8)
    # round window behind the owl
    cv.ellipse(392, 372, 268, 268, C("#fff8e2"))
    cv.arc(392, 372, 268, 268, 0, 360, 14, WOOD_L)
    cv.thick_line((392, 112), (392, 632), 10, WOOD_L, 0.75)
    cv.thick_line((132, 372), (652, 372), 10, WOOD_L, 0.75)
    cv.ellipse(300, 262, 58, 58, C("#ffe9a8"))          # soft sun blob
    cv.ellipse(300, 262, 40, 40, C("#ffdf8a"))

    # hanging lamps
    for lx, ly in ((128, 150), (892, 128)):
        cv.thick_line((lx, 0), (lx, ly), 6, BROWN_D)
        cv.polygon([(lx - 56, ly + 58), (lx + 56, ly + 58),
                    (lx + 26, ly), (lx - 26, ly)], LAMP)
        cv.ellipse(lx, ly + 62, 30, 12, C("#ffd98f"))
        cv.ellipse(lx, ly + 92, 66, 30, C("#ffdf9e"), 0.35)

    # little shelf with jars, upper right (kept quiet)
    cv.rect(688, 262, 238, 14, WOOD)
    for jx, jh, jc in ((716, 62, TEAL_L), (772, 84, C("#e0b184")),
                       (836, 56, SAGE)):
        cv.rrect(jx, 262 - jh, 44, jh, 9, jc)
        cv.rect(jx + 4, 262 - jh - 10, 36, 12, WOOD_D)

    # ---- counter -------------------------------------------------------
    cv.rect(0, 726, SIZE, SIZE - 726, WOOD)
    cv.rect(0, 700, SIZE, 34, WOOD_L)
    cv.rect(0, 726, SIZE, 8, WOOD_D)
    for gx in (90, 300, 520, 760, 940):
        cv.thick_line((gx, 780), (gx + 130, 780), 5, WOOD_D, 0.35)
        cv.thick_line((gx - 40, 880), (gx + 90, 880), 5, WOOD_D, 0.3)
    cv.ellipse(742, 884, 215, 30, WOOD_D, 0.35)         # mug shadow
    cv.ellipse(392, 806, 215, 26, WOOD_D, 0.3)          # owl shadow

    # ---- owl body ------------------------------------------------------
    # ear tufts: short, wide, asymmetric (owl, not cat)
    cv.polygon([(232, 316), (218, 230), (322, 258), (330, 322)], BROWN_D)
    cv.polygon([(528, 308), (562, 244), (462, 252), (448, 316)], BROWN_D)
    cv.polygon([(250, 300), (236, 242), (306, 272)], BROWN_L)
    cv.polygon([(510, 294), (544, 256), (472, 268)], BROWN_L)
    # stray ruffled feather spikes around the cheeks
    for pts in ([(214, 380), (158, 356), (208, 424)],
                [(224, 452), (164, 452), (216, 492)],
                [(560, 372), (618, 344), (570, 420)],
                [(556, 448), (614, 458), (552, 492)]):
        cv.polygon(pts, BROWN)
    # body + head (one round sleepy blob)
    cv.ellipse(388, 540, 218, 252, BROWN)
    cv.ellipse(388, 540, 218, 252, BROWN_L, 0.0)
    cv.ellipse(388, 404, 196, 178, BROWN)
    cv.ellipse(330, 330, 120, 92, BROWN_L, 0.45)        # top light
    # face disc
    cv.ellipse(388, 428, 158, 140, FACE)
    cv.ellipse(388, 392, 150, 108, C("#f9ead0"))
    # belly with scallops (mostly behind the apron)
    cv.ellipse(388, 636, 146, 150, BELLY)
    for row, yy in enumerate((566, 612, 658, 704)):
        for k in range(4):
            xx = 306 + k * 56 + (28 if row % 2 else 0)
            cv.arc(xx, yy, 26, 18, 15, 165, 6, C("#e3c298"))

    # ---- face: one eye half-shut, the other peeking at the mug ---------
    # left eye: heavy droopy lid covering the top half, sleepy crescent
    cv.ellipse(316, 436, 46, 42, C("#fff6e6"))
    cv.ellipse(318, 450, 34, 28, INK)
    cv.ellipse(306, 442, 10, 8, MILK)
    cv.ellipse(316, 404, 52, 30, C("#e8cba0"))          # lid
    cv.arc(316, 424, 50, 24, 8, 172, 9, BROWN_D)        # lid line
    cv.thick_line((272, 436), (256, 450), 7, BROWN_D)   # outer lash
    cv.thick_line((286, 448), (276, 464), 6, BROWN_D)
    # right eye: more open, pupil glancing down-right at the mug
    cv.ellipse(464, 434, 42, 40, C("#fff6e6"))
    cv.ellipse(480, 448, 27, 27, INK)
    cv.ellipse(470, 438, 9, 8, MILK)
    cv.ellipse(464, 398, 48, 27, C("#e8cba0"))          # lighter lid
    cv.arc(464, 414, 46, 22, 8, 172, 9, BROWN_D)
    cv.thick_line((502, 432), (518, 444), 7, BROWN_D)
    # sleepy brow tufts
    cv.arc(316, 378, 52, 22, 200, 335, 10, BROWN_D)
    cv.arc(464, 378, 46, 20, 205, 340, 10, BROWN_D)
    # beak + cheeks
    cv.polygon([(366, 486), (410, 486), (388, 522)], ORANGE)
    cv.polygon([(366, 486), (388, 522), (388, 486)], C("#d67f2e"))
    cv.ellipse(272, 500, 36, 22, PINK, 0.75)
    cv.ellipse(504, 500, 36, 22, PINK, 0.75)
    # sleepy "z z" drifting up
    for zx, zy, s, a in ((578, 262, 28, 0.95), (622, 206, 40, 0.75)):
        cv.polyline([(zx, zy), (zx + s, zy), (zx, zy + s * 0.9),
                     (zx + s, zy + s * 0.9)], 11, LILAC, a)

    # ---- apron ----------------------------------------------------------
    cv.thick_line((312, 568), (274, 514), 19, TEAL_D)   # shoulder straps
    cv.thick_line((464, 568), (502, 514), 19, TEAL_D)
    cv.ellipse(314, 566, 10, 10, C("#e8cba0"))          # strap buttons
    cv.ellipse(462, 566, 10, 10, C("#e8cba0"))
    cv.polygon([(306, 556), (470, 556), (512, 782), (264, 782)], TEAL)
    cv.polygon([(306, 556), (388, 556), (388, 782), (264, 782)], TEAL_L, 0.45)
    cv.arc(388, 562, 84, 26, 0, 180, 10, TEAL_D)        # bib curve
    cv.thick_line((272, 646), (504, 646), 12, TEAL_D)   # waist tie
    cv.rrect(336, 676, 104, 78, 14, TEAL_D)             # pocket
    cv.rrect(344, 684, 88, 62, 10, TEAL)
    cv.ellipse(388, 716, 17, 22, COFFEE_L)              # bean emblem
    cv.arc(388, 716, 10, 20, 100, 260, 5, BELLY)
    cv.rrect(296, 584, 62, 34, 8, MILK)                 # name tag
    cv.ellipse(314, 601, 8, 10, COFFEE)
    cv.thick_line((328, 594), (350, 594), 5, TEAL_D)
    cv.thick_line((328, 608), (344, 608), 5, TEAL_D)
    # left wing tucked against its side, over the apron edge
    cv.rot_ellipse(252, 622, 37, 104, 12, BROWN_D)
    cv.rot_ellipse(259, 616, 25, 86, 12, BROWN)
    for fy in (678, 708, 734):
        cv.arc(226, fy, 26, 14, 20, 160, 6, BROWN_D)

    # ---- raised wing + milk pitcher -------------------------------------
    cv.bezier((520, 560), (596, 540), (612, 486), (640, 452), 74, 52, BROWN)
    cv.bezier((528, 548), (592, 526), (606, 482), (632, 452), 44, 30, BROWN_L)
    # pitcher body (tilted toward the mug)
    cv.polygon([(606, 402), (716, 368), (742, 486), (640, 522)], STEEL)
    cv.polygon([(606, 402), (656, 390), (676, 508), (640, 522)], STEEL_L, 0.8)
    cv.polygon([(716, 368), (742, 486), (706, 498), (684, 380)], STEEL_D, 0.65)
    cv.ellipse(661, 385, 58, 17, STEEL_D)               # rim
    cv.ellipse(661, 383, 48, 12, MILK)                  # milk inside
    cv.polygon([(712, 372), (764, 402), (720, 424)], STEEL)   # spout
    cv.arc(618, 452, 34, 52, 110, 285, 15, STEEL_D)     # handle
    # wing tip gripping the pitcher
    cv.ellipse(636, 486, 40, 30, BROWN_D)
    cv.ellipse(624, 476, 26, 20, BROWN)

    # ---- the mug (big, foreground right) --------------------------------
    cv.arc(902, 770, 66, 88, -80, 84, 36, TEAL_D)       # handle
    cv.arc(902, 770, 66, 88, -80, 84, 21, TEAL)
    cv.polygon([(566, 654), (884, 654), (856, 892), (594, 892)], TEAL)
    cv.polygon([(566, 654), (668, 654), (652, 892), (594, 892)], TEAL_L, 0.55)
    cv.ellipse(725, 892, 132, 20, TEAL_D)
    cv.ellipse(725, 654, 166, 62, C("#fdf3df"))         # rim
    cv.ellipse(725, 654, 150, 54, COFFEE)               # coffee surface
    cv.ellipse(676, 638, 86, 28, COFFEE_L, 0.7)
    # saucer peeking out
    cv.ellipse(725, 908, 196, 26, C("#fdf3df"))
    cv.ellipse(725, 904, 150, 18, C("#ecd9ba"))

    # milk stream arcing from spout into the mug
    cv.bezier((748, 408), (794, 486), (768, 568), (744, 634), 19, 11, MILK)
    cv.bezier((748, 408), (794, 486), (768, 568), (744, 634), 8, 5,
              C("#ffffff"))
    cv.ellipse(744, 640, 22, 9, MILK, 0.9)              # splash pool

    # the hilariously crooked heart: one lobe huge, the other pinched,
    # tip sheared far sideways -- unmistakably a heart, unmistakably wrong
    cv.polygon(heart_points(728, 648, 5.1, 0.38, squash=0.64), MILK)
    cv.polygon(heart_points(706, 638, 2.4, 0.55, squash=0.6),
               C("#ffffff"), 0.85)
    # a runaway foam drip + splats escaping the heart
    cv.bezier((640, 686), (610, 694), (598, 680), (590, 664), 14, 8, MILK)
    cv.ellipse(586, 660, 12, 7, MILK)
    cv.ellipse(834, 630, 14, 7, MILK)
    cv.ellipse(856, 654, 9, 5, MILK)
    cv.ellipse(630, 626, 10, 6, MILK)

    # steam curls, kept clear of the milk stream
    for sx, ph in ((640, 0), (852, 2)):
        pts = []
        for i in range(41):
            t = i / 40
            pts.append((sx + 18 * math.sin(t * 5.2 + ph), 596 - t * 92))
        cv.polyline(pts, 10, C("#cbb8d8"), 0.55)

    # ---- counter props (minimal) ----------------------------------------
    # croissant on a plate, left
    cv.ellipse(138, 838, 104, 24, C("#fdf3df"))
    cv.ellipse(138, 834, 78, 17, C("#ecd9ba"))
    for cx, cy, rx, ry in ((92, 812, 34, 24), (132, 798, 42, 30),
                           (174, 812, 34, 24)):
        cv.ellipse(cx, cy, rx, ry, C("#d99a55"))
        cv.ellipse(cx - 8, cy - 8, rx * 0.55, ry * 0.5, C("#edb877"))
    for ax in (108, 140, 168):
        cv.arc(ax, 806, 16, 22, 300, 80, 6, C("#b87c3e"))
    # scattered coffee beans
    for bx, by, deg in ((508, 856, 24), (556, 892, -30), (884, 946, 40),
                        (452, 916, 12), (948, 896, -18)):
        cv.rot_ellipse(bx, by, 15, 21, deg, COFFEE)
        a = math.radians(deg)
        cv.thick_line((bx - 15 * math.sin(a), by - 15 * math.cos(a)),
                      (bx + 15 * math.sin(a), by + 15 * math.cos(a)),
                      4, C("#3c2415"))
    # tiny plant on the shelf instead of hiding the mug handle
    cv.polygon([(884, 262), (928, 262), (920, 228), (892, 228)], C("#c47b58"))
    for ang in (-48, -22, 0, 24, 50):
        a = math.radians(ang - 90)
        tip = (906 + 44 * math.cos(a), 230 + 44 * math.sin(a))
        cv.thick_line((906, 230), tip, 7, LEAF)
        cv.rot_ellipse(tip[0], tip[1], 10, 18, ang, LEAF)


def downscale(cv):
    """2x2 box average -> final 1024x1024 rows."""
    out = []
    for y in range(SIZE):
        r0, r1 = cv.rows[2 * y], cv.rows[2 * y + 1]
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i, j = 6 * x, 3 * x
            row[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3]) >> 2
            row[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4]) >> 2
            row[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5]) >> 2
        out.append(bytes(row))
    return out


def encode_png(rows):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + r for r in rows)
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    cv = Canvas()
    draw(cv)
    png = encode_png(downscale(cv))
    out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
                       "entry.png")
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "wb") as fh:
            fh.write(png)
    except OSError:
        fallback = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "entry.png")
        with open(fallback, "wb") as fh:
            fh.write(png)


if __name__ == "__main__":
    main()
