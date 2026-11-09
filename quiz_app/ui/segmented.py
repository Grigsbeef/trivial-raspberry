"""
A row of mutually-exclusive segments (e.g. text size: small / medium
/ large "A"s), matching the wireframe's three-button text-size control.
"""

import pygame

from .. import colors, fonts


class SegmentedControl:
    def __init__(self, rect, labels, selected_index=0, on_change=None, font_sizes=None, gap=10):
        self.rect = pygame.Rect(rect)
        self.labels = labels
        self.selected_index = selected_index
        self.on_change = on_change
        self.font_sizes = font_sizes or [16] * len(labels)

        seg_w = (self.rect.width - gap * (len(labels) - 1)) / len(labels)
        self.segment_rects = []
        x = float(self.rect.left)
        for _ in labels:
            self.segment_rects.append(pygame.Rect(round(x), self.rect.top, round(seg_w), self.rect.height))
            x += seg_w + gap

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.segment_rects):
                if r.collidepoint(event.pos) and i != self.selected_index:
                    self.selected_index = i
                    if self.on_change:
                        self.on_change(i)
                    break

    def draw(self, surface):
        for i, (r, label) in enumerate(zip(self.segment_rects, self.labels)):
            is_selected = i == self.selected_index
            fill = colors.ACCENT if is_selected else colors.SURFACE
            border = fill if is_selected else colors.INK
            pygame.draw.rect(surface, fill, r, border_radius=8)
            pygame.draw.rect(surface, border, r, width=2, border_radius=8)

            font = fonts.display(self.font_sizes[i], bold=True)
            text_color = colors.WHITE if is_selected else colors.INK
            text_surf = font.render(label, True, text_color)
            surface.blit(text_surf, text_surf.get_rect(center=r.center))
