"""
The Past Results screen: lets the host browse every hosted game's
saved scoreboard without leaving the app or plugging the Pi into
another computer - reached from the Start screen's RESULTS button.

Backed by the CSV files storage.save_game_results() writes the moment
a game ends (see interim_results_screen.py's _next()): one row per
player, under quiz_app/data/results/. This screen just lists them
(storage.list_game_results(), newest first) and, once one's tapped,
shows that game's full ranked scoreboard (storage.load_game_result_rows()) -
two views in one screen, with the back chevron stepping from the
detail view back to the list, and from the list back to Start, same
two-level pattern as Edit Quiz Questions -> Edit Question.

Getting these files off the Pi and onto the admin's own machine:
running solely on a Raspberry Pi (no monitor/keyboard-sharing with
another computer, often no always-on internet) ruled out assuming
anything fancier than the same LAN players already join games over,
and ruled out USB-drive export too (Windows and Raspberry Pi OS mount
a USB stick differently, which would mean separate, hard-to-test-on-
Windows code for what's otherwise a cross-platform app). So the list
view below shows the address of quiz_app/admin_server.py - a second,
always-on local web server, separate from the per-game player one in
quiz_app/server.py, serving exactly these CSVs for download from any
browser on the same WiFi, any time the Pi is powered on and the app is
running - as both a URL and a QR code, the same pattern the Lobby
screen already uses for players to scan and join.
"""

import pygame

from .. import colors, fonts, storage
from ..ui.avatar import draw_avatar
from ..ui.qr import make_qr_surface
from ..ui.scroll_area import ScrollArea
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

ROW_H = 66
ROW_GAP = 10
CONTENT_W = 760
_CAPTION_TOP_GAP = 24
_LIST_TOP_GAP = 22
_FOOTER_H = 112
_FOOTER_GAP = 16
_QR_SIZE = 80


class PastResultsScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Past Results")
        self.games = []
        self.list_scroll = None
        self.detail_scroll = None
        self.detail_game = None
        self.detail_rows = None
        self.admin_url = None
        self.qr_surface = None
        self._qr_url = None
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        self.games = storage.list_game_results()
        self.detail_game = None
        self.detail_rows = None

        admin_server = getattr(app, "admin_server", None)
        self.admin_url = admin_server.url() if admin_server is not None else None
        if self.admin_url and self._qr_url != self.admin_url:
            self._qr_url = self.admin_url
            self.qr_surface = make_qr_surface(self.admin_url)

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)
        self.topbar.on_back = lambda: app.goto("start")
        self.topbar.title = "Past Results"
        self._pad = pad

        self._caption_top = TopBar.HEIGHT + _CAPTION_TOP_GAP
        list_top = self._caption_top + 18 + _LIST_TOP_GAP

        # The list view reserves room at the bottom for the "download
        # from another device" footer; the detail view (one game's
        # scoreboard) doesn't need it, so it gets the full height.
        footer_block_h = (_FOOTER_H + _FOOTER_GAP) if self.admin_url else 0
        self._footer_top = h - 32 - _FOOTER_H
        list_viewport = pygame.Rect(pad, list_top, CONTENT_W, h - 32 - footer_block_h - list_top)
        detail_viewport = pygame.Rect(pad, list_top, CONTENT_W, h - 32 - list_top)
        self.list_scroll = ScrollArea(list_viewport)
        self.detail_scroll = ScrollArea(detail_viewport)

    def _open_game(self, app, game):
        self.detail_game = game
        self.detail_rows = storage.load_game_result_rows(game["path"])
        self.topbar.on_back = lambda: self._close_game(app)
        self.topbar.title = game["quiz_name"]
        self.detail_scroll.scroll_y = 0

    def _close_game(self, app):
        self.detail_game = None
        self.detail_rows = None
        self.topbar.on_back = lambda: app.goto("start")
        self.topbar.title = "Past Results"
        self.list_scroll.scroll_y = 0

    @property
    def _scroll(self):
        return self.detail_scroll if self.detail_game is not None else self.list_scroll

    def handle_event(self, event, app):
        self.topbar.handle_event(event)
        self._scroll.handle_event(event, app.mouse_pos())

        if self.detail_game is None and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            row_y = self.list_scroll.rect.top - self.list_scroll.scroll_y
            for game in self.games:
                row_rect = pygame.Rect(self.list_scroll.rect.left, row_y, self.list_scroll.rect.width, ROW_H)
                if row_rect.collidepoint(event.pos):
                    self._open_game(app, game)
                    break
                row_y += ROW_H + ROW_GAP

    def update(self, dt, app):
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        self.topbar.draw(surface)
        pad = self._pad

        if self.detail_game is None:
            self._draw_list(surface, w, pad)
            if self.admin_url:
                self._draw_export_footer(surface, pad)
        else:
            self._draw_detail(surface, w, pad)

    def _draw_list(self, surface, w, pad):
        count = len(self.games)
        caption_text = f"{count} game{'s' if count != 1 else ''} played so far" if count else "No games played yet"
        caption = fonts.mono(12, bold=True).render(caption_text, True, colors.MUTED)
        surface.blit(caption, (pad, self._caption_top))

        if not self.games:
            sub = fonts.mono(12).render(
                "A game's scoreboard is saved here automatically once it finishes.", True, colors.MUTED,
            )
            surface.blit(sub, sub.get_rect(centerx=w // 2, top=self._caption_top + 36))
            return

        content_h = count * (ROW_H + ROW_GAP) - ROW_GAP
        self.list_scroll.set_content_height(content_h)

        surface.set_clip(self.list_scroll.rect)
        row_y = self.list_scroll.rect.top - self.list_scroll.scroll_y
        for game in self.games:
            row_rect = pygame.Rect(self.list_scroll.rect.left, row_y, self.list_scroll.rect.width, ROW_H)
            if row_rect.bottom >= self.list_scroll.rect.top and row_rect.top <= self.list_scroll.rect.bottom:
                _draw_game_row(surface, row_rect, game)
            row_y += ROW_H + ROW_GAP
        surface.set_clip(None)
        self.list_scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)

    def _draw_export_footer(self, surface, pad):
        box = pygame.Rect(pad, self._footer_top, CONTENT_W, _FOOTER_H)
        pygame.draw.rect(surface, colors.SURFACE, box, border_radius=12)
        pygame.draw.rect(surface, colors.LINE, box, width=2, border_radius=12)

        qr_box = pygame.Rect(0, 0, _QR_SIZE, _QR_SIZE)
        qr_box.center = (box.right - 18 - _QR_SIZE // 2, box.centery)
        if self.qr_surface is not None:
            scaled = pygame.transform.smoothscale(self.qr_surface, (_QR_SIZE, _QR_SIZE))
            surface.blit(scaled, qr_box)
        else:
            pygame.draw.rect(surface, colors.PAPER, qr_box, border_radius=6)
            pygame.draw.rect(surface, colors.LINE, qr_box, width=2, border_radius=6)

        text_left = box.left + 18
        text_max_w = qr_box.left - 16 - text_left

        label = fonts.mono(11, bold=True).render("DOWNLOAD FROM ANOTHER DEVICE", True, colors.MUTED)
        surface.blit(label, (text_left, box.top + 18))

        hint = fonts.mono(12).render(
            "Same WiFi, any browser - scan or visit:", True, colors.MUTED,
        )
        surface.blit(hint, (text_left, box.top + 18 + label.get_height() + 6))

        url_surf = fonts.fit_display(
            self.admin_url, text_max_w, start_size=18, min_size=13, bold=True, color=colors.ACCENT,
        )
        surface.blit(url_surf, (text_left, box.top + 18 + label.get_height() + 6 + hint.get_height() + 6))

    def _draw_detail(self, surface, w, pad):
        rows = self.detail_rows or []

        played_at = rows[0].get("played_at", "") if rows else ""
        caption_text = f"PLAYED {played_at}  ·  {len(rows)} PLAYER{'S' if len(rows) != 1 else ''}"
        caption = fonts.mono(11, bold=True).render(caption_text, True, colors.MUTED)
        surface.blit(caption, (pad, self._caption_top))

        if not rows:
            msg = fonts.mono(12).render("No players joined this game.", True, colors.MUTED)
            surface.blit(msg, msg.get_rect(centerx=w // 2, top=self._caption_top + 36))
            return

        content_h = len(rows) * (ROW_H + ROW_GAP) - ROW_GAP
        self.detail_scroll.set_content_height(content_h)

        surface.set_clip(self.detail_scroll.rect)
        row_y = self.detail_scroll.rect.top - self.detail_scroll.scroll_y
        for row in rows:
            row_rect = pygame.Rect(self.detail_scroll.rect.left, row_y, self.detail_scroll.rect.width, ROW_H)
            if row_rect.bottom >= self.detail_scroll.rect.top and row_rect.top <= self.detail_scroll.rect.bottom:
                _draw_player_row(surface, row_rect, row)
            row_y += ROW_H + ROW_GAP
        surface.set_clip(None)
        self.detail_scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)


def _draw_game_row(surface, rect, game):
    pygame.draw.rect(surface, colors.SURFACE, rect, border_radius=10)
    pygame.draw.rect(surface, colors.LINE, rect, width=2, border_radius=10)

    pad = 16
    chevron_font = fonts.display(18, bold=True)
    chevron = chevron_font.render(">", True, colors.MUTED)
    chevron_rect = chevron.get_rect(midright=(rect.right - pad, rect.centery))
    surface.blit(chevron, chevron_rect)

    name_max_w = chevron_rect.left - 10 - (rect.left + pad)
    name_surf = fonts.fit_display(
        game["quiz_name"], name_max_w, start_size=16, min_size=12, bold=True, color=colors.INK,
    )
    surface.blit(name_surf, (rect.left + pad, rect.top + 12))

    count = game["player_count"]
    sub_text = f"{game['played_at']}  ·  {count} player{'s' if count != 1 else ''}"
    sub_surf = fonts.mono(11).render(sub_text, True, colors.MUTED)
    surface.blit(sub_surf, (rect.left + pad, rect.top + 12 + name_surf.get_height() + 5))


def _row_avatar_id(row):
    """Avatar id from a saved CSV row (older files have no avatar_id
    column, or a blank one -> None -> the placeholder glyph)."""
    try:
        return int(row.get("avatar_id"))
    except (TypeError, ValueError):
        return None


def _draw_player_row(surface, rect, row):
    pygame.draw.rect(surface, colors.SURFACE, rect, border_radius=10)
    pygame.draw.rect(surface, colors.LINE, rect, width=2, border_radius=10)

    inner_pad = 14
    tag_surf = fonts.mono(12, bold=True).render(str(row.get("rank", "")), True, colors.MUTED)
    tag_x = rect.left + inner_pad
    surface.blit(tag_surf, tag_surf.get_rect(midleft=(tag_x, rect.centery)))

    avatar_r = 15
    avatar_center = (tag_x + 20 + avatar_r, rect.centery)
    draw_avatar(surface, avatar_center, avatar_r, _row_avatar_id(row))

    text_x = avatar_center[0] + avatar_r + 14

    try:
        score_val = int(float(row.get("score", 0)))
    except ValueError:
        score_val = 0
    score_surf = fonts.display(15, bold=True).render(f"{score_val:,}", True, colors.INK)
    score_x = rect.right - inner_pad - score_surf.get_width()

    name_max_w = max(10, score_x - 8 - text_x)
    name_surf = fonts.fit_display(
        row.get("name", ""), name_max_w, start_size=15, min_size=10, bold=True, color=colors.INK,
    )
    surface.blit(name_surf, name_surf.get_rect(left=text_x, bottom=rect.centery - 1))

    sub_surf = fonts.mono(10).render(
        f"{row.get('correct', '0')}/{row.get('total_questions', '0')} correct", True, colors.MUTED,
    )
    surface.blit(sub_surf, (text_x, rect.centery + 3))

    surface.blit(score_surf, (score_x, rect.centery - score_surf.get_height() // 2))
