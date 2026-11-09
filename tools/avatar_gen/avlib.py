"""Pixel-art avatar engine for Trivial Raspberry (48x48 grid, upscaled)."""
import math
from PIL import Image, ImageDraw

G, S = 48, 10

BLACK = (23, 23, 23, 255)
WHITE = (255, 255, 255, 255)
PINK = (238, 120, 140, 255)
CHEEK = (246, 140, 160, 255)
LEAF = (106, 168, 50, 255)
LEAF_D = (70, 128, 34, 255)
PURPLE = (85, 43, 154, 255)
PURPLE_D = (60, 30, 110, 255)
PURPLE_L = (140, 98, 210, 255)
ORANGE = (236, 107, 0, 255)
TURQ = (74, 146, 143, 255)
BLUE = (20, 109, 148, 255)
GOLD = (255, 205, 60, 255)
STEEL = (178, 184, 200, 255)
STEEL_D = (132, 140, 162, 255)
GLASS = (160, 220, 235, 255)

PAL = {
    "crimson": dict(body=(190, 20, 66, 255), hi=(236, 92, 124, 255), lo=(140, 8, 46, 255)),
    "gold": dict(body=(244, 166, 24, 255), hi=(255, 220, 110, 255), lo=(204, 116, 0, 255)),
    "yellow": dict(body=(250, 210, 40, 255), hi=(255, 242, 150, 255), lo=(204, 158, 0, 255)),
    "blue": dict(body=(54, 112, 216, 255), hi=(124, 176, 250, 255), lo=(30, 70, 162, 255)),
    "green": dict(body=(54, 164, 84, 255), hi=(132, 214, 140, 255), lo=(28, 116, 56, 255)),
    "pink": dict(body=(238, 104, 176, 255), hi=(255, 172, 214, 255), lo=(186, 58, 124, 255)),
    "orange": dict(body=(240, 112, 20, 255), hi=(255, 178, 104, 255), lo=(190, 70, 0, 255)),
    "teal": dict(body=(44, 166, 162, 255), hi=(120, 218, 210, 255), lo=(22, 116, 118, 255)),
    "purple": dict(body=(128, 80, 202, 255), hi=(178, 142, 238, 255), lo=(86, 46, 150, 255)),
    "sky": dict(body=(70, 184, 236, 255), hi=(150, 224, 250, 255), lo=(30, 130, 188, 255)),
    "lime": dict(body=(150, 204, 40, 255), hi=(206, 240, 110, 255), lo=(100, 150, 16, 255)),
    "mint": dict(body=(104, 206, 160, 255), hi=(176, 240, 206, 255), lo=(60, 154, 112, 255)),
    "magenta": dict(body=(206, 52, 156, 255), hi=(244, 128, 206, 255), lo=(148, 22, 108, 255)),
    "indigo": dict(body=(78, 84, 198, 255), hi=(146, 150, 240, 255), lo=(48, 52, 146, 255)),
    "slate": dict(body=(158, 170, 194, 255), hi=(214, 222, 238, 255), lo=(108, 120, 146, 255)),
    "blackberry": dict(body=(84, 52, 130, 255), hi=(150, 118, 200, 255), lo=(52, 30, 88, 255)),
}


# ---------------------------------------------------------------- helpers
def new():
    im = Image.new("RGBA", (G, G), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def P(d, pts, c, ox=0, oy=0):
    for x, y in pts:
        d.point((x + ox, y + oy), fill=c)


def ell(d, x0, y0, x1, y1, fill, outline=BLACK):
    d.ellipse((x0, y0, x1, y1), fill=fill, outline=outline)


def poly(d, pts, fill, outline=BLACK):
    d.polygon(pts, fill=fill, outline=outline)


def rect(d, x0, y0, x1, y1, fill, outline=BLACK):
    d.rectangle((x0, y0, x1, y1), fill=fill, outline=outline)


def line(d, a, b, c):
    d.line((a[0], a[1], b[0], b[1]), fill=c)


def tint_ellipse(im, bbox, color, alpha):
    """Alpha-blend `color` over whatever's already drawn inside the ellipse (for lenses)."""
    x0, y0, x1, y1 = bbox
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
    px = im.load()
    for y in range(int(y0), int(y1) + 1):
        for x in range(int(x0), int(x1) + 1):
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1 and 0 <= x < G and 0 <= y < G:
                r, g, b, a = px[x, y]
                px[x, y] = (int(r * (1 - alpha) + color[0] * alpha),
                            int(g * (1 - alpha) + color[1] * alpha),
                            int(b * (1 - alpha) + color[2] * alpha), 255)


def leaf(d, base, tip, width, fill=LEAF, vein=LEAF_D):
    bx, by = base
    tx, ty = tip
    L = math.hypot(tx - bx, ty - by)
    ux, uy = (tx - bx) / L, (ty - by) / L
    nx, ny = -uy, ux
    pts = []
    for i in range(0, 13):
        t = i / 12
        w = width * math.sin(math.pi * t) ** 0.7
        pts.append((bx + ux * L * t + nx * w, by + uy * L * t + ny * w))
    for i in range(12, -1, -1):
        t = i / 12
        w = width * math.sin(math.pi * t) ** 0.7
        pts.append((bx + ux * L * t - nx * w, by + uy * L * t - ny * w))
    d.polygon(pts, fill=fill, outline=BLACK)
    d.line((bx + ux * 3, by + uy * 3, bx + ux * L * 0.72, by + uy * L * 0.72), fill=vein)


def drupelets(d, cx, pal, rows=None):
    rows = rows or [
        (19, [-7, 0, 7]),
        (25.5, [-10.5, -3.5, 3.5, 10.5]),
        (32, [-7, 0, 7]),
        (38, [-3.5, 3.5]),
    ]
    RX, RY = 4.6, 4.2
    for y, xs in rows:
        for ox in xs:
            x = cx + ox
            d.ellipse((x - RX, y - RY, x + RX, y + RY), fill=pal["body"], outline=BLACK)
            hx, hy = int(x - RX + 2), int(y - RY + 2)
            d.line((hx, hy, hx + 1, hy), fill=pal["hi"])
            d.point((hx, hy + 1), fill=pal["hi"])
            d.point((int(x + RX - 2), int(y + RY - 2)), fill=pal["lo"])


# ---------------------------------------------------------------- faces
def mouth_open(d, cx, y, w, h, tongue=True):
    for dx in range(-w, w + 1):
        depth = int(round(h * math.sqrt(max(0, 1 - (dx / w) ** 2))))
        for k in range(depth + 1):
            d.point((cx + dx, y + k), fill=BLACK)
    if tongue:
        for dx in range(-w // 2, w // 2 + 1):
            d.point((cx + dx, y + h - 1), fill=PINK)
            if abs(dx) < w // 3 + 1:
                d.point((cx + dx, y + h - 2), fill=PINK)


def eye_open(d, ex, fy, pads):
    if pads:
        ell(d, ex - 3, fy - 5, ex + 3, fy + 2, WHITE)
        rect(d, ex - 1, fy - 3, ex + 1, fy, BLACK, BLACK)
    else:
        rect(d, ex - 1, fy - 4, ex + 1, fy + 1, BLACK, BLACK)
        d.point((ex - 1, fy - 4), fill=WHITE)
        d.point((ex, fy - 3), fill=WHITE)


def eye_closed(d, ex, fy, pads, up=False):
    if pads:
        ell(d, ex - 3, fy - 4, ex + 3, fy + 1, WHITE)
    if up:   # happy squint: solid arch
        P(d, [(-1, -3), (0, -3), (1, -3), (-2, -2), (-1, -2), (1, -2), (2, -2), (-2, -1), (2, -1), (-2, 0), (2, 0)], BLACK, ex, fy)
    else:    # sleepy arc
        P(d, [(-2, -1), (-1, 0), (0, 0), (1, 0), (2, -1)], BLACK, ex, fy)


def brows_angry(d, cx, fy, gap):
    for sgn in (-1, 1):
        ex = cx + sgn * gap
        ox, oy = ex + sgn * 3, fy - 8          # outer (high)
        ix, iy = ex - sgn * 2, fy - 5          # inner (low)
        for i in range(6):
            t = i / 5
            x = round(ox + (ix - ox) * t)
            y = round(oy + (iy - oy) * t)
            d.point((x, y), fill=BLACK)
            d.point((x, y + 1), fill=BLACK)


def smile(d, cx, fy, dy=3, wide=4):
    pts = [(-wide, 0), (-wide + 1, 1), (-wide + 2, 2), (-1, 2), (0, 2), (1, 2),
           (wide - 2, 2), (wide - 1, 1), (wide, 0)]
    P(d, pts, BLACK, cx, fy + dy)


def face(d, cx, fy, expr, pads=False, gap=4, cheeks=True, wide=4):
    ex1, ex2 = cx - gap, cx + gap
    if expr == "happy":
        eye_open(d, ex1, fy, pads); eye_open(d, ex2, fy, pads)
        smile(d, cx, fy, 3, wide)
        P(d, [(-1, 6), (0, 6), (1, 6)], PINK, cx, fy)
    elif expr == "sleepy":
        eye_closed(d, ex1, fy, pads); eye_closed(d, ex2, fy, pads)
        ell(d, cx - 2, fy + 4, cx + 2, fy + 7, BLACK, BLACK)
        d.point((cx, fy + 6), fill=PINK)
    elif expr == "surprised":
        for ex in (ex1, ex2):
            ell(d, ex - 3, fy - 5, ex + 3, fy + 2, WHITE)
            rect(d, ex - 1, fy - 3, ex, fy - 1, BLACK, BLACK)
            P(d, [(-2, -8), (-1, -8), (0, -8), (1, -8)], BLACK, ex, fy)
        ell(d, cx - 2, fy + 4, cx + 2, fy + 8, BLACK, BLACK)
        d.point((cx, fy + 7), fill=PINK)
    elif expr == "winking":
        eye_open(d, ex1, fy, pads); eye_closed(d, ex2, fy, pads, up=True)
        mouth_open(d, cx, fy + 3, 4, 3)
    elif expr == "determined":
        eye_open(d, ex1, fy, pads); eye_open(d, ex2, fy, pads)
        brows_angry(d, cx, fy, gap)
        P(d, [(-3, 5), (-2, 5), (-1, 5), (0, 5), (1, 5), (2, 5), (3, 5), (-4, 4), (4, 4)], BLACK, cx, fy)
        cheeks = False
    elif expr == "laughing":
        eye_closed(d, ex1, fy, pads, up=True); eye_closed(d, ex2, fy, pads, up=True)
        mouth_open(d, cx, fy + 3, 5, 5)
    elif expr == "cool":
        rect(d, cx - gap - 4, fy - 4, cx - 1, fy, BLACK, BLACK)
        rect(d, cx + 1, fy - 4, cx + gap + 4, fy, BLACK, BLACK)
        line(d, (cx - 1, fy - 3), (cx + 1, fy - 3), BLACK)
        P(d, [(-gap - 3, -3), (-gap - 2, -3), (-gap - 1, -2), (2, -3), (3, -3), (4, -2)], GLASS, cx, fy)
        P(d, [(-3, 5), (-2, 5), (-1, 5), (0, 5), (1, 4), (2, 4), (3, 3), (4, 3)], BLACK, cx, fy)
        cheeks = False
    if cheeks:
        P(d, [(-gap - 4, 3), (-gap - 3, 3), (gap + 3, 3), (gap + 4, 3)], CHEEK, cx, fy)


def zzz(d, x, y, c=PURPLE):
    for k, (ox, oy, sz) in enumerate([(0, 0, 4), (5, -5, 3)]):
        P(d, [(i, 0) for i in range(sz)], c, x + ox, y + oy)
        P(d, [(sz - 1 - i, i) for i in range(sz)], c, x + ox, y + oy)
        P(d, [(i, sz - 1) for i in range(sz)], c, x + ox, y + oy)


def qmark(im, x0, y0, k=2, c=PURPLE, hi=PURPLE_L):
    QM = ["01110", "10001", "00001", "00010", "00100", "00000", "00100"]
    d = ImageDraw.Draw(im)
    for r, row in enumerate(QM):
        for q, ch in enumerate(row):
            if ch == "1":
                d.rectangle((x0 + q * k, y0 + r * k, x0 + q * k + k - 1, y0 + r * k + k - 1), fill=c)
    d.rectangle((x0 + k, y0, x0 + 2 * k, y0), fill=hi)


def sparkle(im, x, y, c):
    d = ImageDraw.Draw(im)
    for dx, dy in [(0, -2), (0, -1), (0, 0), (0, 1), (0, 2), (-2, 0), (-1, 0), (1, 0), (2, 0)]:
        d.point((x + dx, y + dy), fill=c)


# ---------------------------------------------------------------- accessories (raspberry head)
def acc_wizard(d, cx):
    ell(d, cx - 12, 13, cx + 12, 19, PURPLE_D)
    poly(d, [(cx - 8, 16), (cx + 8, 16), (cx + 3, 6), (cx - 2, 3)], PURPLE)
    poly(d, [(cx - 2, 3), (cx + 3, 6), (cx + 7, 5), (cx + 5, 2)], PURPLE)
    rect(d, cx - 8, 13, cx + 8, 16, GOLD)
    P(d, [(cx - 4, 10), (cx + 1, 8), (cx + 3, 12), (cx - 1, 6)], GOLD)


def acc_astronaut(d, cx):
    d.ellipse((cx - 17, 9, cx + 17, 43), outline=BLACK)
    d.ellipse((cx - 16, 10, cx + 16, 42), outline=(238, 242, 248, 255), width=3)
    d.ellipse((cx - 13, 13, cx + 13, 39), outline=BLACK)
    P(d, [(-9, 17), (-8, 16), (-10, 18), (-7, 15)], GLASS, cx)
    line(d, (cx + 10, 11), (cx + 12, 6), BLACK)
    ell(d, cx + 10, 3, cx + 14, 7, (226, 52, 60, 255))


def acc_pirate(d, cx, fy):
    ell(d, cx - 14, 11, cx + 14, 23, (40, 40, 72, 255))
    rect(d, cx - 14, 17, cx + 14, 22, (40, 40, 72, 255))
    P(d, [(-8, 19), (-2, 16), (4, 19), (9, 16), (-5, 13), (2, 12), (8, 13)], WHITE, cx)
    poly(d, [(cx + 12, 16), (cx + 19, 13), (cx + 18, 20), (cx + 20, 25), (cx + 12, 22)], (40, 40, 72, 255))
    ell(d, cx - 8, fy - 5, cx - 1, fy + 2, BLACK, BLACK)
    line(d, (cx - 8, fy - 4), (cx - 14, fy - 9), BLACK)
    line(d, (cx - 1, fy - 4), (cx + 12, fy - 8), BLACK)


def acc_chef(d, cx):
    ell(d, cx - 13, 6, cx - 3, 17, WHITE)
    ell(d, cx + 3, 6, cx + 13, 17, WHITE)
    ell(d, cx - 6, 2, cx + 6, 15, WHITE)
    rect(d, cx - 9, 13, cx + 9, 18, WHITE)
    P(d, [(cx - 8, 15), (cx - 3, 16), (cx + 4, 15), (cx + 8, 16)], (214, 214, 228, 255))
    d.line((cx - 9, 17, cx + 9, 17), fill=(214, 214, 228, 255))


def acc_knight(d, cx):
    poly(d, [(cx - 14, 23), (cx - 13, 14), (cx - 8, 9), (cx + 8, 9), (cx + 13, 14), (cx + 14, 23)], STEEL)
    rect(d, cx - 14, 20, cx + 14, 23, STEEL_D)
    rect(d, cx - 1, 23, cx + 1, 29, STEEL_D)
    P(d, [(-8, 13), (-7, 12), (-9, 14), (-6, 11)], WHITE, cx)
    poly(d, [(cx - 2, 9), (cx + 3, 9), (cx + 10, 3), (cx + 12, 8), (cx + 7, 13)], PURPLE)


def acc_detective(d, cx):
    ell(d, cx - 14, 13, cx + 14, 20, (150, 105, 65, 255))
    poly(d, [(cx - 8, 16), (cx - 7, 6), (cx + 7, 6), (cx + 8, 16)], (150, 105, 65, 255))
    P(d, [(cx, 6), (cx, 7), (cx, 8)], (96, 64, 36, 255))
    rect(d, cx - 8, 12, cx + 8, 14, BLACK, BLACK)
    # magnifier
    d.ellipse((cx + 5, 32, cx + 15, 42), fill=(214, 238, 248, 255), outline=BLACK, width=2)
    line(d, (cx + 14, 41), (cx + 18, 45), (96, 64, 36, 255))
    P(d, [(7, 35), (8, 34)], WHITE, cx)


def acc_cowboy(d, cx):
    ell(d, cx - 16, 13, cx + 16, 21, (205, 150, 80, 255))
    poly(d, [(cx - 16, 16), (cx - 19, 11), (cx - 13, 14)], (205, 150, 80, 255))
    poly(d, [(cx + 16, 16), (cx + 19, 11), (cx + 13, 14)], (205, 150, 80, 255))
    poly(d, [(cx - 8, 16), (cx - 7, 5), (cx - 2, 7), (cx + 2, 7), (cx + 7, 5), (cx + 8, 16)], (205, 150, 80, 255))
    rect(d, cx - 8, 11, cx + 8, 13, (130, 76, 34, 255), BLACK)
    d.point((cx, 12), fill=GOLD)


def acc_viking(d, cx):
    poly(d, [(cx - 13, 22), (cx - 12, 14), (cx - 7, 9), (cx + 7, 9), (cx + 12, 14), (cx + 13, 22)], STEEL)
    rect(d, cx - 13, 19, cx + 13, 22, STEEL_D)
    P(d, [(-7, 13), (-6, 12), (-8, 14)], WHITE, cx)
    P(d, [(-8, 20), (0, 20), (8, 20)], GOLD, cx)
    horn = (244, 234, 204, 255)
    poly(d, [(cx - 13, 19), (cx - 19, 15), (cx - 20, 8), (cx - 17, 12), (cx - 13, 14)], horn)
    poly(d, [(cx + 13, 19), (cx + 19, 15), (cx + 20, 8), (cx + 17, 12), (cx + 13, 14)], horn)


def acc_hero_back(d, cx):
    poly(d, [(cx - 12, 20), (cx - 21, 44), (cx - 8, 40), (cx - 4, 30)], PURPLE)
    poly(d, [(cx + 12, 20), (cx + 21, 44), (cx + 8, 40), (cx + 4, 30)], PURPLE)


def acc_hero_front(d, cx, fy):
    poly(d, [(cx - 11, fy - 6), (cx + 11, fy - 6), (cx + 12, fy + 1), (cx - 12, fy + 1)], PURPLE)
    for ex in (cx - 5, cx + 5):
        ell(d, ex - 3, fy - 5, ex + 3, fy + 1, WHITE)
        rect(d, ex - 1, fy - 3, ex + 1, fy - 1, BLACK, BLACK)
    # tiny star emblem on the forehead
    P(d, [(0, -9), (-1, -8), (0, -8), (1, -8), (0, -7)], GOLD, cx)


def acc_glasses(im, d, cx, fy, gap=6):
    for ex in (cx - gap, cx + gap):
        tint_ellipse(im, (ex - 4, fy - 6, ex + 4, fy + 3), (200, 232, 245), 0.2)
        d.ellipse((ex - 4, fy - 6, ex + 4, fy + 3), outline=BLACK)
    line(d, (cx - gap + 4, fy - 2), (cx + gap - 4, fy - 2), BLACK)
    line(d, (cx - gap - 4, fy - 2), (cx - gap - 6, fy - 4), BLACK)
    line(d, (cx + gap + 4, fy - 2), (cx + gap + 6, fy - 4), BLACK)


def acc_bowtie(d, cx):
    poly(d, [(cx - 8, 36), (cx, 39), (cx - 8, 42)], PURPLE)
    poly(d, [(cx + 8, 36), (cx, 39), (cx + 8, 42)], PURPLE)
    rect(d, cx - 1, 37, cx + 1, 41, PURPLE_D)


def acc_grad(d, cx):
    poly(d, [(cx - 8, 12), (cx - 8, 19), (cx, 22), (cx + 8, 19), (cx + 8, 12)], (52, 52, 70, 255))
    poly(d, [(cx, 3), (cx + 16, 10), (cx, 17), (cx - 16, 10)], (52, 52, 70, 255))
    line(d, (cx - 15, 10), (cx, 4), (110, 110, 140, 255))
    line(d, (cx, 4), (cx + 15, 10), (110, 110, 140, 255))
    d.point((cx, 10), fill=GOLD)
    line(d, (cx, 10), (cx + 12, 13), GOLD)
    line(d, (cx + 12, 13), (cx + 12, 21), GOLD)
    rect(d, cx + 11, 20, cx + 13, 23, GOLD, GOLD)


def acc_books(d, cx):
    rect(d, cx - 10, 11, cx + 10, 16, PURPLE)
    rect(d, cx - 8, 6, cx + 9, 10, ORANGE)
    rect(d, cx - 7, 1, cx + 7, 5, TURQ)
    for (y0, y1) in ((12, 15), (7, 9), (2, 4)):
        d.line((cx + 7, y0, cx + 7, y1), fill=WHITE)


def acc_scientist(im, d, cx, fy):
    line(d, (cx - 15, fy - 2), (cx + 15, fy - 2), (60, 30, 110, 255))
    for ex in (cx - 5, cx + 5):
        tint_ellipse(im, (ex - 4, fy - 6, ex + 4, fy + 3), (140, 230, 235), 0.45)
        d.ellipse((ex - 5, fy - 7, ex + 5, fy + 4), outline=BLACK)
    # lab-coat lapels
    poly(d, [(cx - 14, 36), (cx, 46), (cx - 14, 46)], WHITE)
    poly(d, [(cx + 14, 36), (cx, 46), (cx + 14, 46)], WHITE)


def acc_crown(d, cx):
    poly(d, [(cx - 9, 16), (cx - 9, 5), (cx - 4, 10), (cx, 3), (cx + 4, 10), (cx + 9, 5), (cx + 9, 16)], PURPLE)
    rect(d, cx - 9, 13, cx + 9, 16, PURPLE_D)
    P(d, [(-6, 14), (0, 14), (6, 14), (0, 7)], GOLD, cx)


# ---------------------------------------------------------------- characters
def raspberry(pal_name, expr, acc=None, cx=24, leaves=True, face_gap=4):
    pal = PAL[pal_name]
    im, d = new()
    fy = 27
    if acc == "hero":
        acc_hero_back(d, cx)
    if leaves and acc is None:
        leaf(d, (cx - 1, 15), (cx - 9, 4), 3.4)
        leaf(d, (cx + 1, 15), (cx + 10, 4), 3.4)
    drupelets(d, cx, pal)
    plate = (176, 150, 214, 255) if pal_name == "blackberry" else pal["body"]
    d.ellipse((cx - 9, fy - 7, cx + 9, fy + 6), fill=plate)
    if acc in ("professor", "bookworm"):
        face_gap = 6
    face(d, cx, fy, expr, gap=face_gap)
    if acc == "wizard": acc_wizard(d, cx)
    elif acc == "astronaut": acc_astronaut(d, cx)
    elif acc == "pirate": acc_pirate(d, cx, fy)
    elif acc == "chef": acc_chef(d, cx)
    elif acc == "knight": acc_knight(d, cx)
    elif acc == "detective": acc_detective(d, cx)
    elif acc == "cowboy": acc_cowboy(d, cx)
    elif acc == "viking": acc_viking(d, cx)
    elif acc == "hero": acc_hero_front(d, cx, fy)
    elif acc == "professor":
        acc_glasses(im, d, cx, fy); acc_bowtie(d, cx)
    elif acc == "bookworm":
        acc_glasses(im, d, cx, fy); acc_books(d, cx)
    elif acc == "grad": acc_grad(d, cx)
    elif acc == "scientist": acc_scientist(im, d, cx, fy)
    elif acc == "crown": acc_crown(d, cx)
    return im, d


def blueberry(expr):
    im, d = new()
    body, hi, lo = (92, 118, 222, 255), (150, 172, 246, 255), (56, 74, 160, 255)
    cx, cy = 24, 28
    d.ellipse((9, 13, 39, 43), fill=body, outline=BLACK)
    P(d, [(13, 20), (14, 19), (15, 18), (16, 17), (13, 21), (14, 20), (17, 16)], hi)
    P(d, [(35, 36), (34, 37), (33, 38), (36, 34), (35, 35)], lo)
    # crown / calyx star
    star = [(24, 12), (26, 15), (30, 15), (27, 17.5), (28, 21), (24, 19), (20, 21), (21, 17.5), (18, 15), (22, 15)]
    poly(d, star, (40, 50, 124, 255))
    face(d, cx, 29, expr, gap=4)
    return im, d


def strawberry(expr):
    im, d = new()
    body, hi, lo = (226, 52, 64, 255), (250, 124, 124, 255), (170, 24, 44, 255)
    d.ellipse((9, 15, 39, 37), fill=body, outline=BLACK)
    poly(d, [(10, 30), (38, 30), (27, 45), (21, 45)], body)
    line(d, (10, 30), (21, 45), BLACK)
    line(d, (38, 30), (27, 45), BLACK)
    d.ellipse((11, 17, 37, 35), fill=body)
    poly(d, [(11, 31), (37, 31), (27, 44), (21, 44)], body)
    P(d, [(13, 21), (14, 20), (15, 19), (16, 19), (13, 22)], hi)
    P(d, [(35, 32), (34, 34), (33, 36)], lo)
    seed = (255, 232, 150, 255)
    for (sx, sy) in [(14, 27), (18, 33), (22, 38), (26, 38), (30, 33), (34, 27), (24, 41), (13, 33), (35, 33), (28, 22), (20, 22)]:
        d.point((sx, sy), fill=seed)
        d.point((sx, sy + 1), fill=seed)
    # leafy cap
    leaf(d, (24, 16), (13, 12), 2.8)
    leaf(d, (24, 16), (35, 12), 2.8)
    leaf(d, (24, 16), (19, 8), 2.6)
    leaf(d, (24, 16), (29, 8), 2.6)
    rect(d, 23, 6, 24, 15, LEAF_D, BLACK)
    face(d, 24, 28, expr, gap=4)
    return im, d


# ---- shape buddies
def shape_buddy(shape, color, expr):
    im, d = new()
    c = color
    hi = tuple(min(255, int(v + (255 - v) * 0.4)) for v in c[:3]) + (255,)
    lo = tuple(int(v * 0.72) for v in c[:3]) + (255,)
    if shape == "triangle":
        poly(d, [(24, 8), (42, 40), (6, 40)], c)
        line(d, (24, 11), (9, 38), hi); line(d, (25, 11), (10, 38), hi)
        line(d, (41, 38), (7, 38), lo); line(d, (40, 37), (8, 37), lo)
        fy, gap = 30, 5
    elif shape == "diamond":
        poly(d, [(24, 4), (43, 24), (24, 44), (5, 24)], c)
        line(d, (24, 7), (8, 24), hi); line(d, (24, 8), (9, 24), hi)
        line(d, (24, 41), (40, 25), lo); line(d, (24, 40), (39, 25), lo)
        fy, gap = 25, 5
    elif shape == "circle":
        d.ellipse((6, 6, 42, 42), fill=c, outline=BLACK)
        P(d, [(11, 17), (12, 15), (14, 13), (16, 11), (18, 10), (11, 18), (12, 16)], hi)
        P(d, [(37, 30), (36, 33), (34, 36), (32, 38), (38, 28)], lo)
        fy, gap = 25, 5
    else:
        d.rounded_rectangle((7, 7, 41, 41), radius=6, fill=c, outline=BLACK)
        line(d, (11, 10), (11, 20), hi); line(d, (12, 9), (20, 9), hi); line(d, (10, 11), (10, 18), hi)
        line(d, (38, 38), (38, 30), lo); line(d, (37, 39), (30, 39), lo)
        fy, gap = 25, 5
    face(d, 24, fy, expr, pads=True, gap=gap, cheeks=False)
    return im, d


# ---- circuit-board creature
def circuit(color, expr):
    im, d = new()
    pcb = color
    trace = tuple(int(v * 0.68) for v in color[:3]) + (255,)
    hi = tuple(min(255, int(v + (255 - v) * 0.35)) for v in color[:3]) + (255,)
    # gold pins ("hair")
    for px_ in range(11, 38, 4):
        rect(d, px_, 4, px_ + 2, 9, GOLD, BLACK)
    d.rounded_rectangle((6, 9, 42, 42), radius=4, fill=pcb, outline=BLACK)
    # traces
    for pts in ([(10, 14), (10, 20), (14, 24)], [(38, 14), (38, 20), (34, 24)],
                [(10, 38), (14, 34), (14, 30)], [(38, 38), (34, 34), (34, 30)]):
        for a, b in zip(pts, pts[1:]):
            line(d, a, b, trace)
    # mounting holes
    for hx, hy in [(10, 13), (38, 13), (10, 38), (38, 38)]:
        ell(d, hx - 1, hy - 1, hx + 1, hy + 1, (250, 249, 245, 255), trace)
    # IC chip + tiny capacitor accents
    rect(d, 28, 33, 36, 39, (52, 52, 64, 255), BLACK)
    for pxx in (29, 31, 33, 35):
        d.point((pxx, 40), fill=STEEL)
    ell(d, 11, 34, 15, 38, GOLD, BLACK)
    P(d, [(10, 11), (11, 11), (12, 11)], hi)
    if expr == "cool":
        # visor instead of eyes
        rect(d, 11, 21, 37, 27, BLACK, BLACK)
        P(d, [(13, 23), (14, 23), (15, 22), (30, 23), (31, 23), (32, 22)], GLASS)
        P(d, [(20, 32), (21, 32), (22, 32), (23, 32), (24, 31), (25, 31), (26, 30)], BLACK)
    else:
        face(d, 24, 27, expr, pads=True, gap=6, cheeks=False)
    return im, d


# ---- desert
def cactus(expr, acc=None):
    im, d = new()
    body, hi, lo = (92, 168, 80, 255), (150, 210, 116, 255), (58, 120, 62, 255)
    # arms
    d.rounded_rectangle((7, 17, 14, 34), radius=3, fill=body, outline=BLACK)
    rect(d, 12, 28, 18, 34, body, body)
    d.rounded_rectangle((34, 12, 41, 28), radius=3, fill=body, outline=BLACK)
    rect(d, 30, 22, 36, 28, body, body)
    # trunk
    d.rounded_rectangle((15, 7, 33, 44), radius=8, fill=body, outline=BLACK)
    line(d, (18, 12), (18, 38), hi); line(d, (19, 12), (19, 30), hi)
    line(d, (30, 14), (30, 40), lo)
    line(d, (9, 20), (9, 30), hi)
    line(d, (39, 15), (39, 24), lo)
    for sx, sy in [(16, 14), (32, 18), (17, 33), (31, 36), (10, 24), (38, 20)]:
        d.point((sx, sy), fill=(238, 244, 214, 255))
    fy = 27
    if expr == "cool":
        face(d, 24, fy, "cool", gap=4)
    else:
        face(d, 24, fy, expr, gap=4, cheeks=True)
    if acc == "flower":
        _flower(d, 24, 6, (244, 120, 160, 255))
        _flower(d, 10, 16, (255, 190, 80, 255))
    if acc == "cowboy":
        acc_cowboy_cactus(d)
    return im, d


def _flower(d, x, y, petal):
    for ox, oy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
        ell(d, x + ox - 1, y + oy - 1, x + ox + 1, y + oy + 1, petal, petal)
    d.point((x, y), fill=GOLD)
    d.rectangle((x - 1, y - 1, x + 1, y + 1), outline=None)


def acc_cowboy_cactus(d):
    cx = 24
    ell(d, cx - 16, 7, cx + 16, 15, (205, 150, 80, 255))
    poly(d, [(cx - 16, 10), (cx - 19, 5), (cx - 13, 8)], (205, 150, 80, 255))
    poly(d, [(cx + 16, 10), (cx + 19, 5), (cx + 13, 8)], (205, 150, 80, 255))
    poly(d, [(cx - 8, 10), (cx - 7, 0), (cx - 2, 2), (cx + 2, 2), (cx + 7, 0), (cx + 8, 10)], (205, 150, 80, 255))
    rect(d, cx - 8, 6, cx + 8, 8, (130, 76, 34, 255), BLACK)


def sun(expr):
    im, d = new()
    body, hi, ray = (255, 196, 48, 255), (255, 232, 130, 255), (236, 107, 0, 255)
    cx = cy = 24
    for k in range(8):
        a = k * math.pi / 4
        tip = (cx + math.cos(a) * 22, cy + math.sin(a) * 22)
        l = (cx + math.cos(a - 0.30) * 15, cy + math.sin(a - 0.30) * 15)
        r = (cx + math.cos(a + 0.30) * 15, cy + math.sin(a + 0.30) * 15)
        poly(d, [l, tip, r], ray)
    d.ellipse((10, 10, 38, 38), fill=body, outline=BLACK)
    P(d, [(14, 18), (15, 16), (17, 14), (19, 13), (14, 19), (16, 15)], hi)
    P(d, [(34, 28), (33, 31), (31, 34), (29, 35)], (240, 150, 20, 255))
    face(d, 24, 25, expr, gap=4)
    return im, d


# ---------------------------------------------------------------- rendering
def outline_pass(im):
    w, h = im.size
    src = im.load()
    out = im.copy()
    o = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] and src[nx, ny] != BLACK:
                        o[x, y] = BLACK
                        break
    return out


def render(sprite, bg, size=480):
    spr = outline_pass(sprite)
    big = spr.resize((G * S, G * S), Image.NEAREST)
    N = G * S
    base = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ImageDraw.Draw(base).ellipse((0, 0, N - 1, N - 1), fill=bg)
    base = Image.alpha_composite(base, big)
    mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, N - 1, N - 1), fill=255)
    out = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    out.paste(base, (0, 0), mask)
    ImageDraw.Draw(out).ellipse((0, 0, N - 1, N - 1), outline=BLACK, width=8)
    if size != N:
        out = out.resize((size, size), Image.LANCZOS if size < N else Image.NEAREST)
    return out
