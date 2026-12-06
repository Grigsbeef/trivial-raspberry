"""
Loads quiz pictures (see storage.image_path) as pygame surfaces scaled to
a requested size, cached so a picture is only decoded and scaled once.
"""

import pygame

from .. import storage

_cache = {}
_MAX_CACHED = 48


def load(name, max_w, max_h, mode="fit", radius=0):
    """The stored picture `name` scaled to fit inside max_w x max_h
    (mode "fit", keeps its shape) or to fill it exactly, cropping the
    overflow (mode "fill"). `radius` rounds the corners. None if the
    picture doesn't exist or can't be read."""
    max_w, max_h = int(max_w), int(max_h)
    if max_w < 1 or max_h < 1:
        return None
    key = (name, max_w, max_h, mode, radius)
    if key in _cache:
        return _cache[key]
    path = storage.image_path(name)
    surf = None
    if path:
        try:
            src = pygame.image.load(path).convert()
            sw, sh = src.get_size()
            if mode == "fill":
                scale = max(max_w / sw, max_h / sh)
                scaled = pygame.transform.smoothscale(src, (max(max_w, round(sw * scale)), max(max_h, round(sh * scale))))
                surf = pygame.Surface((max_w, max_h)).convert()
                surf.blit(scaled, ((max_w - scaled.get_width()) // 2, (max_h - scaled.get_height()) // 2))
            else:
                scale = min(max_w / sw, max_h / sh)
                surf = pygame.transform.smoothscale(src, (max(1, round(sw * scale)), max(1, round(sh * scale))))
            if radius:
                surf = surf.convert_alpha()
                mask = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
                pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
                surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        except (pygame.error, OSError, ValueError):
            surf = None
    if len(_cache) >= _MAX_CACHED:
        _cache.clear()
    _cache[key] = surf
    return surf
