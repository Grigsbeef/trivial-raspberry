"""
A simple rounded button that matches the wireframe's button styling:
a 2px ink border, filled purple for the primary action, outlined
white/paper for secondary actions, with a subtle hover state.
"""

import pygame

from .. import colors, fonts


class Button:
    def __init__(self, rect, label, on_click=None, style="outline", font_size=17):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.on_click = on_click
        self.style = style  # "primary" | "outline" | "danger"
        self.font = fonts.display(font_size, bold=True)
        self.hovered = False

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos) and self.on_click:
                self.on_click()

    def draw(self, surface):
        if self.style == "primary":
            fill = colors.ACCENT_DARK if self.hovered else colors.ACCENT
            text_color = colors.WHITE
            border_color = fill
        elif self.style == "danger":
            fill = (196, 88, 0) if self.hovered else colors.SUNRISE
            text_color = colors.WHITE
            border_color = fill
        else:
            fill = colors.ACCENT_SOFT if self.hovered else colors.PAPER
            text_color = colors.INK
            border_color = colors.INK

        pygame.draw.rect(surface, fill, self.rect, border_radius=10)
        pygame.draw.rect(surface, border_color, self.rect, width=2, border_radius=10)

        text_surf = self.font.render(self.label, True, text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)
