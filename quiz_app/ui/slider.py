"""
A horizontal slider for whole-number values (0-100 by default). Click
or drag anywhere on the track to set it; the value text is drawn by
the screen that owns the slider.
"""

import pygame

from .. import colors


class Slider:
    def __init__(self, rect, value=50, min_value=0, max_value=100, on_change=None):
        self.rect = pygame.Rect(rect)
        self.min_value, self.max_value = min_value, max_value
        self.value = max(min_value, min(max_value, int(value)))
        self.on_change = on_change
        self.dragging = False

    def _set_from_x(self, x):
        track_l, track_r = self.rect.left + 12, self.rect.right - 12
        frac = (x - track_l) / max(1, track_r - track_l)
        v = round(self.min_value + max(0.0, min(1.0, frac)) * (self.max_value - self.min_value))
        if v != self.value:
            self.value = v
            if self.on_change:
                self.on_change(v)

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.collidepoint(event.pos):
            self.dragging = True
            self._set_from_x(event.pos[0])
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_from_x(event.pos[0])
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False

    def draw(self, surface):
        track_l, track_r = self.rect.left + 12, self.rect.right - 12
        cy = self.rect.centery
        track = pygame.Rect(track_l, cy - 4, track_r - track_l, 8)
        pygame.draw.rect(surface, colors.SURFACE, track, border_radius=4)
        frac = (self.value - self.min_value) / (self.max_value - self.min_value)
        knob_x = round(track_l + frac * (track_r - track_l))
        if knob_x > track_l:
            pygame.draw.rect(surface, colors.ACCENT, (track_l, track.top, knob_x - track_l, 8), border_radius=4)
        pygame.draw.rect(surface, colors.INK, track, width=2, border_radius=4)
        pygame.draw.circle(surface, colors.WHITE, (knob_x, cy), 11)
        pygame.draw.circle(surface, colors.INK, (knob_x, cy), 11, width=2)
