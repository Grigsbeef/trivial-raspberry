import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from PIL import Image, ImageDraw, ImageFont
import avlib as A
import avlib2 as B

OUT = sys.argv[1] if len(sys.argv) > 1 else 'avatar_preview'
os.makedirs(OUT, exist_ok=True)

LAV, MINT, PEACH, SKY, BUTTER, BLUSH = (
    (230, 223, 240, 255), (214, 232, 230, 255), (252, 230, 210, 255),
    (214, 230, 244, 255), (250, 240, 200, 255), (248, 222, 226, 255))
CYC = [LAV, MINT, PEACH, SKY, BUTTER, BLUSH]


def ber(pal, expr, acc=None, **kw):
    def f():
        im, d = A.raspberry(pal, expr, acc, **kw)
        if expr == "sleepy":
            A.zzz(d, 5, 14);
        return im
    return f


def first_berry():
    im, d = A.raspberry("crimson", "happy", cx=27)
    A.qmark(im, 6, 10)
    return im


def golden_cool():
    im, d = A.raspberry("gold", "cool")
    A.sparkle(im, 8, 11, A.PURPLE_L); A.sparkle(im, 40, 9, (255, 214, 90, 255))
    return im


def wrap(fn):
    return lambda: fn()[0]


# (name, builder, bg)
AV = [
    # --- raspberry family
    ("Berry",            first_berry, LAV),
    ("Sleepy Berry",     ber("crimson", "sleepy"), SKY),
    ("Surprised Berry",  ber("crimson", "surprised"), BUTTER),
    ("Winking Berry",    ber("crimson", "winking"), MINT),
    ("Determined Berry", ber("crimson", "determined"), PEACH),
    ("Laughing Berry",   ber("crimson", "laughing"), BLUSH),
    ("Wizard Berry",     ber("yellow", "happy", "wizard"), LAV),
    ("Astronaut Berry",  ber("blue", "happy", "astronaut"), PEACH),
    ("Pirate Berry",     ber("green", "determined", "pirate"), SKY),
    ("Chef Berry",       ber("pink", "happy", "chef"), MINT),
    ("Knight Berry",     ber("orange", "determined", "knight"), SKY),
    ("Detective Berry",  ber("teal", "surprised", "detective"), BLUSH),
    ("Cowboy Berry",     ber("purple", "winking", "cowboy"), PEACH),
    ("Viking Berry",     ber("sky", "determined", "viking"), BLUSH),
    ("Hero Berry",       ber("lime", "happy", "hero"), LAV),
    ("Professor Berry",  ber("mint", "happy", "professor"), BLUSH),
    ("Graduate Berry",   ber("magenta", "laughing", "grad"), MINT),
    ("Bookworm Berry",   ber("indigo", "happy", "bookworm"), BUTTER),
    ("Scientist Berry",  ber("slate", "surprised", "scientist"), PEACH),
    ("Golden Berry",     golden_cool, MINT),
    ("Golden King",      ber("gold", "happy", "crown"), LAV),
    # --- berry cousins
    ("Blueberry",        wrap(lambda: A.blueberry("happy")), PEACH),
    ("Cool Blueberry",   wrap(lambda: A.blueberry("cool")), BUTTER),
    ("Sleepy Blueberry", lambda: (lambda r: (A.zzz(r[1], 5, 14), r[0])[1])(A.blueberry("sleepy")), MINT),
    ("Blackberry",       ber("blackberry", "happy"), BLUSH),
    ("Winking Blackberry", ber("blackberry", "winking"), BUTTER),
    ("Strawberry",       wrap(lambda: A.strawberry("happy")), SKY),
    ("Surprised Strawberry", wrap(lambda: A.strawberry("surprised")), LAV),
    ("Laughing Strawberry", wrap(lambda: A.strawberry("laughing")), MINT),
    # --- quiz-night objects & critters (replace the old shape buddies)
    ("Trophy",           wrap(lambda: B.trophy("happy")), LAV),
    ("Lightbulb",        wrap(lambda: B.bulb("happy")), SKY),
    ("Stopwatch",        wrap(lambda: B.stopwatch("surprised")), BUTTER),
    ("Buzzer",           wrap(lambda: B.buzzer("determined")), MINT),
    ("Question Block",   wrap(lambda: B.qblock("happy")), SKY),
    ("Pi Berry",         wrap(lambda: B.pi_berry("happy")), PEACH),
    ("Retro Alien",      wrap(lambda: B.alien("happy")), LAV),
    ("Brain",            wrap(lambda: B.brain("winking")), MINT),
    ("Owl",              wrap(lambda: B.owl()), BUTTER),
    # --- circuit-board creatures
    ("Circuit Green",    wrap(lambda: A.circuit((46, 150, 86, 255), "happy")), BUTTER),
    ("Circuit Purple",   wrap(lambda: A.circuit((120, 80, 196, 255), "happy")), MINT),
    ("Circuit Visor",    wrap(lambda: A.circuit((36, 128, 190, 255), "cool")), PEACH),
    ("Circuit Sleepy",   wrap(lambda: A.circuit((240, 130, 40, 255), "sleepy")), SKY),
    ("Circuit Surprised", wrap(lambda: A.circuit((74, 160, 150, 255), "surprised")), BLUSH),
    # --- desert set
    ("Cactus",           wrap(lambda: A.cactus("happy")), PEACH),
    ("Blooming Cactus",  wrap(lambda: A.cactus("winking", "flower")), SKY),
    ("Cool Cactus",      wrap(lambda: A.cactus("cool")), BUTTER),
    ("Sleepy Cactus",    lambda: (lambda r: (A.zzz(r[1], 6, 10), r[0])[1])(A.cactus("sleepy")), LAV),
    ("Cowboy Cactus",    wrap(lambda: A.cactus("happy", "cowboy")), SKY),
    ("Sun",              wrap(lambda: A.sun("happy")), (206, 226, 240, 255)),
    ("Cool Sun",         wrap(lambda: A.sun("cool")), LAV),
    ("Laughing Sun",     wrap(lambda: A.sun("laughing")), (206, 226, 240, 255)),
]
assert len(AV) == 51, len(AV)

FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17)
FONT_B = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 17)

full = []
for i, (name, build, bg) in enumerate(AV, 1):
    spr = build()
    av = A.render(spr, bg)
    av.save(f"{OUT}/{i:02d}_{name.lower().replace(' ', '_')}.png")
    full.append((i, name, av))


def sheet(items, path, cols=5, cell=220):
    rows = (len(items) + cols - 1) // cols
    pad, lab = 14, 30
    W = cols * (cell + pad) + pad
    H = rows * (cell + lab + pad) + pad
    sh = Image.new("RGB", (W, H), (250, 249, 245))
    d = ImageDraw.Draw(sh)
    for k, (i, name, av) in enumerate(items):
        r, c = divmod(k, cols)
        x = pad + c * (cell + pad)
        y = pad + r * (cell + lab + pad)
        small = av.resize((cell, cell), Image.LANCZOS)
        sh.paste(small, (x, y), small)
        txt = f"{i}. {name}"
        tw = d.textlength(txt, font=FONT_B)
        d.text((x + (cell - tw) / 2, y + cell + 4), txt, font=FONT_B, fill=(23, 23, 23))
    sh.save(path)


sheet(full[0:20], f"{OUT}/sheet_1_raspberry_family.png")
sheet(full[20:40], f"{OUT}/sheet_2_cousins_and_shapes.png")
sheet(full[40:51], f"{OUT}/sheet_3_circuit_and_desert.png")

# all 50 at in-game size (64px) to check they read small
cols, sz, pad = 10, 64, 12
W = cols * (sz + pad) + pad
H = 6 * (sz + pad) + pad
sh = Image.new("RGB", (W, H), (250, 249, 245))
for k, (i, name, av) in enumerate(full):
    r, c = divmod(k, cols)
    s = av.resize((sz, sz), Image.LANCZOS)
    sh.paste(s, (pad + c * (sz + pad), pad + r * (sz + pad)), s)
sh.save(f"{OUT}/sheet_4_all_at_game_size.png")
print("done", len(full))
