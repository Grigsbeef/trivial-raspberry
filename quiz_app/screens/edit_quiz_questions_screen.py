"""
The Edit Quiz Questions screen (AdminEditQuizQuestions.dc.html): the
question list for one saved quiz, opened from Edit a Quiz. Tap a
question's EDIT button to change it, its trash icon to delete it (with
confirmation), or add a new one - all three operate on the same
app.quiz_draft the New Quiz flow uses. Every change is flushed to disk
(quiz_app/data/quizzes.json) right away for deletes, and when you leave
for anything else, so nothing you did is silently lost.
"""

import pygame

from .. import colors, fonts, storage
from ..ui.button import Button
from ..ui.confirm_dialog import ConfirmDialog
from ..ui.icons import draw_trash
from ..ui.scroll_area import ScrollArea
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

ROW_H = 66
ROW_GAP = 10
CONTENT_W = 760


def _row_action_rects(rect):
    pad = 14
    edit_label_w = fonts.mono(10, bold=True).size("EDIT")[0] + 26
    edit_rect = pygame.Rect(0, 0, edit_label_w, 32)
    edit_rect.midright = (rect.right - pad, rect.centery)

    trash_rect = pygame.Rect(0, 0, 28, 28)
    trash_rect.midright = (edit_rect.left - 12, rect.centery)

    return trash_rect, edit_rect


class EditQuizQuestionsScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Quiz")
        self.scroll = None
        self.add_button = None
        self.confirm = None
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        if getattr(app, "quiz_draft", None) is None:
            app.quiz_draft = {"name": "Untitled Quiz", "questions": []}

        self.topbar.title = app.quiz_draft.get("name") or "Untitled Quiz"
        self.topbar.on_back = lambda: self._leave(app)
        self.confirm = None

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)
        list_top = TopBar.HEIGHT + 24
        self._surface_size = (w, h)

        btn_h = 60
        buttons_top = h - 32 - btn_h
        self.add_button = Button(
            (pad, buttons_top, CONTENT_W, btn_h),
            "+ ADD QUESTION",
            on_click=lambda: self._add_question(app),
            style="primary",
        )

        viewport = pygame.Rect(pad, list_top, CONTENT_W, buttons_top - 20 - list_top)
        self.scroll = ScrollArea(viewport)

    def _leave(self, app):
        storage.save_quiz(app.quiz_draft)
        app.quiz_draft = None
        app.goto("edit_quiz_list")

    def _add_question(self, app):
        app.add_question_return_to = "edit_quiz_questions"
        app.editing_question_index = len(app.quiz_draft["questions"])
        app.goto("add_question")

    def _edit_question(self, app, index):
        app.editing_question_index = index
        app.goto("edit_question")

    def _confirm_delete(self, app, index):
        questions = app.quiz_draft["questions"]
        preview = questions[index].get("text") or f"Question {index + 1}"

        def do_delete():
            del app.quiz_draft["questions"][index]
            storage.save_quiz(app.quiz_draft)
            self.confirm = None

        self.confirm = ConfirmDialog(
            self._surface_size,
            "Delete this question?",
            preview,
            on_confirm=do_delete,
            on_cancel=lambda: setattr(self, "confirm", None),
        )

    def handle_event(self, event, app):
        if self.confirm is not None:
            self.confirm.handle_event(event)
            return

        self.topbar.handle_event(event)
        if app.quiz_draft is None:
            # The back chevron above just left this screen (it saves and
            # clears the draft before navigating away) - nothing left to
            # do with this event here.
            return
        questions = app.quiz_draft["questions"]

        self.scroll.handle_event(event, app.mouse_pos())
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            row_y = self.scroll.rect.top - self.scroll.scroll_y
            for i in range(len(questions)):
                row_rect = pygame.Rect(self.scroll.rect.left, row_y, self.scroll.rect.width, ROW_H)
                if row_rect.collidepoint(event.pos):
                    trash_rect, _ = _row_action_rects(row_rect)
                    if trash_rect.collidepoint(event.pos):
                        self._confirm_delete(app, i)
                    else:
                        self._edit_question(app, i)
                    return
                row_y += ROW_H + ROW_GAP

        self.add_button.handle_event(event)

    def update(self, dt, app):
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        self.topbar.draw(surface)

        questions = app.quiz_draft["questions"]
        if not questions:
            msg = fonts.mono(12).render("No questions yet.", True, colors.MUTED)
            surface.blit(msg, msg.get_rect(centerx=w // 2, top=TopBar.HEIGHT + 50))
        else:
            content_h = len(questions) * (ROW_H + ROW_GAP) - ROW_GAP
            self.scroll.set_content_height(content_h)

            surface.set_clip(self.scroll.rect)
            row_y = self.scroll.rect.top - self.scroll.scroll_y
            for i, q in enumerate(questions):
                row_rect = pygame.Rect(self.scroll.rect.left, row_y, self.scroll.rect.width, ROW_H)
                if row_rect.bottom >= self.scroll.rect.top and row_rect.top <= self.scroll.rect.bottom:
                    _draw_question_row(surface, row_rect, i + 1, q)
                row_y += ROW_H + ROW_GAP
            surface.set_clip(None)
            self.scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)

        self.add_button.draw(surface)

        if self.confirm is not None:
            self.confirm.draw(surface)


def _draw_question_row(surface, rect, number, question):
    pygame.draw.rect(surface, colors.SURFACE, rect, border_radius=8)
    pygame.draw.rect(surface, colors.LINE, rect, width=2, border_radius=8)

    pad = 14
    badge_r = 15
    badge_center = (rect.left + pad + badge_r, rect.centery)
    pygame.draw.circle(surface, colors.PAPER, badge_center, badge_r)
    pygame.draw.circle(surface, colors.INK, badge_center, badge_r, width=2)
    num_surf = fonts.mono(12, bold=True).render(str(number), True, colors.INK)
    surface.blit(num_surf, num_surf.get_rect(center=badge_center))

    trash_rect, edit_rect = _row_action_rects(rect)

    draw_trash(surface, trash_rect, colors.SUNRISE)

    pygame.draw.rect(surface, colors.ACCENT, edit_rect, border_radius=16)
    edit_label = fonts.mono(10, bold=True).render("EDIT", True, colors.WHITE)
    surface.blit(edit_label, edit_label.get_rect(center=edit_rect.center))

    text_x = badge_center[0] + badge_r + 14
    text_max_w = trash_rect.left - 12 - text_x
    text = question.get("text") or "(empty question)"
    text_surf = fonts.fit_display(text, text_max_w, start_size=15, min_size=11, color=colors.INK)
    surface.blit(text_surf, text_surf.get_rect(left=text_x, centery=rect.centery))
