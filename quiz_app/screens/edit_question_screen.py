"""
The Edit Question screen (AdminEditQuestion.dc.html): change one
question already in a quiz - its text, its two-to-four answers, and
which one is correct - reached from Edit Quiz Questions' per-row EDIT
button. SAVE writes straight to disk and returns to that list; BACK
discards whatever you changed since opening it.

Mirrors Add Question's layout: the answers sit in a 2x2 grid of
slots, centered in the same content column, so the two screens feel
like the same form - including the dashed "+ ADD ANSWER" slot (up to
four) and the small "x" on each filled slot once there are more than
two, for shrinking back down.
"""

import pygame

from .. import colors, fonts, storage
from ..ui.button import Button
from ..ui.image_slot import ImageSlot
from ..ui.confirm_dialog import ConfirmDialog
from ..ui.pill_button import PillButton
from ..ui.text_input import TextInput
from ..ui.time_stepper import TimeStepper
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

_RADIO_R = 11
_EMPTY_QUESTION = {"text": "", "answers": ["", ""], "correct_index": 0}
CONTENT_W = 760
_RADIO_COL_W = 36
_COL_GAP = 28
_REMOVE_R = 10

MIN_ANSWERS = 2
MAX_ANSWERS = 4


class EditQuestionScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Edit Question")
        self.question_input = None
        self.answer_count = MIN_ANSWERS
        self.answer_inputs = []
        self.radio_rects = []
        self.remove_rects = []
        self.add_rect = None
        self.correct_index = 0
        self.back_button = None
        self.save_button = None
        self.delete_pill = None
        self.confirm = None
        self._error = ""
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        questions = app.quiz_draft["questions"]
        self.index = getattr(app, "editing_question_index", 0)
        exists = self.index < len(questions)
        existing = questions[self.index] if exists else _EMPTY_QUESTION
        self._error = ""
        self.confirm = None

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)
        self._surface_size = (w, h)

        self.topbar.on_back = lambda: app.goto("edit_quiz_questions")
        self.topbar.right_text = f"Q{self.index + 1}"
        if exists:
            self.delete_pill = PillButton(
                (w - pad, TopBar.HEIGHT // 2),
                "DELETE",
                on_click=lambda: self._confirm_delete(app),
                color=colors.SUNRISE,
            )
            self.topbar.right = self.delete_pill
        else:
            self.delete_pill = None
            self.topbar.right = None

        btn_h = 58
        buttons_top = h - 32 - btn_h

        # Vertically center the form in the space between the top bar
        # and the nav buttons - see add_question_screen.py (same idea,
        # including the fixed two-row grid area regardless of answer
        # count, so growing/shrinking it never shifts anything else).
        q_h = 100
        row_h = 54
        row_gap = 18
        form_h = 24 + q_h + 28 + 26 + (row_h * 2 + row_gap) + 22 + TimeStepper.HEIGHT
        available_h = buttons_top - 24 - TopBar.HEIGHT
        y = TopBar.HEIGHT + max(24, (available_h - form_h) // 2)

        self._question_label_y = y
        y += 24
        self.question_input = TextInput(
            (pad, y, CONTENT_W - 200, q_h),
            placeholder="Type your question…",
            initial=existing["text"],
            max_len=160,
        )
        self.image_slot = ImageSlot((pad + CONTENT_W - 180, y, 180, q_h), existing.get("image"))
        y += q_h + 28

        self._answers_label_y = y
        y += 26

        self._grid_pad = pad
        self._grid_y = y
        self._field_w = (CONTENT_W - _COL_GAP) / 2 - _RADIO_COL_W
        self._row_h = row_h
        self._row_gap = row_gap
        self.time_stepper = TimeStepper(
            pad, y + row_h * 2 + row_gap + 22, CONTENT_W,
            storage.question_time_limit(existing),
        )

        answer_count = len(existing["answers"])
        self.answer_count = max(MIN_ANSWERS, min(MAX_ANSWERS, answer_count))
        self.correct_index = existing.get("correct_index", 0)

        self.answer_inputs = []
        self._rebuild_answer_grid(list(existing["answers"]))

        btn_gap = 16
        btn_w = (CONTENT_W - btn_gap) // 2
        self.back_button = Button(
            (pad, buttons_top, btn_w, btn_h),
            "BACK",
            on_click=lambda: app.goto("edit_quiz_questions"),
            style="outline",
            font_size=15,
        )
        self.save_button = Button(
            (pad + btn_w + btn_gap, buttons_top, btn_w, btn_h),
            "SAVE",
            on_click=lambda: self._save(app),
            style="primary",
            font_size=15,
        )

    def _rebuild_answer_grid(self, texts=None):
        """(Re)builds the answer TextInputs/radio dots/remove-x's/add-
        ghost-slot for the current self.answer_count (2-4) - see
        add_question_screen.py's identical helper for the full
        explanation."""
        if texts is None:
            texts = [a.text for a in self.answer_inputs]

        pad, y = self._grid_pad, self._grid_y
        field_w, row_h, row_gap = self._field_w, self._row_h, self._row_gap

        self.answer_inputs = []
        self.radio_rects = []
        self.remove_rects = []
        self.add_rect = None

        for i in range(self.answer_count):
            col, row = i % 2, i // 2
            field_x = pad + col * (field_w + _RADIO_COL_W + _COL_GAP)
            field_y = y + row * (row_h + row_gap)
            initial_text = texts[i] if i < len(texts) else ""
            self.answer_inputs.append(
                TextInput(
                    (field_x, field_y, field_w, row_h),
                    placeholder=f"Answer {i + 1}",
                    initial=initial_text,
                    max_len=60,
                )
            )
            radio_rect = pygame.Rect(0, 0, 30, 30)
            radio_rect.center = (field_x + field_w + _RADIO_COL_W // 2, field_y + row_h // 2)
            self.radio_rects.append(radio_rect)

            remove_rect = None
            if self.answer_count > MIN_ANSWERS:
                remove_rect = pygame.Rect(0, 0, _REMOVE_R * 2, _REMOVE_R * 2)
                remove_rect.center = (field_x + field_w, field_y)
            self.remove_rects.append(remove_rect)

        if self.answer_count < MAX_ANSWERS:
            i = self.answer_count
            col, row = i % 2, i // 2
            field_x = pad + col * (field_w + _RADIO_COL_W + _COL_GAP)
            field_y = y + row * (row_h + row_gap)
            self.add_rect = pygame.Rect(field_x, field_y, field_w, row_h)

        if self.correct_index >= self.answer_count:
            self.correct_index = 0

    def _add_answer(self):
        if self.answer_count < MAX_ANSWERS:
            self.answer_count += 1
            self._rebuild_answer_grid()

    def _remove_answer(self, i):
        if self.answer_count <= MIN_ANSWERS:
            return
        texts = [a.text for a in self.answer_inputs]
        del texts[i]
        if self.correct_index == i:
            self.correct_index = 0
        elif self.correct_index > i:
            self.correct_index -= 1
        self.answer_count -= 1
        self._rebuild_answer_grid(texts)

    def _collect(self):
        data = {
            "text": self.question_input.text.strip(),
            "answers": [a.text.strip() for a in self.answer_inputs],
            "correct_index": self.correct_index,
            "time_limit": self.time_stepper.value,
        }
        if self.image_slot.name:
            data["image"] = self.image_slot.name
        return data

    def _save(self, app):
        data = self._collect()
        if not data["text"] or any(not a for a in data["answers"]):
            self._error = "Fill in the question and all its answers."
            return
        if storage.has_duplicate_answers(data["answers"]):
            self._error = "Two answers are the same - make each one different."
            return

        questions = app.quiz_draft["questions"]
        if self.index < len(questions):
            questions[self.index] = data
        else:
            questions.append(data)

        storage.save_quiz(app.quiz_draft)
        app.goto("edit_quiz_questions")

    def _confirm_delete(self, app):
        preview = self.question_input.text.strip() or f"Question {self.index + 1}"

        def do_delete():
            del app.quiz_draft["questions"][self.index]
            storage.save_quiz(app.quiz_draft)
            app.goto("edit_quiz_questions")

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
        self.question_input.handle_event(event)
        self.image_slot.handle_event(event)
        for a in self.answer_inputs:
            a.handle_event(event)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.radio_rects):
                if r.collidepoint(event.pos):
                    self.correct_index = i
            for i, r in enumerate(self.remove_rects):
                if r is not None and r.collidepoint(event.pos):
                    self._remove_answer(i)
                    break
            if self.add_rect is not None and self.add_rect.collidepoint(event.pos):
                self._add_answer()
        self.time_stepper.handle_event(event)
        self.back_button.handle_event(event)
        self.save_button.handle_event(event)

    def update(self, dt, app):
        self.question_input.update(dt)
        for a in self.answer_inputs:
            a.update(dt)
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        self.topbar.draw(surface)
        pad = self.topbar.pad

        q_label = fonts.mono(11, bold=True).render("QUESTION", True, colors.MUTED)
        surface.blit(q_label, (pad, self._question_label_y))
        self.question_input.draw(surface)
        self.image_slot.draw(surface)
        pic_label = fonts.mono(11, bold=True).render("PICTURE", True, colors.MUTED)
        surface.blit(pic_label, (pad + CONTENT_W - 180, self._question_label_y))

        ans_label = fonts.mono(11, bold=True).render(
            f"ANSWERS ({self.answer_count})", True, colors.MUTED
        )
        surface.blit(ans_label, (pad, self._answers_label_y))
        correct_label = fonts.mono(11, bold=True).render("CORRECT", True, colors.MUTED)
        surface.blit(correct_label, correct_label.get_rect(right=pad + CONTENT_W, top=self._answers_label_y))

        for i, answer_input in enumerate(self.answer_inputs):
            answer_input.draw(surface)
            radio_rect = self.radio_rects[i]
            is_correct = i == self.correct_index
            fill = colors.ACCENT if is_correct else colors.SURFACE
            pygame.draw.circle(surface, fill, radio_rect.center, _RADIO_R)
            pygame.draw.circle(surface, colors.INK, radio_rect.center, _RADIO_R, width=2)

            remove_rect = self.remove_rects[i]
            if remove_rect is not None:
                pygame.draw.circle(surface, colors.SURFACE, remove_rect.center, _REMOVE_R)
                pygame.draw.circle(surface, colors.MUTED, remove_rect.center, _REMOVE_R, width=2)
                x_surf = fonts.mono(12, bold=True).render("×", True, colors.MUTED)
                surface.blit(x_surf, x_surf.get_rect(center=remove_rect.center))

        if self.add_rect is not None:
            pygame.draw.rect(surface, colors.PAPER, self.add_rect, border_radius=8)
            pygame.draw.rect(surface, colors.LINE, self.add_rect, width=2, border_radius=8)
            add_surf = fonts.mono(12, bold=True).render("+ ADD ANSWER", True, colors.MUTED)
            surface.blit(add_surf, add_surf.get_rect(center=self.add_rect.center))

        if self._error:
            err_surf = fonts.mono(11).render(self._error, True, colors.ACCENT_DARK)
            surface.blit(err_surf, err_surf.get_rect(centerx=w // 2, bottom=self.back_button.rect.top - 10))

        self.time_stepper.draw(surface)
        self.back_button.draw(surface)
        self.save_button.draw(surface)

        if self.confirm is not None:
            self.confirm.draw(surface)
