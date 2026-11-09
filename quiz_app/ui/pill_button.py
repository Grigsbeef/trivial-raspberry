"""
A small pill-shaped button sized to sit inline in a topbar's right
slot (e.g. a "SAVE QUIZ" shortcut) - like TopBar's `right_text` tag,
but clickable.
"""

import pygame

from .. import colors, fonts


class PillButton:
    def __init__(self, midright, label, on_click=None, font_size=11, color=None):
        self.label = label
        self.on_click = on_click
        self.color = color or colors.ACCENT
        self.font = fonts.mono(font_size, bold=True)

        text_surf = self.font.render(label, True, colors.WHITE)
        pad_x, pad_y = 14, 8
        w = text_surf.get_width() + pad_x * 2
        h = text_surf.get_height() + pad_y * 2
        self.rect = pygame.Rect(0, 0, w, h)
        self.rect.midright = midright

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos) and self.on_click:
                self.on_click()

    def draw(self, surface):
        pygame.draw.rect(surface, self.color, self.rect, border_radius=self.rect.height // 2)
        text_surf = self.font.render(self.label, True, colors.WHITE)
        surface.blit(text_surf, text_surf.get_rect(center=self.rect.center))
