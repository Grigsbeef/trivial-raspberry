"""
The Interim Results screen (AdminInterimResults.dc.html): shown
between questions, once the current question's timer runs out (or the
host taps to skip ahead) - a running leaderboard of everyone currently
in the game, with a single NEXT QUESTION button that moves on to the
next question, or FINISH GAME on the last one, which hands off to
Final Results.

The board reads live, real scores straight from the GameServer
(server.scoreboard()) - by the time we land here, Gameplay's
server.finish_question() call has already scored every submitted
answer and pushed each player their own correct/wrong feedback, so
what's shown here is exactly what they just saw on their own phones.

Above the player list, a highlighted chip reveals the correct answer
to the question that was just shown, using the same shape (triangle /
diamond / circle / square) that answer had on the Gameplay screen, so
it reads as "that's the one" the moment the host lands here.
"""

import pygame

from .. import colors, fonts, storage
from ..models import PlayerResult
from ..ui.avatar import draw_avatar
from ..ui.button import Button
from ..ui.scroll_area import ScrollArea
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration
from .end_game import make_end_dialog
from .gameplay_screen import _SHAPES, _draw_shape_glyph

ROW_H = 58
ROW_GAP = 10
CONTENT_W = 760

_ANSWER_BOX_H = 68


class InterimResultsScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Results")
        self.players = []
        self.scroll = None
        self.next_button = None
        self.correct_answer = None
        self.correct_shape = None
        self._decor = FallingShapesDecoration()
        self.end_button = None
        self.dialog = None

    def on_enter(self, app):
        server = getattr(app, "game_server", None)
        board = server.scoreboard() if server is not None else []
        self.players = [(p["name"], p["score"], p.get("avatar_id")) for p in board]

        quiz = getattr(app, "game_quiz", None) or {"questions": []}
        questions = quiz.get("questions", [])
        index = getattr(app, "game_question_index", 0)
        question = questions[index] if 0 <= index < len(questions) else None
        if question is not None:
            answers = question.get("answers") or ["", ""]
            correct_index = question.get("correct_index", 0)
            self.correct_answer = answers[correct_index] if correct_index < len(answers) else ""
            self.correct_shape = _SHAPES[correct_index] if correct_index < len(_SHAPES) else _SHAPES[0]
        else:
            self.correct_answer = None
            self.correct_shape = None

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)

        self._answer_label_top = TopBar.HEIGHT + 28
        if self.correct_answer is not None:
            self._answer_box_top = self._answer_label_top + 26
            self._label_top = self._answer_box_top + _ANSWER_BOX_H + 26
        else:
            self._label_top = self._answer_label_top
        list_top = self._label_top + 28

        btn_h = 60
        buttons_top = h - 32 - btn_h
        viewport = pygame.Rect(pad, list_top, CONTENT_W, buttons_top - 20 - list_top)
        self.scroll = ScrollArea(viewport)

        total_questions = len(questions)
        is_last = index >= total_questions - 1
        self.dialog = None
        end_w = 200
        self.end_button = Button((pad, buttons_top, end_w, btn_h), "END GAME",
                                 on_click=lambda: self._open_dialog(app, index + 1), style="outline")
        self.next_button = Button(
            (pad + end_w + 16, buttons_top, CONTENT_W - end_w - 16, btn_h),
            "FINISH GAME" if is_last else "NEXT QUESTION",
            on_click=lambda: self._next(app),
            style="primary",
        )

    def _open_dialog(self, app, played):
        self.dialog = make_end_dialog(app, played, on_cancel=self._close_dialog)

    def _close_dialog(self):
        self.dialog = None

    def _next(self, app):
        quiz = getattr(app, "game_quiz", None) or {"questions": []}
        total = len(quiz.get("questions", []))
        next_index = getattr(app, "game_question_index", 0) + 1

        if next_index >= total:
            server = getattr(app, "game_server", None)
            board = server.scoreboard() if server is not None else []
            app.final_results = [
                PlayerResult(name=p["name"], score=p["score"], correct=p["correct"], total_questions=total,
                             avatar_id=p.get("avatar_id"))
                for p in board
            ]
            # The game is officially over the moment we land here -
            # save its scoreboard to a CSV now, once, so it's on disk
            # for the Past Results screen even if the host never
            # visits Final Results or the Pi loses power right after.
            storage.save_game_results(quiz.get("name", "Untitled Quiz"), app.final_results)
            if server is not None:
                server.finish_game()
            app.goto("final_results")
        else:
            app.game_question_index = next_index
            app.goto("gameplay")

    def handle_event(self, event, app):
        if self.dialog is not None:
            self.dialog.handle_event(event)
            return
        self.scroll.handle_event(event, app.mouse_pos())
        self.end_button.handle_event(event)
        self.next_button.handle_event(event)

    def update(self, dt, app):
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        self.topbar.draw(surface)
        pad = self.topbar.pad

        if self.correct_answer is not None:
            answer_label = fonts.mono(11, bold=True).render("CORRECT ANSWER", True, colors.MUTED)
            surface.blit(answer_label, (pad, self._answer_label_top))

            box_rect = pygame.Rect(pad, self._answer_box_top, CONTENT_W, _ANSWER_BOX_H)
            pygame.draw.rect(surface, colors.ACCENT, box_rect, border_radius=12)

            shape_rect = pygame.Rect(0, 0, 28, 28)
            shape_rect.center = (box_rect.left + 44, box_rect.centery)
            _draw_shape_glyph(surface, shape_rect, self.correct_shape, colors.WHITE)

            text_max_w = box_rect.width - 88
            text_surf = fonts.fit_display(
                self.correct_answer or "—", text_max_w, start_size=18, min_size=12, bold=True, color=colors.WHITE,
            )
            surface.blit(text_surf, text_surf.get_rect(left=box_rect.left + 76, centery=box_rect.centery))

        label = fonts.mono(11, bold=True).render(f"PLAYERS ({len(self.players)})", True, colors.MUTED)
        surface.blit(label, (pad, self._label_top))

        if not self.players:
            msg = fonts.mono(12).render("No players joined this game.", True, colors.MUTED)
            surface.blit(msg, msg.get_rect(centerx=w // 2, top=self.scroll.rect.top + 20))
        else:
            content_h = len(self.players) * (ROW_H + ROW_GAP) - ROW_GAP
            self.scroll.set_content_height(content_h)

            surface.set_clip(self.scroll.rect)
            row_y = self.scroll.rect.top - self.scroll.scroll_y
            for i, (name, score, avatar_id) in enumerate(self.players):
                row_rect = pygame.Rect(self.scroll.rect.left, row_y, self.scroll.rect.width, ROW_H)
                if row_rect.bottom >= self.scroll.rect.top and row_rect.top <= self.scroll.rect.bottom:
                    _draw_row(surface, row_rect, i + 1, name, score, avatar_id)
                row_y += ROW_H + ROW_GAP
            surface.set_clip(None)
            self.scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)

        self.end_button.draw(surface)
        self.next_button.draw(surface)
        if self.dialog is not None:
            self.dialog.draw(surface)


def _draw_row(surface, rect, rank, name, score, avatar_id=None):
    pygame.draw.rect(surface, colors.SURFACE, rect, border_radius=10)
    pygame.draw.rect(surface, colors.LINE, rect, width=2, border_radius=10)

    inner_pad = 14
    tag_surf = fonts.mono(12, bold=True).render(str(rank), True, colors.MUTED)
    tag_x = rect.left + inner_pad
    surface.blit(tag_surf, tag_surf.get_rect(midleft=(tag_x, rect.centery)))

    avatar_r = 15
    avatar_center = (tag_x + 20 + avatar_r, rect.centery)
    draw_avatar(surface, avatar_center, avatar_r, avatar_id)

    text_x = avatar_center[0] + avatar_r + 14

    score_surf = fonts.display(15, bold=True).render(f"{score:,}", True, colors.INK)
    score_x = rect.right - inner_pad - score_surf.get_width()

    name_max_w = max(10, score_x - 8 - text_x)
    name_surf = fonts.fit_display(name, name_max_w, start_size=15, min_size=10, bold=True, color=colors.INK)
    surface.blit(name_surf, name_surf.get_rect(left=text_x, centery=rect.centery))

    surface.blit(score_surf, (score_x, rect.centery - score_surf.get_height() // 2))
