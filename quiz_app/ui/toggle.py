"""
A simple on/off pill switch, matching the wireframe's toggle rows
(Settings screens). White knob with an ink outline either way; only
the track color changes with state.
"""

import pygame

from .. import colors


class Toggle:
    def __init__(self, rect, value=False, on_change=None):
        self.rect = pygame.Rect(rect)
        self.value = value
        self.on_change = on_change

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.value = not self.value
                if self.on_change:
                    self.on_change(self.value)

    def draw(self, surface):
        track_color = colors.ACCENT if self.value else colors.SURFACE
        radius = self.rect.height // 2
        pygame.draw.rect(surface, track_color, self.rect, border_radius=radius)
        pygame.draw.rect(surface, colors.INK, self.rect, width=2, border_radius=radius)

        knob_r = radius - 3
        knob_x = self.rect.right - knob_r - 3 if self.value else self.rect.left + knob_r + 3
        pygame.draw.circle(surface, colors.WHITE, (knob_x, self.rect.centery), knob_r)
        pygame.draw.circle(surface, colors.INK, (knob_x, self.rect.centery), knob_r, width=2)
