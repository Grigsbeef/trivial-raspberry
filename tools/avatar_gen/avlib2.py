"""Quiz-night objects and critters (replacement set for the shape buddies)."""
import math
from avlib import *  # noqa: F401,F403  (new, P, ell, poly, rect, line, leaf, face, PAL, colors...)


def trophy(expr="happy"):
    im, d = new()
    body, hi, lo = (250, 200, 50, 255), (255, 240, 150, 255), (204, 140, 10, 255)
    for x0, x1 in ((6, 16), (32, 42)):                       # handles
        d.ellipse((x0, 11, x1, 23), fill=body, outline=BLACK)
        d.ellipse((x0 + 3, 14, x1 - 3, 20), fill=(0, 0, 0, 0), outline=BLACK)
    poly(d, [(13, 10), (35, 10), (34, 22), (30, 30), (18, 30), (14, 22)], body)
    rect(d, 11, 7, 37, 11, (255, 224, 104, 255))             # rim
    rect(d, 21, 30, 27, 35, body)                            # stem
    rect(d, 14, 35, 34, 41, lo)                              # base
    rect(d, 19, 37, 29, 39, hi, hi)
    line(d, (16, 14), (16, 22), hi); line(d, (17, 13), (17, 16), hi)
    P(d, [(33, 26), (32, 27), (31, 28)], lo)
    face(d, 24, 19, expr, gap=4)
    return im, d


def bulb(expr="happy"):
    im, d = new()
    glass, hi = (255, 236, 110, 255), (255, 252, 204, 255)
    cx, cy = 24, 21
    for ang in (-90, -50, -130, -12, -168):                  # glow rays
        a = math.radians(ang)
        d.line((cx + math.cos(a) * 17, cy + math.sin(a) * 16,
                cx + math.cos(a) * 21, cy + math.sin(a) * 20), fill=(255, 168, 28, 255), width=2)
    rect(d, 18, 30, 30, 36, glass)                           # neck
    d.ellipse((11, 9, 37, 33), fill=glass, outline=BLACK)
    d.rectangle((19, 30, 29, 35), fill=glass)
    rect(d, 18, 36, 30, 41, STEEL)                           # screw base
    line(d, (19, 38), (29, 38), STEEL_D); line(d, (19, 40), (29, 40), STEEL_D)
    rect(d, 21, 41, 27, 43, (52, 52, 64, 255))
    P(d, [(15, 14), (16, 13), (17, 12), (14, 15), (14, 16), (15, 15)], hi)
    face(d, cx, 21, expr, gap=4)
    return im, d


def stopwatch(expr="happy"):
    im, d = new()
    red = (226, 60, 72, 255)
    rect(d, 20, 2, 28, 5, STEEL)                             # crown button
    rect(d, 22, 5, 26, 9, STEEL_D)
    poly(d, [(33, 11), (37, 8), (40, 11), (36, 14)], STEEL)   # side button
    d.ellipse((5, 8, 43, 45), fill=red, outline=BLACK)
    d.ellipse((9, 12, 39, 41), fill=(250, 250, 246, 255), outline=BLACK)
    P(d, [(10, 20), (11, 18), (12, 16), (14, 14)], (255, 160, 168, 255))   # bezel shine
    for pts in ([(24, 14), (24, 15)], [(24, 38), (24, 39)], [(11, 26), (12, 26)], [(36, 26), (37, 26)]):
        P(d, pts, (96, 96, 112, 255))
    face(d, 24, 28, expr, gap=4)
    return im, d


def buzzer(expr="happy"):
    im, d = new()
    red, hi, lo = (226, 52, 60, 255), (250, 136, 136, 255), (170, 24, 44, 255)
    d.ellipse((9, 4, 39, 34), fill=red, outline=BLACK)
    P(d, [(14, 14), (15, 12), (17, 10), (19, 8), (14, 15), (16, 11)], hi)
    P(d, [(35, 25), (34, 27), (32, 29)], lo)
    poly(d, [(6, 29), (42, 29), (44, 36), (4, 36)], (70, 74, 94, 255))
    line(d, (8, 30), (40, 30), (118, 124, 150, 255))
    line(d, (6, 33), (42, 33), GOLD)
    rect(d, 11, 36, 37, 42, (50, 54, 72, 255))
    face(d, 24, 18, expr, gap=4)
    return im, d


def qblock(expr="happy"):
    im, d = new()
    body, hi, lo = (240, 170, 40, 255), (255, 214, 110, 255), (184, 104, 8, 255)
    d.rounded_rectangle((7, 7, 41, 41), radius=8, fill=body, outline=BLACK)
    d.rounded_rectangle((10, 10, 38, 38), radius=5, outline=lo)
    for x, y in ((14, 14), (33, 14), (14, 33), (33, 33)):
        P(d, [(x, y), (x + 1, y)], lo); P(d, [(x - 0, y - 0)], hi)
        qmark(im, 19, 10, k=2, c=(120, 64, 0, 255), hi=(176, 110, 20, 255))
    face(d, 24, 32, expr, gap=5)
    return im, d


def pi_berry(expr="happy"):
    im, d = new()
    pal = PAL["crimson"]
    body, hi, lo = pal["body"], pal["hi"], pal["lo"]
    leaf(d, (23, 13), (16, 4), 3.2)
    leaf(d, (25, 13), (32, 4), 3.2)
    d.rounded_rectangle((12, 26, 21, 41), radius=3, fill=body, outline=BLACK)
    d.rounded_rectangle((27, 26, 36, 41), radius=3, fill=body, outline=BLACK)
    d.rounded_rectangle((7, 11, 41, 27), radius=5, fill=body, outline=BLACK)
    d.rectangle((13, 26, 20, 28), fill=body)
    d.rectangle((28, 26, 35, 28), fill=body)
    for x, y in ((10, 14), (37, 14), (14, 31), (14, 36), (29, 31), (29, 36)):   # drupelet shine
        P(d, [(x, y), (x + 1, y), (x, y + 1)], hi)
    for x, y in ((19, 36), (34, 36), (19, 32), (34, 32), (9, 23), (38, 23)):
        P(d, [(x, y)], lo)
    face(d, 24, 19, expr, gap=4)
    return im, d


def alien(expr="happy"):
    im, d = new()
    body, hi, lo = (120, 208, 72, 255), (190, 242, 140, 255), (66, 146, 40, 255)
    pink = (238, 104, 176, 255)
    line(d, (17, 12), (14, 7), BLACK); line(d, (31, 12), (34, 7), BLACK)
    ell(d, 11, 4, 16, 9, pink); ell(d, 32, 4, 37, 9, pink)
    d.rounded_rectangle((16, 34, 32, 43), radius=3, fill=body, outline=BLACK)       # body
    ell(d, 9, 32, 16, 40, body); ell(d, 32, 32, 39, 40, body)                       # arms
    d.rounded_rectangle((8, 11, 40, 36), radius=9, fill=body, outline=BLACK)         # head
    P(d, [(12, 17), (13, 15), (15, 13), (17, 12), (12, 18)], hi)
    P(d, [(36, 30), (35, 32), (33, 34)], lo)
    rect(d, 21, 39, 27, 41, lo, lo)                                                  # belly panel
    face(d, 24, 24, expr, pads=True, gap=6, cheeks=False)
    return im, d


def brain(expr="winking"):
    im, d = new()
    body, hi, lo = (246, 150, 178, 255), (255, 206, 220, 255), (206, 96, 132, 255)
    rect(d, 21, 38, 27, 44, lo)                                                     # stem
    cs = [(16, 20, 9), (32, 20, 9), (14, 30, 8), (34, 30, 8), (24, 32, 10), (24, 18, 8)]
    for x, y, r in cs:
        d.ellipse((x - r, y - r, x + r, y + r), fill=body, outline=BLACK)
    for x, y, r in cs:
        d.ellipse((x - r + 1, y - r + 1, x + r - 1, y + r - 1), fill=body)
    # centre groove + folds, mirrored left/right
    P(d, [(24, 9), (24, 10), (24, 11), (23, 12), (23, 13), (24, 14), (24, 15), (24, 16), (24, 17), (24, 18)], lo)
    P(d, [(24, 37), (24, 38)], lo)
    for mx in (lambda x: x, lambda x: 48 - x):
        # top fold: long wavy line across the upper lobe
        P(d, [(9, 18), (10, 17), (11, 16), (12, 16), (13, 17), (14, 17), (15, 16), (16, 15), (17, 15), (18, 16), (19, 16), (20, 15)] and
          [(mx(x), y) for x, y in [(9, 18), (10, 17), (11, 16), (12, 16), (13, 17), (14, 17), (15, 16), (16, 15), (17, 15), (18, 16), (19, 16), (20, 15)]], lo)
        # side fold
        P(d, [(mx(x), y) for x, y in [(8, 24), (9, 25), (10, 25), (11, 24), (12, 24), (13, 25)]], lo)
        # low fold
        P(d, [(mx(x), y) for x, y in [(9, 33), (10, 34), (11, 34), (12, 33), (13, 33), (14, 34), (15, 35)]], lo)
        # tiny top fold near the groove
        P(d, [(mx(x), y) for x, y in [(19, 11), (20, 12), (21, 12), (22, 11)]], lo)
    P(d, [(11, 14), (12, 13), (13, 12), (10, 15)], hi)
    d.ellipse((15, 21, 33, 36), fill=(255, 218, 230, 255))                          # face plate
    face(d, 24, 28, expr, gap=5)
    return im, d


def owl(expr="happy"):
    im, d = new()
    br, hi, lo = (150, 104, 66, 255), (200, 160, 108, 255), (104, 68, 38, 255)
    navy = (52, 52, 70, 255)
    d.ellipse((5, 26, 14, 43), fill=lo, outline=BLACK)                              # wings
    d.ellipse((34, 26, 43, 43), fill=lo, outline=BLACK)
    d.ellipse((9, 14, 39, 45), fill=br, outline=BLACK)                              # body
    d.ellipse((16, 35, 32, 45), fill=hi)                                            # belly
    for x, y in ((20, 39), (24, 41), (28, 39)):
        P(d, [(x - 1, y), (x, y + 1), (x + 1, y)], br)
    for x0 in (12, 25):                                                             # eyes
        d.ellipse((x0, 21, x0 + 11, 33), fill=WHITE, outline=BLACK)
        rect(d, x0 + 4, 25, x0 + 7, 29, BLACK, BLACK)
        P(d, [(x0 + 4, 25)], WHITE)
    poly(d, [(22, 31), (26, 31), (24, 36)], (240, 150, 30, 255))                    # beak
    P(d, [(12, 35), (13, 35), (34, 35), (35, 35)], CHEEK)
    poly(d, [(16, 13), (16, 18), (24, 21), (32, 18), (32, 13)], navy)               # cap
    poly(d, [(24, 4), (39, 10), (24, 16), (9, 10)], navy)
    line(d, (11, 10), (24, 5), (110, 110, 140, 255)); line(d, (24, 5), (37, 10), (110, 110, 140, 255))
    d.point((24, 10), fill=GOLD)
    line(d, (24, 10), (35, 12), GOLD); line(d, (35, 12), (35, 19), GOLD)
    rect(d, 34, 18, 36, 22, GOLD, GOLD)
    return im, d
