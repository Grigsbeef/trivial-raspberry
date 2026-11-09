"""
A small modal confirmation overlay for destructive actions (deleting a
quiz or a question). Not a Screen of its own - a screen creates one of
these and, while it's set, routes every event to it instead of its own
widgets, so nothing behind the dialog can be clicked by accident.
"""

import pygame

from .. import colors, fonts
from .button import Button


class ConfirmDialog:
    def __init__(self, surface_size, title, message, confirm_label="DELETE", on_confirm=None, on_cancel=None):
        w, h = surface_size
        self.on_confirm = on_confirm
        self.on_cancel = on_cancel

        # Capped at a comfortable popup width rather than w - 64: on the
        # old narrow phone-shaped canvas those were the same thing, but
        # on the wide landscape canvas "the whole screen minus 64px"
        # would make this an enormous, oddly shallow banner instead of a
        # small modal.
        box_w = min(440, w - 64)
        box_h = 172
        self.box = pygame.Rect(0, 0, box_w, box_h)
        self.box.center = (w // 2, h // 2)

        pad = 20
        self.title_surf = fonts.fit_display(title, box_w - 2 * pad, start_size=16, min_size=12, bold=True, color=colors.INK)
        self.message_surf = fonts.fit_display(message, box_w - 2 * pad, start_size=11, min_size=9, color=colors.MUTED)

        btn_h = 46
        btn_gap = 12
        btn_w = (box_w - 2 * pad - btn_gap) // 2
        btn_y = self.box.bottom - pad - btn_h
        self.cancel_button = Button(
            (self.box.left + pad, btn_y, btn_w, btn_h),
            "CANCEL",
            on_click=self._cancel,
            style="outline",
            font_size=13,
        )
        self.confirm_button = Button(
            (self.box.left + pad + btn_w + btn_gap, btn_y, btn_w, btn_h),
            confirm_label,
            on_click=self._confirm,
            style="danger",
            font_size=13,
        )
        self._pad = pad

    def _confirm(self):
        if self.on_confirm:
            self.on_confirm()

    def _cancel(self):
        if self.on_cancel:
            self.on_cancel()

    def handle_event(self, event):
        # Swallow every event so nothing behind the dialog reacts.
        self.cancel_button.handle_event(event)
        self.confirm_button.handle_event(event)

    def draw(self, surface):
        w, h = surface.get_size()
        overlay = pygame.Surface((w, h), pygame.SRCALPHA)
        overlay.fill((23, 23, 23, 140))
        surface.blit(overlay, (0, 0))

        pygame.draw.rect(surface, colors.SURFACE, self.box, border_radius=12)
        pygame.draw.rect(surface, colors.INK, self.box, width=2, border_radius=12)

        surface.blit(self.title_surf, (self.box.left + self._pad, self.box.top + self._pad))
        surface.blit(
            self.message_surf,
            (self.box.left + self._pad, self.box.top + self._pad + self.title_surf.get_height() + 10),
        )

        self.cancel_button.draw(surface)
        self.confirm_button.draw(surface)
