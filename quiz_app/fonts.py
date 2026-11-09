"""
Font loading, with graceful fallback to pygame's bundled default font
if the bundled brand fonts are ever missing.

Also owns the "text size" ADA accommodation: every call site asks for
display()/mono() by its usual pixel size, and set_text_scale() below
multiplies that size app-wide, so no screen needs its own text-size
logic - it all happens here, once.
"""

import os
import pygame

_ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets", "fonts")
_DISPLAY_PATH = os.path.join(_ASSETS_DIR, "SpaceGrotesk-Variable.ttf")
_MONO_PATH = os.path.join(_ASSETS_DIR, "IBMPlexMono-Medium.ttf")

_cache = {}

# Kept modest on purpose: large enough to make a real difference, small
# enough that fixed-height rows/buttons elsewhere don't start clipping
# their now-bigger text.
TEXT_SCALES = {"small": 0.88, "medium": 1.0, "large": 1.18}
_scale = 1.0


def set_text_scale(text_size_key):
    """Called with a settings "text_size" value ("small"/"medium"/
    "large") at startup and again whenever Settings is saved. Screens
    that build their buttons/labels in on_enter() pick this up the
    next time they're navigated to; anything rendered fresh every
    frame (most labels) picks it up on the very next frame."""
    global _scale
    _scale = TEXT_SCALES.get(text_size_key, 1.0)


def safe_text(text):
    """Strip what pygame's font renderer chokes on: NUL (ValueError) and
    lone surrogates (UnicodeEncodeError). Other control characters are
    dropped too. Never raises."""
    if not isinstance(text, str):
        text = "" if text is None else str(text)
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        text = text.encode("utf-8", "replace").decode("utf-8", "replace")
    if text.isprintable():
        return text
    return "".join(c for c in text if c.isprintable() or c == " ")


class _SafeFont:
    """Wraps a pygame Font so render()/size() can never be crashed by
    hostile text (e.g. a player name with a null byte). Everything else
    is delegated to the real font."""

    def __init__(self, font):
        self._font = font

    def render(self, text, *args, **kwargs):
        return self._font.render(safe_text(text), *args, **kwargs)

    def size(self, text):
        return self._font.size(safe_text(text))

    def __getattr__(self, name):
        return getattr(self._font, name)


def _load(path, size, bold=False):
    key = (path, size, bold)
    if key in _cache:
        return _cache[key]

    if path and os.path.exists(path):
        font = pygame.font.Font(path, size)
        if bold:
            font.set_bold(True)
    else:
        font = pygame.font.SysFont("arial", size, bold=bold)

    font = _SafeFont(font)
    _cache[key] = font
    return font


def _scaled_size(size):
    return max(1, round(size * _scale))


def display(size, bold=False):
    """The rounded, geometric display/UI font (Space Grotesk)."""
    return _load(_DISPLAY_PATH, _scaled_size(size), bold=bold)


def mono(size, bold=False):
    """The monospace label/caption font (IBM Plex Mono)."""
    return _load(_MONO_PATH, _scaled_size(size), bold=bold)


def fit_display(text, max_width, start_size, min_size=10, bold=False, color=(0, 0, 0)):
    """Render `text` in the display font as large as possible (down to
    min_size) without exceeding max_width. If it still does not fit at
    min_size it is cut short with an ellipsis, so a very long name can
    never spill out of its row."""
    text = safe_text(text)
    font = display(start_size, bold=bold)
    for size in range(start_size, min_size - 1, -1):
        font = display(size, bold=bold)
        if font.size(text)[0] <= max_width:
            return font.render(text, True, color)
    # still too wide at the smallest size: trim and add an ellipsis
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if font.size(text[:mid].rstrip() + "\u2026")[0] <= max_width:
            lo = mid
        else:
            hi = mid - 1
    return font.render(text[:lo].rstrip() + "\u2026", True, color)
