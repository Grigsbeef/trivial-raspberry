"""
"TIMER  [-]  20 s  [+]" control for the question editors: steps in 5 s
increments between 15 and 90 s (storage.MIN/MAX_TIME_LIMIT).
"""

import pygame

from .. import colors, fonts
from ..storage import MAX_TIME_LIMIT, MIN_TIME_LIMIT

STEP = 5


class TimeStepper:
    HEIGHT = 40

    def __init__(self, left, top, width, value=20):
        self.value = max(MIN_TIME_LIMIT, min(MAX_TIME_LIMIT, int(value)))
        self.rect = pygame.Rect(left, top, width, self.HEIGHT)
        b = self.HEIGHT
        self.plus_rect = pygame.Rect(self.rect.right - b, top, b, b)
        self.value_w = 96
        self.minus_rect = pygame.Rect(self.plus_rect.left - self.value_w - b, top, b, b)

    def _set(self, v):
        self.value = max(MIN_TIME_LIMIT, min(MAX_TIME_LIMIT, v))

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.minus_rect.collidepoint(event.pos):
                self._set(self.value - STEP)
            elif self.plus_rect.collidepoint(event.pos):
                self._set(self.value + STEP)

    def draw(self, surface):
        label = fonts.mono(11, bold=True).render("TIMER", True, colors.MUTED)
        surface.blit(label, label.get_rect(left=self.rect.left, centery=self.rect.centery))
        hint = fonts.mono(11).render(f"{MIN_TIME_LIMIT}-{MAX_TIME_LIMIT} s per question", True, colors.MUTED)
        surface.blit(hint, hint.get_rect(left=self.rect.left + 70, centery=self.rect.centery))
        for r, sym, enabled in (
            (self.minus_rect, "−", self.value > MIN_TIME_LIMIT),
            (self.plus_rect, "+", self.value < MAX_TIME_LIMIT),
        ):
            pygame.draw.rect(surface, colors.SURFACE, r, border_radius=8)
            pygame.draw.rect(surface, colors.INK if enabled else colors.LINE, r, width=2, border_radius=8)
            s = fonts.display(20, bold=True).render(sym, True, colors.INK if enabled else colors.LINE)
            surface.blit(s, s.get_rect(center=r.center))
        mid = pygame.Rect(self.minus_rect.right, self.rect.top, self.value_w, self.HEIGHT)
        v = fonts.display(20, bold=True).render(f"{self.value} s", True, colors.INK)
        surface.blit(v, v.get_rect(center=mid.center))
