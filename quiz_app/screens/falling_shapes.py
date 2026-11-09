"""
Shared "falling shapes" background decoration for the admin screens'
side margins - faint triangle/diamond/circle/square outlines (the
same four shapes, and the same glyph-drawing code, as the Gameplay
screen's answer tiles) drifting slowly down from top to bottom and
looping back up, so the wide 1280px landscape canvas's side margins
read as part of the page rather than bare, empty space.

Used by every admin screen except Lobby (its margins are already busy
with the room code/QR panel and the player roster) and Settings (a
short, utilitarian form with no real margins to speak of). Each screen
owns its own FallingShapesDecoration instance (not a shared singleton)
so screens can be at different points in the fall animation, and so a
screen's layout always matches ITS OWN content-column width rather
than whichever screen last called layout().

Usage, in a screen that already computes `pad`/`CONTENT_W` for its own
centered content column in on_enter():

    self._decor = FallingShapesDecoration()            # __init__
    self._decor.layout(w, h, pad, pad + CONTENT_W)      # on_enter
    self._decor.update(dt, app.surface.get_height())    # update
    self._decor.draw(surface)                           # draw, FIRST -
                                                          # before anything
                                                          # else, so it's
                                                          # always behind
                                                          # the real content
"""

import random

import pygame

from .. import colors
from .shapes import SHAPES as _SHAPES
from .shapes import draw_shape_glyph as _draw_shape_glyph

_SEED = 7  # fixed, not time-based - a stable, reproducible scatter
_PER_SIDE = 6
_MIN_SIZE = 22
_MAX_SIZE = 46
_MIN_SPEED = 16  # px/sec - slow enough to read as ambient, not distracting
_MAX_SPEED = 38
_EDGE_PAD = 16  # keep clear of the screen edge and the content column
_MIN_BAND_W = 40  # a margin narrower than this isn't worth decorating


class FallingShapesDecoration:
    def __init__(self, seed=_SEED, per_side=_PER_SIDE):
        self._seed = seed
        self._per_side = per_side
        self.shapes = []

    def layout(self, w, h, content_left, content_right):
        """(Re)build the scatter for this screen's canvas size and
        content-column bounds. Confined to the two bands outside
        [content_left, content_right] by construction - a margin too
        thin to hold even one shape comfortably (e.g. Gameplay's wide
        1120px content column leaves only a sliver on each side) is
        simply skipped rather than crowded, and shapes shrink to fit
        a narrow-but-usable margin rather than overflowing it."""
        rng = random.Random(self._seed)
        bands = [
            (_EDGE_PAD, content_left - _EDGE_PAD),
            (content_right + _EDGE_PAD, w - _EDGE_PAD),
        ]
        shapes = []
        for band_left, band_right in bands:
            band_w = band_right - band_left
            if band_w < _MIN_BAND_W:
                continue
            max_size = min(_MAX_SIZE, band_w)
            min_size = min(_MIN_SIZE, max_size)
            for _ in range(self._per_side):
                size = rng.uniform(min_size, max_size)
                shapes.append({
                    "shape": rng.choice(_SHAPES),
                    "x": rng.uniform(band_left + size / 2, band_right - size / 2),
                    "y": rng.uniform(-h, h),  # staggered so they aren't all in lockstep
                    "size": size,
                    "speed": rng.uniform(_MIN_SPEED, _MAX_SPEED),
                })
        self.shapes = shapes

    def update(self, dt, h):
        for shape in self.shapes:
            shape["y"] += shape["speed"] * dt
            if shape["y"] - shape["size"] > h:
                shape["y"] = -shape["size"]  # loop back to above the top edge

    def draw(self, surface):
        for shape in self.shapes:
            rect = pygame.Rect(0, 0, shape["size"], shape["size"])
            rect.center = (shape["x"], shape["y"])
            _draw_shape_glyph(surface, rect, shape["shape"], colors.LINE, width=2)
