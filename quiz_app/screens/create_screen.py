"""
The Create screen (AdminCreate.dc.html): reached from the start
screen's CREATE button. Just a fork in the road - start a brand new
quiz, or edit one that already exists.
"""

from .. import colors
from ..ui.button import Button
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

CONTENT_W = 480


class CreateScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Create")
        self.buttons = []
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        self.topbar.on_back = lambda: app.goto("start")

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)
        btn_h = 76
        gap = 20

        available_top = TopBar.HEIGHT
        available_h = h - available_top
        content_h = 3 * btn_h + 2 * gap
        top = available_top + (available_h - content_h) // 2

        self.buttons = [
            Button(
                (pad, top, CONTENT_W, btn_h),
                "NEW QUIZ",
                on_click=lambda: app.goto("new_quiz"),
                style="primary",
                font_size=17,
            ),
            Button(
                (pad, top + btn_h + gap, CONTENT_W, btn_h),
                "EDIT QUIZ",
                on_click=lambda: app.goto("edit_quiz_list"),
                style="outline",
                font_size=17,
            ),
            Button(
                (pad, top + 2 * (btn_h + gap), CONTENT_W, btn_h),
                "IMPORT / EXPORT",
                on_click=lambda: app.goto("import_export"),
                style="outline",
                font_size=17,
            ),
        ]

    def handle_event(self, event, app):
        self.topbar.handle_event(event)
        for button in self.buttons:
            button.handle_event(event)

    def update(self, dt, app):
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        self.topbar.draw(surface)
        for button in self.buttons:
            button.draw(surface)
