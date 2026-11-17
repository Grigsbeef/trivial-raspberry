"""
The Lobby screen (AdminLobby.dc.html): shows the room code and a QR
code players can scan to join from their own phone's browser, plus a
live-updating list of everyone who's connected. Reached from Host a
Quiz once a quiz is selected and hosting has started.

Laid out as two side-by-side panels on the landscape canvas: the room
code + QR code on the left (a host device is usually propped up or on
a TV, so this stays a fixed, comfortably scannable size rather than
stretching across the whole display), and the live player roster
filling the rest of the width on the right, in a wrapping grid that
scrolls if enough people join to run past the bottom.

Players join over the internet through a Cloudflare tunnel when it is
available (the default; see quiz_app/tunnel.py), otherwise from the
same Wi-Fi. The QR code and link switch automatically once the tunnel is up.
"""

import pygame

from .. import colors, fonts
from ..ui.avatar import draw_avatar
from ..ui.button import Button
from ..ui.qr import make_qr_surface
from ..ui.scroll_area import ScrollArea
from ..ui.topbar import TopBar
from .base import Screen

CONTENT_W = 1120
_LEFT_W = 340
_PANEL_GAP = 48
_CHIP_H = 40
_CHIP_GAP = 10


class LobbyScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Lobby")
        self.server = None
        self.back_button = None
        self.start_button = None
        self.qr_surface = None
        self._qr_url = None
        self.player_scroll = None

    def on_enter(self, app):
        self.server = getattr(app, "game_server", None)
        self._notice = ""
        self.topbar.on_back = lambda: self._leave(app)

        if self.server is not None and self._qr_url != self.server.join_url():
            self._qr_url = self.server.join_url()
            self.qr_surface = make_qr_surface(self._qr_url)

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        top = TopBar.HEIGHT + 28

        btn_h = 60
        gap = 16
        btn_w = (CONTENT_W - gap) // 2
        buttons_top = h - 32 - btn_h

        self.back_button = Button(
            (pad, buttons_top, btn_w, btn_h),
            "BACK",
            on_click=lambda: self._leave(app),
            style="outline",
        )
        self.start_button = Button(
            (pad + btn_w + gap, buttons_top, btn_w, btn_h),
            "START GAME",
            on_click=lambda: self._start_game(app),
            style="primary",
        )

        # -- left panel geometry: room code box above a square QR box --
        self._left_x = pad
        self._code_box = pygame.Rect(pad, top, _LEFT_W, 120)
        qr_top = self._code_box.bottom + 20
        qr_size = _LEFT_W
        self._qr_box = pygame.Rect(pad, qr_top, qr_size, 300)
        self._hint_top = self._qr_box.bottom + 14

        # -- right panel: scrollable, wrapping player-chip grid --
        right_x = pad + _LEFT_W + _PANEL_GAP
        right_w = CONTENT_W - _LEFT_W - _PANEL_GAP
        self._right_x = right_x
        self._right_w = right_w
        self._players_label_top = top
        roster_top = top + 30
        self.player_scroll = ScrollArea(pygame.Rect(right_x, roster_top, right_w, buttons_top - 20 - roster_top))

    def _leave(self, app):
        if self.server is not None:
            self.server.stop()
        app.game_server = None
        app.goto("host")

    def _start_game(self, app):
        if self.server is None or not self.server.quiz.get("questions"):
            self._notice = "This quiz has no questions - go back and add some first."
            return  # nothing to host, or the server already stopped
        app.game_quiz = self.server.quiz
        app.game_question_index = 0
        app.goto("gameplay")

    def handle_event(self, event, app):
        self.topbar.handle_event(event)
        self.player_scroll.handle_event(event, app.mouse_pos())
        self.back_button.handle_event(event)
        self.start_button.handle_event(event)

    def update(self, dt, app):
        # the join link can change after the lobby opens (the online tunnel
        # takes a few seconds to come up, or can drop) - keep the QR in sync
        if self.server is not None:
            url = self.server.join_url()
            if url != self._qr_url:
                self._qr_url = url
                self.qr_surface = make_qr_surface(url)

    _STATUS_TEXT = {
        "starting": ("Starting online link…", None),
        "ready": ("Online: join from anywhere", "ok"),
        "missing": ("Online link unavailable: install cloudflared. Same Wi-Fi only.", "warn"),
        "failed": ("Online link failed. Same Wi-Fi only.", "warn"),
    }

    def _chip_rows_height(self, players):
        """How tall the wrapped chip grid is for `players` at the
        current right-panel width - used both to size the scroll
        content and to lay the chips out identically in draw()."""
        if not players:
            return 0
        row_y = 0
        chip_x = 0
        name_font = fonts.display(13, bold=True)
        for p in players:
            chip_w = 34 + name_font.size(p["name"])[0] + 14
            if chip_x != 0 and chip_x + chip_w > self._right_w:
                chip_x = 0
                row_y += _CHIP_H + _CHIP_GAP
            chip_x += chip_w + _CHIP_GAP
        return row_y + _CHIP_H

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self.topbar.draw(surface)

        # -- room code --
        code_box = self._code_box
        pygame.draw.rect(surface, colors.SURFACE, code_box, border_radius=12)
        pygame.draw.rect(surface, colors.INK, code_box, width=2, border_radius=12)
        label = fonts.mono(11, bold=True).render("ROOM CODE", True, colors.MUTED)
        surface.blit(label, label.get_rect(centerx=code_box.centerx, top=code_box.top + 18))
        code_text = self.server.room_code if self.server else "----"
        code_surf = fonts.display(40, bold=True).render(code_text, True, colors.INK)
        surface.blit(code_surf, code_surf.get_rect(center=(code_box.centerx, code_box.top + 76)))

        # -- QR code --
        qr_box = self._qr_box
        pygame.draw.rect(surface, colors.SURFACE, qr_box, border_radius=12)
        pygame.draw.rect(surface, colors.INK, qr_box, width=2, border_radius=12)
        status = self.server.online_status() if self.server else "off"
        if status == "starting":
            wait = fonts.mono(12, bold=True).render("STARTING ONLINE LINK…", True, colors.MUTED)
            surface.blit(wait, wait.get_rect(center=qr_box.center))
        elif self.qr_surface is not None:
            qr_size = min(qr_box.width, qr_box.height) - 24
            scaled = pygame.transform.smoothscale(self.qr_surface, (qr_size, qr_size))
            surface.blit(scaled, scaled.get_rect(center=qr_box.center))
        else:
            fallback = fonts.mono(10).render("QR unavailable", True, colors.MUTED)
            surface.blit(fallback, fallback.get_rect(center=qr_box.center))

        hint_text = self.server.join_url() if self.server else ""
        hint = fonts.fit_display(hint_text, _LEFT_W, start_size=12, min_size=9, color=colors.MUTED)
        surface.blit(hint, hint.get_rect(centerx=code_box.centerx, top=self._hint_top))
        if status in self._STATUS_TEXT:
            text, kind = self._STATUS_TEXT[status]
            col = colors.MUTED if kind is None else (colors.INK if kind == "ok" else colors.ACCENT)
            note = fonts.fit_display(text, _LEFT_W, start_size=12, min_size=9, color=col)
            surface.blit(note, note.get_rect(centerx=code_box.centerx, top=self._hint_top + 24))

        # -- live player roster --
        players = self.server.players() if self.server else []
        label2 = fonts.mono(12, bold=True).render(f"PLAYERS ({len(players)})", True, colors.MUTED)
        surface.blit(label2, (self._right_x, self._players_label_top))

        if not players:
            waiting = fonts.mono(12).render("Waiting for players to join…", True, colors.MUTED)
            surface.blit(waiting, (self._right_x, self.player_scroll.rect.top + 4))
        else:
            self.player_scroll.set_content_height(self._chip_rows_height(players))

            surface.set_clip(self.player_scroll.rect)
            base_x = self.player_scroll.rect.left
            base_y = self.player_scroll.rect.top - self.player_scroll.scroll_y
            chip_x, chip_y = base_x, base_y
            name_font = fonts.display(13, bold=True)
            for p in players:
                name_surf = name_font.render(p["name"], True, colors.INK)
                chip_w = 34 + name_surf.get_width() + 14
                if chip_x != base_x and chip_x + chip_w > base_x + self._right_w:
                    chip_x = base_x
                    chip_y += _CHIP_H + _CHIP_GAP
                chip_rect = pygame.Rect(chip_x, chip_y, chip_w, _CHIP_H)
                if chip_rect.bottom >= self.player_scroll.rect.top and chip_rect.top <= self.player_scroll.rect.bottom:
                    pygame.draw.rect(surface, colors.SURFACE, chip_rect, border_radius=10)
                    pygame.draw.rect(surface, colors.INK, chip_rect, width=2, border_radius=10)
                    draw_avatar(surface, (chip_rect.left + 18, chip_rect.centery), 12, p.get("avatar_id"))
                    surface.blit(name_surf, (chip_rect.left + 34, chip_rect.centery - name_surf.get_height() // 2))
                chip_x += chip_w + _CHIP_GAP
            surface.set_clip(None)
            self.player_scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)

        self.back_button.draw(surface)
        if getattr(self, "_notice", ""):
            note = fonts.mono(11).render(self._notice, True, colors.ACCENT_DARK)
            surface.blit(note, note.get_rect(right=self.start_button.rect.right, bottom=self.start_button.rect.top - 8))
        self.start_button.draw(surface)
