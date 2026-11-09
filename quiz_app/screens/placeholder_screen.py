"""
Stand-in for a screen we haven't built yet. Lets the start screen's
buttons navigate somewhere real (proving out the screen-switching
mechanism end to end) instead of doing nothing until every screen
in the flow exists.
"""

import pygame

from .. import colors, fonts
from ..ui.button import Button
from .base import Screen


class PlaceholderScreen(Screen):
    def __init__(self, title, back_to="start", back_label="BACK TO MENU"):
        self.title = title
        self.back_to = back_to
        self.back_label = back_label
        self.back_button = None

    def on_enter(self, app):
        w, h = app.surface.get_size()
        self.back_button = Button(
            (24, h - 24 - 52, w - 48, 52),
            self.back_label,
            on_click=lambda: app.goto(self.back_to),
            style="outline",
        )

    def handle_event(self, event, app):
        self.back_button.handle_event(event)

    def draw(self, surface, app):
        surface.fill(colors.PAPER)
        w, h = surface.get_size()

        heading = fonts.display(22, bold=True).render(self.title, True, colors.INK)
        surface.blit(heading, heading.get_rect(center=(w // 2, h // 2 - 40)))

        caption = fonts.mono(11).render("SCREEN NOT BUILT YET", True, colors.MUTED)
        surface.blit(caption, caption.get_rect(center=(w // 2, h // 2)))

        self.back_button.draw(surface)
