"""
The New Quiz screen (AdminNewQuiz.dc.html): name the quiz, then start
adding questions to it. The quiz being built lives on the app as
`app.quiz_draft` (a dict with "name" and "questions") while you're on
it; leaving via the back chevron saves it to disk (quiz_app/data/quizzes.json)
if it has at least one question, or quietly discards it otherwise.
"""

from .. import colors, fonts, storage
from ..ui.button import Button
from ..ui.text_input import TextInput
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

CONTENT_W = 640


class NewQuizScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("New Quiz")
        self.name_input = None
        self.new_question_btn = None
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        if getattr(app, "quiz_draft", None) is None:
            app.quiz_draft = {"name": "", "questions": []}

        self.topbar.on_back = lambda: self._leave(app)

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)

        # Vertically center this small form in the available space below
        # the top bar, rather than pinning it to the top - on the tall
        # landscape canvas, anchoring it at the top leaves a big dead
        # gap below instead.
        form_h = 36 + 24 + 54 + 20 + 24 + 40 + 60
        top = TopBar.HEIGHT + max(36, (h - TopBar.HEIGHT - form_h) // 2)

        self._name_label_y = top
        field_top = self._name_label_y + 24
        self.name_input = TextInput(
            (pad, field_top, CONTENT_W, 54),
            placeholder="e.g. Chapter 4 Review",
            initial=app.quiz_draft["name"],
        )

        btn_h = 60
        self.new_question_btn = Button(
            (pad, field_top + 54 + 40, CONTENT_W, btn_h),
            "+ NEW QUESTION",
            on_click=lambda: self._start_question(app),
            style="primary",
        )

    def _leave(self, app):
        app.quiz_draft["name"] = self.name_input.text.strip() or "Untitled Quiz"
        if app.quiz_draft["questions"]:
            storage.save_quiz(app.quiz_draft)
        app.quiz_draft = None
        app.goto("create")

    def _start_question(self, app):
        app.quiz_draft["name"] = self.name_input.text.strip() or "Untitled Quiz"
        app.editing_question_index = len(app.quiz_draft["questions"])
        app.add_question_return_to = "new_quiz"
        app.goto("add_question")

    def handle_event(self, event, app):
        self.topbar.handle_event(event)
        self.name_input.handle_event(event)
        self.new_question_btn.handle_event(event)

    def update(self, dt, app):
        self.name_input.update(dt)
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        self.topbar.draw(surface)

        label = fonts.mono(11, bold=True).render("QUIZ NAME", True, colors.MUTED)
        surface.blit(label, (self.topbar.pad, self._name_label_y))
        self.name_input.draw(surface)

        count = len(app.quiz_draft["questions"]) if getattr(app, "quiz_draft", None) else 0
        caption_text = f"{count} question{'s' if count != 1 else ''} added so far"
        caption = fonts.mono(12).render(caption_text, True, colors.MUTED)
        surface.blit(caption, caption.get_rect(centerx=w // 2, top=self.name_input.rect.bottom + 20))

        self.new_question_btn.draw(surface)
