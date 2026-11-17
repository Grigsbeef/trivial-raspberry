"""
The final results screen: shown once when the whole game is over.

Matches the admin wireframe (AdminFinalResults.dc.html): a top-3
podium (avatar, name, score and correct-answer count above a rank
circle - 1st place biggest, 2nd smaller, 3rd smallest) followed
by a scrollable "Leaderboard" list for everyone else, so you can still
scroll down to find where any player placed - and a single BACK TO
MENU button, rather than the old MAIN MENU / PLAY AGAIN pair. Each
list row keeps the player's correct-answer count alongside their
score, per the original ask for this screen.
"""

import pygame

from .. import colors, fonts
from ..models import demo_leaderboard
from ..ui.avatar import draw_avatar
from ..ui.button import Button
from ..ui.scroll_area import ScrollArea
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

ROW_H = 58
ROW_GAP = 10

CONTENT_W = 900
_PODIUM_TOP_GAP = 28
_AVATAR_R = {1: 34, 2: 28, 3: 22}      # avatar radius steps down with the rank circle
_CIRCLE_R = {1: 46, 2: 37, 3: 28}      # rank circle radius: 1st biggest, 3rd smallest
_INFO_GAP = 6                            # name -> score block
_NAME_GAP = 8
_CIRCLE_GAP = 8
_COL_GAP = 28
_LABEL_GAP = 22
_LIST_GAP = 12


def _name_font():
    return fonts.display(14, bold=True)


def _score_font():
    return fonts.display(18, bold=True)


def _correct_font():
    return fonts.mono(11)


def _info_h():
    """Height of the score + correct-answers block under a podium name."""
    return _score_font().get_height() + 2 + _correct_font().get_height()


def _fit_name(font, name, max_w):
    surf = font.render(name, True, colors.INK)
    if surf.get_width() <= max_w:
        return surf
    truncated = name
    while truncated and font.size(truncated + "...")[0] > max_w:
        truncated = truncated[:-1]
    return font.render(truncated + "...", True, colors.INK)


class FinalResultsScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Final Results")
        self.players = []
        self.scroll = None
        self.back_button = None
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        results = getattr(app, "final_results", None) or demo_leaderboard()
        self.players = sorted(results, key=lambda p: p.score, reverse=True)

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)

        podium_top = TopBar.HEIGHT + _PODIUM_TOP_GAP
        name_h = _name_font().get_height()
        stack_h_first = (2 * _AVATAR_R[1] + _NAME_GAP + name_h + _INFO_GAP + _info_h()
                         + _CIRCLE_GAP + 2 * _CIRCLE_R[1])
        baseline_y = podium_top + stack_h_first
        self._podium_top = podium_top
        self._baseline_y = baseline_y

        col_w = (CONTENT_W - 2 * _COL_GAP) / 3
        self._col_w = col_w
        self._col_cx = [
            pad + col_w / 2,
            pad + col_w + _COL_GAP + col_w / 2,
            pad + 2 * (col_w + _COL_GAP) + col_w / 2,
        ]

        label_top = baseline_y + _LABEL_GAP
        list_top = label_top + 18 + _LIST_GAP
        self._label_top = label_top

        btn_h = 58
        buttons_top = h - 32 - btn_h
        viewport_rect = pygame.Rect(pad, list_top, CONTENT_W, buttons_top - 16 - list_top)
        self.scroll = ScrollArea(viewport_rect)

        self.back_button = Button(
            (pad, buttons_top, CONTENT_W, btn_h),
            "BACK TO MENU",
            on_click=lambda: app.goto("start"),
            style="primary",
        )

    def handle_event(self, event, app):
        self.topbar.handle_event(event)
        self.scroll.handle_event(event, app.mouse_pos())
        self.back_button.handle_event(event)

    def update(self, dt, app):
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self._decor.draw(surface)

        self.topbar.draw(surface)

        # -- podium: 3rd / 1st / 2nd, left to right --
        podium_order = [(2, self.players[2] if len(self.players) > 2 else None),
                        (0, self.players[0] if len(self.players) > 0 else None),
                        (1, self.players[1] if len(self.players) > 1 else None)]
        for col, (rank_index, player) in zip(range(3), podium_order):
            if player is None:
                continue
            self._draw_podium_slot(surface, self._col_cx[col], rank_index + 1, player)

        # -- "Leaderboard" label --
        label = fonts.mono(12, bold=True).render("LEADERBOARD", True, colors.MUTED)
        surface.blit(label, label.get_rect(left=self.topbar.pad, top=self._label_top))

        # -- scrollable list: rank 4 onward --
        rest = self.players[3:]
        content_h = len(rest) * (ROW_H + ROW_GAP) - ROW_GAP if rest else 0
        self.scroll.set_content_height(content_h)

        surface.set_clip(self.scroll.rect)
        row_y = self.scroll.rect.top - self.scroll.scroll_y
        for i, player in enumerate(rest):
            rank = i + 4
            row_rect = pygame.Rect(self.scroll.rect.left, row_y, self.scroll.rect.width, ROW_H)
            if row_rect.bottom >= self.scroll.rect.top and row_rect.top <= self.scroll.rect.bottom:
                _draw_row(surface, row_rect, rank, player)
            row_y += ROW_H + ROW_GAP
        surface.set_clip(None)

        self.scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)

        self.back_button.draw(surface)

    def _draw_podium_slot(self, surface, cx, rank, player):
        is_first = rank == 1
        avatar_r = _AVATAR_R[rank]
        circle_r = _CIRCLE_R[rank]
        name_h = _name_font().get_height()

        circle_bottom = self._baseline_y
        circle_center_y = circle_bottom - circle_r
        info_bottom = circle_bottom - 2 * circle_r - _CIRCLE_GAP
        name_bottom = info_bottom - _info_h() - _INFO_GAP
        avatar_center_y = name_bottom - name_h - _NAME_GAP - avatar_r

        draw_avatar(surface, (cx, avatar_center_y), avatar_r, player.avatar_id)

        name_surf = _fit_name(_name_font(), player.name, self._col_w)
        surface.blit(name_surf, name_surf.get_rect(centerx=cx, bottom=name_bottom))

        # score and correct-answer count, just under the name
        score_surf = _score_font().render(f"{player.score:,}", True, colors.INK)
        score_rect = score_surf.get_rect(centerx=cx, top=name_bottom + _INFO_GAP)
        surface.blit(score_surf, score_rect)
        corr_surf = _correct_font().render(f"{player.correct}/{player.total_questions} correct", True, colors.MUTED)
        surface.blit(corr_surf, corr_surf.get_rect(centerx=cx, top=score_rect.bottom + 2))

        if is_first:
            pygame.draw.circle(surface, colors.ACCENT, (cx, circle_center_y), circle_r)
            num_color = colors.WHITE
        else:
            pygame.draw.circle(surface, colors.PAPER, (cx, circle_center_y), circle_r)
            pygame.draw.circle(surface, colors.INK, (cx, circle_center_y), circle_r, width=2)
            num_color = colors.INK
        num_font = fonts.display({1: 26, 2: 21, 3: 17}[rank], bold=True)
        num_surf = num_font.render(str(rank), True, num_color)
        surface.blit(num_surf, num_surf.get_rect(center=(cx, circle_center_y)))


def _draw_row(surface, rect, rank, player):
    pygame.draw.rect(surface, colors.PAPER, rect, border_radius=10)
    pygame.draw.rect(surface, colors.LINE, rect, width=2, border_radius=10)

    inner_pad = 14
    tag_surf = fonts.mono(12, bold=True).render(str(rank), True, colors.MUTED)
    tag_x = rect.left + inner_pad
    surface.blit(tag_surf, tag_surf.get_rect(midleft=(tag_x, rect.centery)))

    avatar_r = 16
    avatar_center = (tag_x + 20 + avatar_r, rect.centery)
    draw_avatar(surface, avatar_center, avatar_r, player.avatar_id)

    text_x = avatar_center[0] + avatar_r + 14

    score_surf = fonts.display(16, bold=True).render(f"{player.score:,}", True, colors.INK)
    score_x = rect.right - inner_pad - score_surf.get_width()

    name_max_w = max(10, score_x - 16 - text_x)
    name_font = fonts.display(15, bold=True)
    name_surf = name_font.render(player.name, True, colors.INK)
    if name_surf.get_width() > name_max_w:
        truncated = player.name
        while truncated and name_font.size(truncated + "...")[0] > name_max_w:
            truncated = truncated[:-1]
        name_surf = name_font.render(truncated + "...", True, colors.INK)

    surface.blit(name_surf, (text_x, rect.top + 11))

    sub_surf = fonts.mono(10).render(
        f"{player.correct}/{player.total_questions} correct", True, colors.MUTED
    )
    surface.blit(sub_surf, (text_x, rect.top + 11 + name_surf.get_height() + 3))

    surface.blit(score_surf, (score_x, rect.centery - score_surf.get_height() // 2))
