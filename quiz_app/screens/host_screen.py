"""
The Host a Quiz screen (AdminHost.dc.html): pick one of your saved
quizzes and start hosting it. Starting a host spins up the
player-connection server (see quiz_app/server.py) and moves on to the
Lobby, where players who join show up live.

The quiz list and its button sit in a centered content column rather
than spanning the full landscape width - a single-column list of rows
stretched edge to edge across a 1280px display would read as a stray
sliver of UI, not a real layout.
"""

import pygame

from .. import colors, fonts, storage
from ..server import GameServer
from ..ui.button import Button
from ..ui.scroll_area import ScrollArea
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

ROW_H = 76
ROW_GAP = 10
CONTENT_W = 760


class HostScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Host a Quiz")
        self.quizzes = []
        self.selected_index = None
        self.scroll = None
        self.host_button = None
        self.create_button = None
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        self.topbar.on_back = lambda: app.goto("start")
        self._notice = ""
        self.quizzes = storage.load_quizzes()
        self.selected_index = 0 if self.quizzes else None

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)
        list_top = TopBar.HEIGHT + 24

        btn_h = 60
        buttons_top = h - 32 - btn_h
        self.host_button = Button(
            (pad, buttons_top, CONTENT_W, btn_h),
            "HOST SELECTED QUIZ",
            on_click=lambda: self._host(app),
            style="primary",
        )
        self.create_button = Button(
            (pad, buttons_top, CONTENT_W, btn_h),
            "CREATE A QUIZ",
            on_click=lambda: app.goto("create"),
            style="primary",
        )

        viewport = pygame.Rect(pad, list_top, CONTENT_W, buttons_top - 20 - list_top)
        self.scroll = ScrollArea(viewport)

    def _host(self, app):
        if self.selected_index is None or not self.quizzes:
            return
        quiz = self.quizzes[self.selected_index]
        if not quiz.get("questions"):
            self._notice = "That quiz has no questions yet - add some from Edit a Quiz first."
            return
        app.shutdown_game_server()          # never leave a previous game's server running
        server = GameServer(quiz)
        try:
            server.start()
        except OSError:
            self._notice = ("Couldn't start the game server (port %d is busy). "
                            "Close any other copy of the app and try again." % server.port)
            return
        if storage.load_settings().get("online_play", True):
            server.start_online()           # public link; falls back to local Wi-Fi if unavailable
        app.game_server = server
        app.goto("lobby")

    def handle_event(self, event, app):
        self.topbar.handle_event(event)

        if not self.quizzes:
            self.create_button.handle_event(event)
            return

        self.scroll.handle_event(event, app.mouse_pos())
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            row_y = self.scroll.rect.top - self.scroll.scroll_y
            for i in range(len(self.quizzes)):
                row_rect = pygame.Rect(self.scroll.rect.left, row_y, self.scroll.rect.width, ROW_H)
                if row_rect.collidepoint(event.pos):
                    self.selected_index = i
                    self._notice = ""
                    break
                row_y += ROW_H + ROW_GAP
        self.host_button.handle_event(event)

    def update(self, dt, app):
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        self.topbar.draw(surface)

        if not self.quizzes:
            msg = fonts.display(16, bold=True).render("No quizzes yet", True, colors.INK)
            surface.blit(msg, msg.get_rect(centerx=w // 2, top=TopBar.HEIGHT + 100))
            sub = fonts.mono(12).render("Create one first to host it.", True, colors.MUTED)
            surface.blit(sub, sub.get_rect(centerx=w // 2, top=TopBar.HEIGHT + 128))
            self.create_button.draw(surface)
            return

        content_h = len(self.quizzes) * (ROW_H + ROW_GAP) - ROW_GAP
        self.scroll.set_content_height(content_h)

        surface.set_clip(self.scroll.rect)
        row_y = self.scroll.rect.top - self.scroll.scroll_y
        for i, quiz in enumerate(self.quizzes):
            row_rect = pygame.Rect(self.scroll.rect.left, row_y, self.scroll.rect.width, ROW_H)
            if row_rect.bottom >= self.scroll.rect.top and row_rect.top <= self.scroll.rect.bottom:
                _draw_quiz_row(surface, row_rect, quiz, selected=(i == self.selected_index))
            row_y += ROW_H + ROW_GAP
        surface.set_clip(None)
        self.scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)

        if getattr(self, "_notice", ""):
            note = fonts.mono(11).render(self._notice, True, colors.ACCENT_DARK)
            surface.blit(note, note.get_rect(centerx=w // 2, bottom=self.host_button.rect.top - 10))
        self.host_button.draw(surface)


def _draw_quiz_row(surface, rect, quiz, selected):
    border = colors.ACCENT if selected else colors.LINE
    pygame.draw.rect(surface, colors.SURFACE, rect, border_radius=8)
    pygame.draw.rect(surface, border, rect, width=2 if not selected else 3, border_radius=8)

    pad = 14
    thumb = pygame.Rect(rect.left + pad, rect.centery - 24, 48, 48)
    pygame.draw.rect(surface, colors.PLACEHOLDER, thumb, border_radius=6)
    pygame.draw.rect(surface, colors.INK, thumb, width=2, border_radius=6)

    text_x = thumb.right + 14
    name_surf = fonts.fit_display(
        quiz.get("name", "Untitled Quiz"), rect.right - pad - text_x, start_size=16, min_size=11,
        bold=True, color=colors.INK,
    )
    surface.blit(name_surf, (text_x, rect.top + 16))

    count = len(quiz.get("questions", []))
    sub_surf = fonts.mono(11).render(f"{count} question{'s' if count != 1 else ''}", True, colors.MUTED)
    surface.blit(sub_surf, (text_x, rect.top + 16 + name_surf.get_height() + 5))
