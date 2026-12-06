"""
A small "picture" box for the question forms: shows the chosen picture
(or an empty "+ PICTURE" box), opens a file chooser when clicked, accepts
a picture file dropped onto the window, and has an x to remove it.

The chooser uses tkinter where it exists (Windows, most desktops). On a
Raspberry Pi without python3-tk the click shows a hint to drop a file onto
the window instead, which works everywhere.
"""

import pygame

from .. import colors, fonts, storage
from . import file_dialog, image_cache

_REMOVE_R = 10
_TYPES = [("Pictures", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"), ("All files", "*.*")]


def choose_picture_file():
    """Path picked in a file dialog, "" if cancelled, None if no dialog is
    available on this machine."""
    return file_dialog.choose_file("Choose a picture", _TYPES)


class ImageSlot:
    def __init__(self, rect, name=None):
        self.rect = pygame.Rect(rect)
        self.name = name if storage.image_path(name) else None
        self.message = ""
        self.message_is_error = False
        r = pygame.Rect(0, 0, _REMOVE_R * 2, _REMOVE_R * 2)
        r.center = (self.rect.right, self.rect.top)
        self.remove_rect = r

    def set_from_path(self, path):
        try:
            self.name = storage.save_image_file(path)
            self.message, self.message_is_error = "", False
        except ValueError as e:
            self.message, self.message_is_error = str(e), True

    def handle_event(self, event):
        if event.type == pygame.DROPFILE:
            self.set_from_path(event.file)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.name and self.remove_rect.collidepoint(event.pos):
                self.name = None
                self.message = ""
            elif self.rect.collidepoint(event.pos):
                path = choose_picture_file()
                if path is None:
                    self.message, self.message_is_error = "Drop a picture file onto this window", False
                elif path:
                    self.set_from_path(path)

    def draw(self, surface):
        pygame.draw.rect(surface, colors.SURFACE, self.rect, border_radius=8)
        img = image_cache.load(self.name, self.rect.width - 8, self.rect.height - 8, mode="fit") if self.name else None
        if img is not None:
            surface.blit(img, img.get_rect(center=self.rect.center))
            pygame.draw.rect(surface, colors.INK, self.rect, width=2, border_radius=8)
            pygame.draw.circle(surface, colors.SURFACE, self.remove_rect.center, _REMOVE_R)
            pygame.draw.circle(surface, colors.MUTED, self.remove_rect.center, _REMOVE_R, width=2)
            x = fonts.mono(12, bold=True).render("×", True, colors.MUTED)
            surface.blit(x, x.get_rect(center=self.remove_rect.center))
        else:
            pygame.draw.rect(surface, colors.PAPER, self.rect, border_radius=8)
            pygame.draw.rect(surface, colors.LINE, self.rect, width=2, border_radius=8)
            t = fonts.mono(12, bold=True).render("+ PICTURE", True, colors.MUTED)
            surface.blit(t, t.get_rect(center=(self.rect.centerx, self.rect.centery - 8)))
            s = fonts.mono(10).render("optional", True, colors.MUTED)
            surface.blit(s, s.get_rect(center=(self.rect.centerx, self.rect.centery + 10)))
        if self.message:
            color = colors.ACCENT_DARK
            m = fonts.mono(9).render(self.message[:44], True, color)
            surface.blit(m, m.get_rect(right=self.rect.right, top=self.rect.bottom + 4))
