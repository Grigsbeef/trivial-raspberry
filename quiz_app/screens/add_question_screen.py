"""
The Add Question screen (AdminAddQuestion.dc.html): compose one
multiple-choice question - the question text, two to four answer
options, and which one is correct - then move on. Reached from New
Quiz's "+ NEW QUESTION" button, and loops back to a fresh copy of
itself for each additional question until you leave via a back
action.

Navigation matches the wireframe's two "back" affordances: the top
chevron cancels out to the New Quiz screen entirely, while the bottom
BACK button steps to the previous question (or also bails out to New
Quiz, if this is the first one).

Answers sit in a 2x2 grid of slots rather than a single vertical
stack - the extra width of the landscape canvas is put to use instead
of leaving empty answer rows' worth of space on either side. A new
question starts with the minimum of two answers; a dashed "+ ADD
ANSWER" ghost slot grows that up to four, and a small "x" on each
filled slot (once there are more than two) shrinks it back down.
"""

import pygame

from .. import colors, fonts, storage
from ..ui.button import Button
from ..ui.image_slot import ImageSlot
from ..ui.pill_button import PillButton
from ..ui.text_input import TextInput
from ..ui.time_stepper import TimeStepper
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

_RADIO_R = 11
_SAVED_FLASH_S = 1.6
CONTENT_W = 760
_RADIO_COL_W = 36
_COL_GAP = 28
_REMOVE_R = 10

MIN_ANSWERS = 2
MAX_ANSWERS = 4


class AddQuestionScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Add Question")
        self.question_input = None
        self.answer_count = MIN_ANSWERS
        self.answer_inputs = []
        self.radio_rects = []
        self.remove_rects = []
        self.add_rect = None
        self.correct_index = 0
        self.back_button = None
        self.next_button = None
        self.save_quiz_pill = None
        self._error = ""
        self._saved_flash = 0.0
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        if getattr(app, "quiz_draft", None) is None:
            app.quiz_draft = {"name": "", "questions": []}

        questions = app.quiz_draft["questions"]
        index = getattr(app, "editing_question_index", len(questions))
        self.index = index
        existing = questions[index] if index < len(questions) else None
        self._error = ""
        self._saved_flash = 0.0

        # New Quiz and Edit Quiz Questions both funnel into this same
        # screen to add a question; this says which one to return to.
        self._return_to = getattr(app, "add_question_return_to", "new_quiz")

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)

        self.topbar.on_back = lambda: app.goto(self._return_to)
        self.topbar.right_text = f"Q{index + 1}"
        self.save_quiz_pill = PillButton(
            (w - pad, TopBar.HEIGHT // 2),
            "SAVE QUIZ",
            on_click=lambda: self._save_quiz(app),
        )
        self.topbar.right = self.save_quiz_pill

        btn_h = 58
        buttons_top = h - 32 - btn_h

        # Vertically center the question+answers block in the space
        # between the top bar and the nav buttons, rather than pinning
        # it to the top - on the tall landscape canvas, anchoring it at
        # the top would leave a big dead gap at the bottom instead. The
        # grid area always reserves room for two rows, whether 2, 3, or
        # 4 answers are actually in use, so growing/shrinking the
        # answer count never shifts anything else on the screen.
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
            initial=existing["text"] if existing else "",
            max_len=160,
        )
        self.image_slot = ImageSlot((pad + CONTENT_W - 180, y, 180, q_h), existing.get("image") if existing else None)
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

        if existing:
            answer_count = len(existing["answers"])
            self.answer_count = max(MIN_ANSWERS, min(MAX_ANSWERS, answer_count))
            texts = list(existing["answers"])
            self.correct_index = existing["correct_index"]
        else:
            self.answer_count = MIN_ANSWERS
            texts = []
            self.correct_index = 0

        self.answer_inputs = []
        self._rebuild_answer_grid(texts)

        btn_gap = 16
        btn_w = (CONTENT_W - btn_gap) // 2
        self.back_button = Button(
            (pad, buttons_top, btn_w, btn_h),
            "BACK",
            on_click=lambda: self._go_back(app),
            style="outline",
            font_size=15,
        )
        self.next_button = Button(
            (pad + btn_w + btn_gap, buttons_top, btn_w, btn_h),
            "NEXT",
            on_click=lambda: self._go_next(app),
            style="primary",
            font_size=15,
        )

    def _rebuild_answer_grid(self, texts=None):
        """(Re)builds the answer TextInputs/radio dots/remove-x's/add-
        ghost-slot for the current self.answer_count (2-4), using the
        fixed grid geometry computed in on_enter. `texts` carries over
        whatever's already typed - omit it to pull from the inputs
        that exist right now (growing the count), or pass an explicit
        list (shrinking the count, after an answer's been removed)."""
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
                TextInput((field_x, field_y, field_w, row_h), placeholder=f"Answer {i + 1}", initial=initial_text, max_len=60)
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

    def _go_back(self, app):
        if self.index == 0:
            app.goto(self._return_to)
        else:
            app.editing_question_index = self.index - 1
            app.goto("add_question")

    def _go_next(self, app):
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

        app.editing_question_index = self.index + 1
        app.goto("add_question")

    def _save_quiz(self, app):
        """Save the quiz to disk right now, without leaving this screen.
        Folds in the question currently being edited too, but only if
        it's actually complete - an unfinished draft question is left
        out rather than saved half-filled."""
        data = self._collect()
        questions = app.quiz_draft["questions"]
        if data["text"] and all(data["answers"]):
            if storage.has_duplicate_answers(data["answers"]):
                self._error = "Two answers are the same - make each one different."
                return
            if self.index < len(questions):
                questions[self.index] = data
            else:
                questions.append(data)

        if not questions:
            self._error = "Add at least one complete question before saving."
            return

        app.quiz_draft["name"] = (app.quiz_draft.get("name") or "").strip() or "Untitled Quiz"
        wanted = app.quiz_draft["name"]
        saved_as = storage.save_quiz(app.quiz_draft)
        self._error = ""
        self._saved_text = "QUIZ SAVED" if saved_as == wanted else f"SAVED AS \u201c{saved_as}\u201d"
        self._saved_flash = _SAVED_FLASH_S if saved_as == wanted else 4.0

    def handle_event(self, event, app):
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
        self.next_button.handle_event(event)

    def update(self, dt, app):
        self.question_input.update(dt)
        for a in self.answer_inputs:
            a.update(dt)
        if self._saved_flash > 0:
            self._saved_flash = max(0.0, self._saved_flash - dt)
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        self.topbar.draw(surface)
        pad = self.topbar.pad

        if self._saved_flash > 0:
            saved_surf = fonts.mono(10, bold=True).render(getattr(self, "_saved_text", "QUIZ SAVED"), True, colors.ACCENT)
            surface.blit(saved_surf, saved_surf.get_rect(right=w - pad, top=TopBar.HEIGHT + 10))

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
        self.next_button.draw(surface)
