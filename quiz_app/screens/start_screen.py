"""
The start screen: the app's main menu, for the host device.

Originally mirrored the admin wireframe (AdminStart.dc.html) pixel for
pixel on a narrow phone-shaped canvas: small header with the wordmark
and a settings gear, a centered logo/title block, and two stacked
action buttons pinned near the bottom. The host app now runs full
screen on a wide landscape display (see app.py), so everything below
is laid out for that instead - same pieces, same GCU Purple accent,
just arranged so they read as a landscape menu rather than a phone
screen stretched sideways: the header row spans the full width, and
the logo/title/buttons form a single block centered in the remaining
space rather than a full-width stack pinned to the bottom edge.

The hero block is only 460px wide on a 1280px canvas, which left both
side margins as a lot of bare PAPER. Those margins are now filled with
the shared "falling shapes" decoration (see falling_shapes.py) - every
other admin screen except Lobby and Settings uses the same one, so the
look is consistent app-wide rather than start-screen-only. Drawn
first, before the header/logo/title/buttons, so it always sits behind
the real content and never competes with it.
"""

import os

import pygame

from .. import colors, fonts
from ..app import GAME_NAME
from ..ui.button import Button
from ..ui.icons import draw_gear
from .base import Screen
from .falling_shapes import FallingShapesDecoration

_LOGO_PATH = os.path.join(
    os.path.dirname(__file__), "..", "assets", "images", "raspberry_question.png"
)
_logo_cache = {}

_HEADER_PAD = 28
_CONTENT_W = 460  # the hero block's width - a menu doesn't need the full 1280px


def _get_logo(max_size):
    """The Trivial Raspberry mark (raspberry + question mark), scaled
    to fit a max_size x max_size box, cached per size so we're not
    rescaling the image every frame."""
    key = int(max_size)
    if key not in _logo_cache:
        base = _logo_cache.get("__base__")
        if base is None:
            base = pygame.image.load(_LOGO_PATH).convert_alpha()
            _logo_cache["__base__"] = base
        bw, bh = base.get_size()
        scale = key / max(bw, bh)
        new_size = (max(1, round(bw * scale)), max(1, round(bh * scale)))
        _logo_cache[key] = pygame.transform.smoothscale(base, new_size)
    return _logo_cache[key]


def _draw_logo_mark(surface, rect):
    """Draw the logo mark centered in (and scaled to fit) rect, used
    both as the small header logo and the larger centered mark."""
    img = _get_logo(min(rect.width, rect.height))
    surface.blit(img, img.get_rect(center=rect.center))


class StartScreen(Screen):
    def __init__(self):
        self.buttons = []
        self._settings_hit_rect = None
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        w, h = app.surface.get_size()
        pad = _HEADER_PAD
        btn_h = 58
        gap = 14

        header_bottom = pad + 34
        content_cx = w // 2
        content_top = header_bottom + 24
        content_bottom = h - 48
        band_center_y = (content_top + content_bottom) // 2

        self._decor.layout(w, h, content_cx - _CONTENT_W // 2, content_cx + _CONTENT_W // 2)

        mark_size = 132
        mark_rect = pygame.Rect(0, 0, mark_size, mark_size)
        mark_rect.center = (content_cx, band_center_y - 96)
        self._mark_rect = mark_rect

        title = fonts.fit_display(GAME_NAME, _CONTENT_W, start_size=38, min_size=22, bold=True, color=colors.INK)
        title_rect = title.get_rect(center=(content_cx, mark_rect.bottom + 38))
        self._title_surf = title
        self._title_rect = title_rect

        subtitle_rect_top = title_rect.bottom + 16

        buttons_top = subtitle_rect_top + 40
        btn_x = content_cx - _CONTENT_W // 2
        self.buttons = [
            Button(
                (btn_x, buttons_top, _CONTENT_W, btn_h),
                "HOST",
                on_click=lambda: app.goto("host"),
                style="primary",
            ),
            Button(
                (btn_x, buttons_top + (btn_h + gap), _CONTENT_W, btn_h),
                "CREATE",
                on_click=lambda: app.goto("create"),
                style="outline",
            ),
            Button(
                (btn_x, buttons_top + 2 * (btn_h + gap), _CONTENT_W, btn_h),
                "PAST RESULTS",
                on_click=lambda: app.goto("past_results"),
                style="outline",
            ),
        ]
        self._subtitle_rect_top = subtitle_rect_top

        # a bigger invisible hit box than the drawn icon, so the
        # settings shortcut is comfortably tappable (ADA target size).
        gear_center = (w - pad - 13, pad + 17)
        self._gear_center = gear_center
        self._settings_hit_rect = pygame.Rect(0, 0, 34, 34)
        self._settings_hit_rect.center = gear_center

        self._header_logo_rect = pygame.Rect(pad, pad, 34, 34)
        self._app = app

    def handle_event(self, event, app):
        for button in self.buttons:
            button.handle_event(event)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._settings_hit_rect and self._settings_hit_rect.collidepoint(event.pos):
                app.goto("settings")

    def update(self, dt, app):
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        pad = _HEADER_PAD

        self._decor.draw(surface)

        # -- header row: small logo + wordmark, settings gear top-right --
        logo_rect = self._header_logo_rect
        _draw_logo_mark(surface, logo_rect)

        gear_center = self._gear_center
        wordmark_max_w = (gear_center[0] - 13 - 8) - (logo_rect.right + 10)
        wordmark = fonts.fit_display(
            GAME_NAME.upper(), wordmark_max_w, start_size=15, min_size=9,
            bold=True, color=colors.INK,
        )
        wm_rect = wordmark.get_rect(midleft=(logo_rect.right + 10, logo_rect.centery))
        surface.blit(wordmark, wm_rect)

        draw_gear(surface, gear_center, 13, colors.INK, colors.PAPER)

        # -- centered logo / title / subtitle / buttons block --
        _draw_logo_mark(surface, self._mark_rect)
        surface.blit(self._title_surf, self._title_rect)

        subtitle = fonts.mono(11).render("CREATE  ·  HOST  ·  PLAY", True, colors.MUTED)
        surface.blit(subtitle, subtitle.get_rect(centerx=w // 2, top=self._subtitle_rect_top))

        for button in self.buttons:
            button.draw(surface)
