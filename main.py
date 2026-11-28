"""World map with story pins - sums up 27 November 2026 in one image.

Draws a 1024x1024 PNG with only the Python standard library:
a stylised world map (hand-drawn continent outlines), six numbered
pins for the day's biggest stories, and a legend. Deterministic:
no randomness, no clock, no network, no file reads.
"""

import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- colours
BG = (13, 32, 54)        # deep navy ocean / page background
LAND = (216, 192, 138)   # warm sand for continents
LAND_EDGE = (140, 118, 82)
GRID = (28, 58, 86)      # faint graticule
RULE = (42, 74, 104)
RED = (230, 57, 70)      # story pins
WHITE = (255, 255, 255)
GOLD = (255, 209, 102)   # city names in the legend
SUB = (157, 184, 210)    # subtitle grey-blue
DARK = (10, 24, 38)      # label tag background

# ---------------------------------------------------------------- canvas
img = bytearray(W * H * 3)


def setpix(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        img[i] = c[0]
        img[i + 1] = c[1]
        img[i + 2] = c[2]


def fill_rect(x, y, w, h, c):
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(W, x + w)
    y1 = min(H, y + h)
    for yy in range(y0, y1):
        base = (yy * W + x0) * 3
        for xx in range(x0, x1):
            i = base + (xx - x0) * 3
            img[i] = c[0]
            img[i + 1] = c[1]
            img[i + 2] = c[2]


def rect_outline(x, y, w, h, c):
    fill_rect(x, y, w, 1, c)
    fill_rect(x, y + h - 1, w, 1, c)
    fill_rect(x, y, 1, h, c)
    fill_rect(x + w - 1, y, 1, h, c)


def line(x0, y0, x1, y1, c):
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    while True:
        setpix(x0, y0, c)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def fill_circle(cx, cy, r, c):
    for yy in range(cy - r, cy + r + 1):
        dy = yy - cy
        half = int((r * r - dy * dy) ** 0.5)
        fill_rect(cx - half, yy, half * 2 + 1, 1, c)


def circle_outline(cx, cy, r, c):
    x = 0
    y = r
    d = 3 - 2 * r
    while x <= y:
        for px, py in ((cx + x, cy + y), (cx - x, cy + y),
                       (cx + x, cy - y), (cx - x, cy - y),
                       (cx + y, cy + x), (cx - y, cy + x),
                       (cx + y, cy - x), (cx - y, cy - x)):
            setpix(px, py, c)
        if d < 0:
            d += 4 * x + 6
        else:
            d += 4 * (x - y) + 10
            y -= 1
        x += 1


def fill_poly(pts, c):
    # scanline fill of a simple polygon given as [(x, y), ...]
    if len(pts) < 3:
        return
    ys = [p[1] for p in pts]
    y0, y1 = min(ys), max(ys)
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x0, yy0 = pts[i]
            x1, yy1 = pts[(i + 1) % n]
            if yy0 == yy1:
                continue
            if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                t = (y - yy0) / (yy1 - yy0)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            xa = int(round(xs[i]))
            xb = int(round(xs[i + 1]))
            fill_rect(xa, y, xb - xa + 1, 1, c)


def poly_outline(pts, c):
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        line(x0, y0, x1, y1, c)


# ---------------------------------------------------------------- 5x7 font
# Each glyph is 7 rows of 5 bits, most significant bit = leftmost pixel.
FONT = {
    "A": (14, 17, 17, 31, 17, 17, 17),
    "B": (30, 17, 17, 30, 17, 17, 30),
    "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (30, 17, 17, 17, 17, 17, 30),
    "E": (31, 16, 16, 30, 16, 16, 31),
    "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15),
    "H": (17, 17, 17, 31, 17, 17, 17),
    "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 2, 18, 12),
    "K": (17, 18, 20, 24, 20, 18, 17),
    "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17),
    "N": (17, 25, 21, 19, 17, 17, 17),
    "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16),
    "Q": (14, 17, 17, 17, 21, 18, 13),
    "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30),
    "T": (31, 4, 4, 4, 4, 4, 4),
    "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4),
    "W": (17, 17, 17, 21, 21, 27, 17),
    "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4),
    "Z": (31, 1, 2, 4, 8, 16, 31),
    "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 6, 8, 16, 31),
    "3": (31, 2, 4, 2, 1, 17, 14),
    "4": (2, 6, 10, 18, 31, 2, 2),
    "5": (31, 16, 30, 1, 1, 17, 14),
    "6": (6, 8, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8),
    "8": (14, 17, 17, 14, 17, 17, 14),
    "9": (14, 17, 17, 15, 1, 2, 12),
    " ": (0, 0, 0, 0, 0, 0, 0),
    ".": (0, 0, 0, 0, 0, 12, 12),
    ",": (0, 0, 0, 0, 12, 4, 8),
    ":": (0, 12, 12, 0, 12, 12, 0),
    "-": (0, 0, 0, 14, 0, 0, 0),
    "'": (4, 4, 8, 0, 0, 0, 0),
    "(": (2, 4, 8, 8, 8, 4, 2),
    ")": (8, 4, 2, 2, 2, 4, 8),
    "/": (1, 2, 2, 4, 8, 8, 16),
    "+": (0, 4, 4, 31, 4, 4, 0),
    "!": (4, 4, 4, 4, 4, 0, 4),
    "?": (14, 17, 1, 6, 4, 0, 4),
    '"': (10, 10, 0, 0, 0, 0, 0),
    "=": (0, 0, 31, 0, 31, 0, 0),
}


def draw_char(x, y, ch, color, scale):
    g = FONT.get(ch)
    if g is None:
        return
    for row in range(7):
        bits = g[row]
        for col in range(5):
            if (bits >> (4 - col)) & 1:
                fill_rect(x + col * scale, y + row * scale,
                          scale, scale, color)


def text(x, y, s, color, scale):
    for i, ch in enumerate(s):
        draw_char(x + i * 6 * scale, y, ch, color, scale)


def text_w(s, scale):
    return len(s) * 6 * scale - scale


def text_center(cx, y, s, color, scale):
    text(cx - text_w(s, scale) // 2, y, s, color, scale)


# ---------------------------------------------------------------- map
MAP_X0, MAP_X1 = 30, 994
MAP_Y0, MAP_Y1 = 130, 700


def proj(lon, lat):
    x = MAP_X0 + (lon + 180.0) / 360.0 * (MAP_X1 - MAP_X0)
    y = MAP_Y0 + (78.0 - lat) / 136.0 * (MAP_Y1 - MAP_Y0)
    return int(round(x)), int(round(y))


def proj_poly(lonlats):
    return [proj(lon, lat) for lon, lat in lonlats]


NORTH_AMERICA = [
    (-168, 66), (-161, 58), (-153, 58), (-143, 60), (-135, 57),
    (-130, 54), (-125, 49), (-124, 43), (-121, 37), (-117, 33),
    (-112, 29), (-108, 25), (-105, 20), (-100, 17), (-95, 16),
    (-90, 14), (-86, 12), (-83, 9), (-80, 9), (-79, 9),
    (-82, 13), (-84, 16), (-87, 20), (-90, 21), (-92, 18),
    (-94, 18), (-96, 19), (-97, 23), (-97, 26), (-94, 29),
    (-91, 29), (-88, 30), (-85, 30), (-82, 28), (-81, 25),
    (-80, 27), (-80, 31), (-78, 34), (-76, 36), (-75, 39),
    (-73, 41), (-71, 42), (-70, 44), (-68, 45), (-66, 45),
    (-63, 46), (-60, 46), (-55, 47), (-53, 48), (-57, 50),
    (-60, 52), (-63, 55), (-65, 58), (-68, 55), (-72, 58),
    (-76, 62), (-80, 62), (-85, 66), (-90, 66), (-93, 68),
    (-97, 69), (-105, 68), (-115, 69), (-125, 70), (-135, 69),
    (-145, 70), (-155, 71), (-162, 70), (-166, 68), (-168, 66),
]

GREENLAND = [
    (-55, 60), (-45, 60), (-40, 64), (-32, 68), (-22, 70),
    (-20, 74), (-25, 76), (-35, 77), (-45, 76), (-55, 74),
    (-58, 70), (-58, 65), (-55, 60),
]

SOUTH_AMERICA = [
    (-79, 9), (-77, 5), (-79, 1), (-81, -4), (-80, -7),
    (-77, -11), (-75, -15), (-71, -18), (-70, -22), (-70, -27),
    (-71, -32), (-72, -37), (-73, -42), (-73, -47), (-74, -52),
    (-70, -54), (-66, -55), (-68, -50), (-66, -45), (-64, -41),
    (-61, -38), (-58, -35), (-55, -33), (-52, -32), (-48, -28),
    (-44, -23), (-40, -20), (-37, -13), (-35, -8), (-35, -6),
    (-38, -4), (-42, -2), (-45, -1), (-48, 0), (-50, 1),
    (-52, 4), (-55, 6), (-58, 8), (-61, 9), (-64, 10),
    (-68, 11), (-71, 12), (-75, 11), (-77, 8), (-79, 9),
]

AFRICA = [
    (-6, 35), (-10, 31), (-14, 28), (-16, 23), (-17, 19),
    (-17, 15), (-15, 11), (-12, 8), (-8, 5), (-4, 5),
    (0, 6), (4, 6), (8, 4), (9, 4), (9, 0), (10, -3),
    (12, -6), (12, -11), (13, -15), (12, -18), (14, -22),
    (15, -27), (18, -32), (20, -35), (26, -34), (31, -29),
    (34, -26), (36, -22), (39, -18), (40, -13), (40, -8),
    (41, -4), (44, -1), (48, 0), (51, 2), (51, 8),
    (50, 11), (46, 11), (44, 11), (42, 12), (40, 14),
    (38, 17), (37, 20), (36, 24), (34, 27), (32, 31),
    (28, 31), (23, 33), (18, 33), (13, 33), (11, 34),
    (10, 37), (6, 37), (2, 36), (-2, 35), (-6, 35),
]

EUROPE = [
    (-10, 37), (-9, 40), (-9, 43), (-5, 44), (-2, 44),
    (-2, 46), (-4, 48), (-2, 49), (0, 50), (2, 51),
    (4, 52), (6, 53), (8, 55), (8, 57), (6, 58),
    (5, 60), (8, 61), (10, 60), (12, 58), (16, 56),
    (18, 56), (21, 55), (23, 57), (24, 59), (22, 60),
    (19, 61), (16, 62), (14, 64), (17, 66), (20, 68),
    (24, 70), (28, 71), (31, 70), (30, 67), (28, 65),
    (25, 63), (23, 61), (21, 59), (19, 57), (17, 56),
    (15, 55), (13, 54), (11, 54), (9, 54), (7, 54),
    (5, 53), (3, 52), (1, 51), (-1, 50), (-3, 49),
    (-5, 48), (-5, 46), (-3, 44), (-6, 43), (-9, 43),
    (-10, 40), (-10, 37),
]

ITALY = [
    (7, 44), (9, 44), (12, 44), (14, 42), (16, 40),
    (16, 38), (15, 38), (14, 40), (12, 42), (10, 44), (8, 44), (7, 44),
]

GREECE = [
    (20, 40), (22, 39), (23, 37), (24, 38), (23, 40), (21, 40), (20, 40),
]

ASIA = [
    (30, 36), (32, 38), (34, 41), (36, 43), (39, 44),
    (41, 43), (43, 45), (45, 46), (47, 45), (49, 46),
    (51, 47), (53, 49), (55, 50), (57, 52), (59, 54),
    (61, 56), (63, 58), (65, 60), (67, 62), (69, 64),
    (71, 66), (73, 68), (75, 70), (77, 71), (79, 72),
    (82, 73), (86, 74), (90, 75), (94, 76), (98, 77),
    (102, 77), (106, 76), (110, 75), (114, 74), (118, 73),
    (122, 72), (126, 71), (130, 71), (134, 71), (138, 72),
    (142, 72), (146, 71), (150, 70), (154, 68), (157, 66),
    (160, 64), (162, 61), (160, 59), (157, 58), (154, 56),
    (150, 55), (146, 54), (143, 51), (141, 47), (140, 43),
    (139, 39), (137, 36), (135, 34), (133, 32), (131, 31),
    (129, 33), (127, 35), (127, 38), (126, 40), (124, 39),
    (122, 38), (120, 36), (121, 33), (120, 30), (119, 27),
    (117, 24), (114, 22), (111, 21), (109, 20), (108, 18),
    (106, 19), (105, 15), (104, 11), (103, 8), (101, 6),
    (100, 8), (99, 11), (98, 14), (97, 16), (95, 17),
    (93, 17), (91, 21), (89, 22), (88, 22), (86, 20),
    (84, 18), (82, 16), (80, 14), (78, 10), (77, 8),
    (76, 10), (75, 13), (74, 16), (73, 19), (72, 21),
    (70, 21), (68, 22), (66, 25), (64, 25), (62, 24),
    (60, 25), (58, 26), (57, 27), (55, 28), (53, 28),
    (51, 29), (49, 30), (48, 30), (46, 29), (44, 29),
    (42, 29), (40, 30), (38, 31), (36, 32), (35, 33),
    (34, 35), (32, 36), (30, 36),
]

AUSTRALIA = [
    (114, -22), (113, -26), (114, -30), (115, -33), (118, -35),
    (122, -34), (126, -32), (129, -32), (132, -32), (135, -35),
    (137, -35), (139, -37), (141, -38), (145, -38), (148, -38),
    (150, -37), (152, -34), (153, -31), (153, -28), (152, -25),
    (150, -22), (147, -19), (144, -15), (142, -11), (141, -13),
    (139, -15), (137, -12), (136, -15), (135, -12), (133, -12),
    (131, -12), (129, -14), (127, -14), (125, -15), (122, -17),
    (119, -19), (116, -20), (114, -22),
]

TASMANIA = [
    (145, -41), (147, -41), (148, -42), (147, -43),
    (146, -44), (145, -43), (145, -41),
]

UK = [
    (-5, 50), (-4, 52), (-5, 54), (-5, 56), (-4, 57),
    (-2, 58), (-1, 57), (0, 54), (0, 52), (-1, 51), (-3, 50), (-5, 50),
]

JAPAN = [
    (130, 31), (131, 32), (133, 33), (134, 34), (136, 35),
    (137, 36), (139, 37), (140, 38), (141, 39), (141, 41),
    (142, 43), (143, 44), (144, 44), (143, 42), (142, 40),
    (141, 38), (140, 36), (139, 35), (137, 34), (135, 34),
    (133, 33), (131, 32), (130, 31),
]

INDONESIA = [
    (95, 5), (97, 4), (99, 2), (101, 0), (103, -2),
    (105, -4), (107, -6), (109, -7), (111, -7), (113, -8),
    (115, -8), (117, -9), (119, -9), (120, -10), (118, -10),
    (115, -9), (112, -8), (109, -7), (106, -6), (103, -3),
    (100, 0), (98, 3), (95, 5),
]

PHILIPPINES = [
    (120, 18), (121, 17), (122, 16), (122, 14), (121, 13),
    (120, 12), (121, 11), (122, 10), (123, 9), (124, 8),
    (125, 7), (126, 7), (125, 9), (124, 11), (123, 13),
    (122, 15), (121, 17), (120, 18),
]

MADAGASCAR = [
    (44, -16), (46, -15), (48, -15), (50, -16), (50, -18),
    (49, -21), (47, -24), (45, -25), (44, -23), (43, -20),
    (43, -17), (44, -16),
]

NEW_ZEALAND = [
    (167, -45), (168, -44), (170, -42), (172, -41), (174, -40),
    (175, -38), (177, -37), (176, -39), (174, -41), (172, -43),
    (170, -44), (168, -46), (167, -45),
]

CONTINENTS = [
    NORTH_AMERICA, GREENLAND, SOUTH_AMERICA, AFRICA, EUROPE,
    ITALY, GREECE, ASIA, AUSTRALIA, TASMANIA, UK, JAPAN,
    INDONESIA, PHILIPPINES, MADAGASCAR, NEW_ZEALAND,
]

# ---------------------------------------------------------------- pins
# (number, lon, lat, label, label_x, label_y) - label pos chosen by hand
# so tags never cover a pin or another tag.
PINS = [
    (1, 4.35, 50.85, "BRUSSELS", 470, 202),
    (2, 59.0, 24.5, "GULF OF OMAN", 688, 347),
    (3, 30.5, 50.45, "KYIV", 612, 238),
    (4, -74.0, 40.7, "NEW YORK", 204, 262),
    (5, 21.0, -2.5, "DR CONGO", 586, 460),
    (6, -3.7, 40.4, "MADRID", 408, 281),
]

LEGEND = [
    ("BRUSSELS", "EU SUMMIT FAILS, NO BUDGET, NO 45BN UKRAINE LOAN"),
    ("GULF OF OMAN", "US DISABLES 2ND SHIP BREACHING IRAN BLOCKADE"),
    ("KYIV", "ZELENSKY: TRUMP-PUTIN FRIENDSHIP STRANGE, 155 DRONES"),
    ("NEW YORK", "THANKSGIVING STORMS, 724,000+ WITHOUT POWER"),
    ("DR CONGO", "EBOLA PASSES 12,000 CASES, 5,904 DEAD"),
    ("MADRID", "SPAIN VOTES SUNDAY IN SNAP GENERAL ELECTION"),
]


def draw_pin(cx, cy, n):
    fill_circle(cx, cy, 12, WHITE)
    fill_circle(cx, cy, 10, RED)
    text(cx - 5, cy - 7, str(n), WHITE, 2)


def draw_map_label(x, y, s):
    w = text_w(s, 2)
    fill_rect(x - 4, y - 4, w + 8, 22, DARK)
    rect_outline(x - 4, y - 4, w + 8, 22, RULE)
    text(x, y, s, WHITE, 2)


# ---------------------------------------------------------------- png out
def chunk(typ, data):
    out = struct.pack(">I", len(data)) + typ + data
    return out + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def write_png(path):
    raw = b"".join(
        b"\x00" + bytes(img[y * W * 3:(y + 1) * W * 3])
        for y in range(H)
    )
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png)


# ---------------------------------------------------------------- build
def build():
    fill_rect(0, 0, W, H, BG)

    # title block
    text_center(512, 24, "27 NOVEMBER 2026", WHITE, 6)
    text_center(512, 76, "THE WORLD IN ONE IMAGE", SUB, 2)
    fill_rect(60, 100, 904, 2, RULE)

    # graticule
    for lon in range(-150, 151, 30):
        gx, _ = proj(lon, 0)
        fill_rect(gx, MAP_Y0, 1, MAP_Y1 - MAP_Y0, GRID)
    for lat in (60, 30, 0, -30):
        _, gy = proj(0, lat)
        fill_rect(MAP_X0, gy, MAP_X1 - MAP_X0, 1, GRID)

    # continents
    for land in CONTINENTS:
        pts = proj_poly(land)
        fill_poly(pts, LAND)
        poly_outline(pts, LAND_EDGE)

    # pins then their tags
    for n, lon, lat, _label, _lx, _ly in PINS:
        cx, cy = proj(lon, lat)
        draw_pin(cx, cy, n)
    for _n, _lon, _lat, label, lx, ly in PINS:
        draw_map_label(lx, ly, label)

    # legend heading + divider
    text_center(512, 718, "SIX STORIES THAT SHAPED THE DAY", WHITE, 2)
    fill_rect(60, 746, 904, 2, RULE)

    # legend rows
    for i, (city, detail) in enumerate(LEGEND):
        y = 768 + i * 34
        fill_circle(54, y + 7, 12, WHITE)
        fill_circle(54, y + 7, 10, RED)
        text(49, y, str(i + 1), WHITE, 2)
        text(80, y, city, GOLD, 2)
        text(80 + text_w(city, 2) + 12, y, detail, WHITE, 2)

    # footer
    text_center(512, 984, "SOURCES: BBC - NDTV - DAWN - MORNINGSTAR",
                SUB, 1)


def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out, exist_ok=True)
    build()
    write_png(os.path.join(out, "entry.png"))


if __name__ == "__main__":
    main()
