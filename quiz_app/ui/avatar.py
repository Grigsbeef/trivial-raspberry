"""
Avatars on the host screen.

draw_avatar() with an avatar_id draws that player's pixel-art avatar
(see quiz_app/avatars.py); with no avatar_id (or an unknown one, or if
the image file is missing) it falls back to the generic placeholder
"person" glyph - a filled circle with a tiny head-and-shoulders. The
start screen's profile icon uses the placeholder on purpose.
"""

import pygame

from .. import colors
from ..avatars import AVATAR_COUNT, avatar_path

_source_cache = {}   # avatar_id -> full-size surface (or None if unavailable)
_scaled_cache = {}   # (avatar_id, diameter) -> smoothscaled surface


def _source(avatar_id):
    if avatar_id in _source_cache:
        return _source_cache[avatar_id]
    surf = None
    path = avatar_path(avatar_id)
    if path is not None:
        try:
            surf = pygame.image.load(path).convert_alpha()
        except (pygame.error, FileNotFoundError):
            surf = None
    _source_cache[avatar_id] = surf
    return surf


def _scaled(avatar_id, diameter):
    key = (avatar_id, diameter)
    cached = _scaled_cache.get(key)
    if cached is None:
        src = _source(avatar_id)
        if src is None:
            return None
        cached = pygame.transform.smoothscale(src, (diameter, diameter))
        _scaled_cache[key] = cached
    return cached


def draw_avatar(surface, center, radius, avatar_id=None):
    if isinstance(avatar_id, int) and not isinstance(avatar_id, bool) and 0 <= avatar_id < AVATAR_COUNT:
        img = _scaled(avatar_id, int(radius * 2))
        if img is not None:
            surface.blit(img, img.get_rect(center=center))
            pygame.draw.circle(surface, colors.INK, center, radius, width=2)
            return

    pygame.draw.circle(surface, colors.PLACEHOLDER, center, radius)
    pygame.draw.circle(surface, colors.INK, center, radius, width=2)

    head_r = radius * 0.32
    head_center = (center[0], center[1] - radius * 0.18)
    pygame.draw.circle(surface, colors.INK, head_center, head_r)

    shoulder_rect = pygame.Rect(0, 0, radius * 1.5, radius * 1.1)
    shoulder_rect.center = (center[0], center[1] + radius * 0.85)
    pygame.draw.ellipse(surface, colors.INK, shoulder_rect)
