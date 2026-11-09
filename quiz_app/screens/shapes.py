"""
The four answer-shape glyphs (triangle/diamond/circle/square) and the
code that draws them - shared by the Gameplay screen's answer tiles,
Interim Results' "correct answer" chip, and the falling-shapes
background decoration (falling_shapes.py).

Pulled out into its own module, separate from gameplay_screen.py where
this used to live, so that falling_shapes.py (which gameplay_screen.py
now also imports, for its own background decoration) doesn't have to
import gameplay_screen.py to get it - that would be a circular import
(gameplay_screen -> falling_shapes -> gameplay_screen), and whether it
actually broke at runtime would depend on which screen happened to get
imported first.
"""

import pygame

SHAPES = ["triangle", "diamond", "circle", "square"]


def draw_shape_glyph(surface, rect, shape, color, width=3):
    cx, cy = rect.center
    if shape == "triangle":
        r = min(rect.width, rect.height) * 0.5
        points = [(cx, cy - r), (cx + r * 0.95, cy + r * 0.75), (cx - r * 0.95, cy + r * 0.75)]
        pygame.draw.polygon(surface, color, points, width=width)
    elif shape == "diamond":
        r = min(rect.width, rect.height) * 0.5
        points = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        pygame.draw.polygon(surface, color, points, width=width)
    elif shape == "circle":
        r = min(rect.width, rect.height) * 0.5
        pygame.draw.circle(surface, color, (cx, cy), r, width=width)
    else:  # square
        r = min(rect.width, rect.height) * 0.5
        square = pygame.Rect(0, 0, r * 1.7, r * 1.7)
        square.center = (cx, cy)
        pygame.draw.rect(surface, color, square, width=width)
