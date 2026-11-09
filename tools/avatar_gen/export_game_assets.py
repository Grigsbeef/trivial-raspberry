"""Render every approved avatar into quiz_app/assets/avatars/avatar_NN.png
(NN = zero-based avatar id) plus quiz_app/avatars.py's name list source.

Run from this folder:  python3 export_game_assets.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw  # noqa: E402

PX = 4          # sprite pixel -> output pixels (48 * 4 = 192)
SUPER = 4       # supersample factor for smooth circle edge / ring
RING = 3        # ring thickness in output pixels

tmp = tempfile.mkdtemp()
sys.argv = ["build_all.py", tmp]
import build_all as B  # noqa: E402  (renders previews into tmp as a side effect)
A = B.A

OUT = os.path.normpath(os.path.join(HERE, "..", "..", "quiz_app", "assets", "avatars"))
os.makedirs(OUT, exist_ok=True)


def render_game(sprite, bg):
    N = A.G * PX
    spr = A.outline_pass(sprite).resize((N, N), Image.NEAREST)
    big = N * SUPER
    base = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    base.paste(Image.new("RGBA", (N, N), bg), (0, 0))
    base = Image.alpha_composite(base, spr)
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    mask = mask.resize((N, N), Image.LANCZOS)
    out = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    out.paste(base, (0, 0), mask)
    ring = Image.new("L", (big, big), 0)
    ImageDraw.Draw(ring).ellipse((0, 0, big - 1, big - 1), outline=255, width=RING * SUPER)
    ring = ring.resize((N, N), Image.LANCZOS)
    out.paste(Image.new("RGBA", (N, N), A.BLACK), (0, 0), ring)
    return out


for old in os.listdir(OUT):
    if old.startswith("avatar_") and old.endswith(".png"):
        os.remove(os.path.join(OUT, old))

names = []
for i, (name, build, bg) in enumerate(B.AV):
    render_game(build(), bg).save(os.path.join(OUT, f"avatar_{i:02d}.png"), optimize=True)
    names.append(name)

print(len(names), "avatars written to", OUT)
print(repr(names))
