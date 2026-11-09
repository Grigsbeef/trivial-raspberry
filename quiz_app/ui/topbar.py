"""
Reusable header bar matching the wireframe's `.topbar`: a bottom
border line, an optional back chevron on the left, and a title that
sits left-aligned right after it (or flush left if there's no back
button) - same layout every admin screen uses.

The bar's background line always spans the full display width (it
reads as the app's top chrome), but its back chevron/title/right-
aligned content can be inset to line up with a screen's own centered
content column instead of the screen edge - see `pad` below.
"""

import pygame

from .. import colors, fonts

_ICON = 28


def _draw_back_chevron(surface, rect, color):
    cx, cy = rect.center
    half_w, half_h = 6, 8
    points = [
        (cx + half_w, cy - half_h),
        (cx - half_w, cy),
        (cx + half_w, cy + half_h),
    ]
    pygame.draw.lines(surface, color, False, points, 3)


class TopBar:
    HEIGHT = 76
    PAD = 20

    def __init__(self, title, on_back=None, right=None, right_text=None, pad=None):
        """
        title: str shown left-aligned in the bar.
        on_back: callable invoked on click, or None to hide the back
            chevron entirely (title then starts flush left).
        right: optional object with .draw(surface) / .handle_event(event)
            and a .rect, e.g. a PillButton, pinned to the bar's right edge.
        right_text: optional plain string shown as a small mono tag -
            e.g. "Q2" - sitting just left of `right` if both are given,
            or pinned to the right edge itself if `right` is None.
        pad: the left/right inset for the back chevron, title, and
            right-aligned content. Defaults to TopBar.PAD (a full-bleed
            bar). A screen with its own centered content column sets
            `self.topbar.pad` in on_enter() to that column's left/right
            edge, so the bar's contents line up with the content below
            it even though the bar's background line still spans the
            full width. A plain attribute (not just a constructor arg)
            since TopBar instances are built once in __init__, before
            the real surface size is known - on_enter() is where every
            screen already does its layout math.
        """
        self.title = title
        self.on_back = on_back
        self.right = right
        self.right_text = right_text
        self.pad = pad if pad is not None else self.PAD
        # Back-chevron hit rect is recomputed fresh each call (see
        # _back_rect) rather than cached, since `pad` can change after
        # construction (on_enter() sets it to match each screen's
        # content column) - recomputing it is effectively free.

    def _back_rect(self):
        return pygame.Rect(self.pad, (self.HEIGHT - _ICON) // 2, _ICON, _ICON)

    def handle_event(self, event):
        if self.on_back and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._back_rect().collidepoint(event.pos):
                self.on_back()
        if self.right is not None:
            self.right.handle_event(event)

    def draw(self, surface):
        w = surface.get_width()
        pygame.draw.line(surface, colors.INK, (0, self.HEIGHT), (w, self.HEIGHT), 2)

        back_rect = self._back_rect()
        if self.on_back:
            _draw_back_chevron(surface, back_rect, colors.INK)
            title_x = back_rect.right + 14
        else:
            title_x = self.pad

        title_surf = fonts.display(22, bold=True).render(self.title, True, colors.INK)
        title_rect = title_surf.get_rect(midleft=(title_x, self.HEIGHT // 2))
        surface.blit(title_surf, title_rect)

        if self.right is not None:
            self.right.draw(surface)

        if self.right_text:
            tag_anchor_x = self.right.rect.left - 10 if self.right is not None else w - self.pad
            tag_surf = fonts.mono(10, bold=True).render(self.right_text, True, colors.MUTED)
            surface.blit(tag_surf, tag_surf.get_rect(midright=(tag_anchor_x, self.HEIGHT // 2)))
