"""
Small hand-drawn icons used in headers (gear/settings, back chevron
lives in topbar.py since it's only ever used there). Kept as plain
drawing functions - no classes needed for something this small.
"""

import math

import pygame


def _scaled(points, rect, view=24):
    sx = rect.width / view
    sy = rect.height / view
    return [(rect.left + x * sx, rect.top + y * sy) for x, y in points]


def draw_trash(surface, rect, color, width=2):
    """A simple trash-can glyph (lid, handle, body) matching the
    wireframe's delete icon, scaled to fit `rect`."""
    pygame.draw.lines(surface, color, False, _scaled([(4, 7), (20, 7)], rect), width)
    pygame.draw.lines(surface, color, False, _scaled([(9, 7), (9, 4), (15, 4), (15, 7)], rect), width)
    pygame.draw.lines(surface, color, False, _scaled([(6, 7), (7, 20), (17, 20), (18, 7)], rect), width)


def draw_gear(surface, center, radius, color, bg_color, teeth=8, tooth_depth=0.24, hole_ratio=0.4):
    """A simple gear silhouette: an alternating-radius polygon (the
    teeth) with a bg-colored hole punched in the middle, matching the
    wireframe's settings-shortcut icon closely enough at icon size."""
    outer_r = radius
    inner_r = radius * (1 - tooth_depth)
    n = teeth * 2
    points = []
    for i in range(n):
        angle = (math.pi / teeth) * i - math.pi / 2
        r = outer_r if i % 2 == 0 else inner_r
        points.append((center[0] + r * math.cos(angle), center[1] + r * math.sin(angle)))
    pygame.draw.polygon(surface, color, points)

    hole_r = radius * hole_ratio
    pygame.draw.circle(surface, bg_color, center, hole_r)
    pygame.draw.circle(surface, color, center, hole_r, width=2)
