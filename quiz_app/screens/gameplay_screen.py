"""
The Gameplay screen (AdminGameplay.dc.html): the host display shown
while everyone is answering the current question. Cycles through
app.game_quiz["questions"], one at a time, showing the question
number, a per-question countdown, an overall progress bar, the
question text, and that question's answer choices (two to four of
them) as shape-coded tiles - the same shapes each player's phone
shows (with no question/answer text on their end, same as Kahoot -
see quiz_app/server.py).

The tiles sit in a single row rather than a 2x2 grid - with the
landscape canvas' extra width, a row reads more like a real Kahoot
host display and leaves the question text more room to breathe above
it. A question with fewer than four answers just gets fewer, wider
tiles in that same row (capped so two answers don't balloon into two
giant tiles) rather than leaving gaps where unused tiles would have
been.

Reached from the Lobby's START GAME button, which sets up
app.game_quiz / app.game_question_index before coming here the first
time; reached again from Interim Results' NEXT QUESTION button for
each question after that.

On entry this tells the live GameServer a new question has started
(server.start_question), which opens the answer window and pushes the
shape grid to every connected phone; when the timer runs out or the
host taps anywhere to skip ahead - or as soon as every player who is
still connected has answered (server.all_answered) - it tells the server the question is
done (server.finish_question), which scores whatever was submitted and
pushes each player their own correct/wrong + running score before we
move on to the host's own Interim Results leaderboard.
"""

import math

import pygame

from .. import colors, fonts, music, storage
from ..server import is_final_round
from ..ui import image_cache
from ..ui.button import Button
from .base import Screen
from .end_game import make_end_dialog
from .falling_shapes import FallingShapesDecoration
from .shapes import SHAPES as _SHAPES
from .shapes import draw_shape_glyph as _draw_shape_glyph

QUESTION_SECONDS = 20.0  # fallback; real value comes from each question's time_limit
CONTENT_W = 1120

_MAX_TILE_W = 420

_EMPTY_QUIZ = {
    "name": "Untitled Quiz",
    "questions": [
        {"text": "No questions in this quiz yet.", "answers": ["-", "-"], "correct_index": 0},
    ],
}


def _wrap_answer_lines(text, max_width, max_height, start_size=18, min_size=11, bold=True, max_lines=3):
    """Pick the largest display-font size (from start_size down to
    min_size) whose word-wrapped lines fit within max_height, so a
    long answer wraps onto a couple of lines inside its tile instead
    of just shrinking smaller and smaller on a single line (which
    still overflowed the tile once an answer got long enough - the
    bug this replaces). Falls back to the smallest size's wrapping
    (with its own last-line ellipsis) if even that doesn't fully fit -
    still the most readable option available."""
    chosen = None
    for size in range(start_size, min_size - 1, -1):
        font = fonts.display(size, bold=bold)
        lines = _wrap_lines(text, font, max_width, max_lines=max_lines)
        line_h = font.get_linesize()
        chosen = (font, lines, line_h)
        if line_h * len(lines) <= max_height:
            break
    font, lines, _ = chosen
    return font, lines


def _wrap_lines(text, font, max_width, max_lines=3):
    """Word-wrap `text` into at most `max_lines` lines that fit
    `max_width`, ellipsizing the last line if there's more text than
    fits. Good enough for a trivia question (short/medium sentences),
    not a general text-layout engine."""
    words = text.split() or [""]
    lines = []
    current = ""
    i = 0
    for word in words:
        trial = (current + " " + word).strip()
        if not current or font.size(trial)[0] <= max_width:
            current = trial
        else:
            lines.append(current)
            current = word
            if len(lines) == max_lines:
                break
        i += 1
    if len(lines) < max_lines:
        lines.append(current)

    consumed_words = sum(len(l.split()) for l in lines)
    if consumed_words < len(words) and lines:
        last = lines[-1]
        while last and font.size(last + "…")[0] > max_width:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return lines


class GameplayScreen(Screen):
    def __init__(self):
        self.quiz = _EMPTY_QUIZ
        self.index = 0
        self.total = 1
        self.question = _EMPTY_QUIZ["questions"][0]
        self.time_limit = QUESTION_SECONDS
        self.time_left = QUESTION_SECONDS
        self._advanced = False
        self.server = None
        self._decor = FallingShapesDecoration()
        self.end_button = None
        self.dialog = None

    def on_enter(self, app):
        self.quiz = getattr(app, "game_quiz", None) or _EMPTY_QUIZ
        questions = self.quiz.get("questions") or _EMPTY_QUIZ["questions"]
        self.total = len(questions)
        self.index = min(getattr(app, "game_question_index", 0), self.total - 1)
        self.question = questions[self.index]
        self.time_limit = float(storage.question_time_limit(self.question))
        self.time_left = self.time_limit
        self._advanced = False
        self.dialog = None

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.end_button = Button((pad + CONTENT_W - 160, h - 28 - 44, 160, 44), "END GAME",
                                 on_click=lambda: self._open_dialog(app), style="outline", font_size=14)
        self._decor.layout(w, h, pad, pad + CONTENT_W)

        # Tell every connected phone this question is live so their
        # shape choices appear and their answer window opens - and how
        # many of them there are, since that can now be 2, 3, or 4.
        answers = self.question.get("answers") or ["-", "-"]
        music.play_for_question(self.index, self.total)
        self.server = getattr(app, "game_server", None)
        if self.server is not None:
            self.server.start_question(self.index, self.time_limit, len(answers), self.total)

    def _advance(self, app):
        if self._advanced:
            return
        self._advanced = True
        if self.server is not None:
            # Scores every submitted answer and pushes correct/wrong +
            # running score to each player before we show the host's
            # own leaderboard.
            self.server.finish_question(self.index, self.question.get("correct_index", 0), self.time_limit)
        app.goto("interim_results")

    def _open_dialog(self, app):
        # Questions fully played = those before this one (this one is discarded).
        self.dialog = make_end_dialog(app, self.index, on_cancel=self._close_dialog)

    def _close_dialog(self):
        self.dialog = None

    def handle_event(self, event, app):
        if self.dialog is not None:
            self.dialog.handle_event(event)
            return
        self.end_button.handle_event(event)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.end_button.rect.collidepoint(event.pos):
                return
            self._advance(app)  # host taps anywhere to move on early

    def update(self, dt, app):
        if self.dialog is not None:
            self._decor.update(dt, app.surface.get_height())
            return  # timer is paused while the host decides
        self.time_left = max(0.0, self.time_left - dt)
        if self.time_left <= 0:
            self._advance(app)
        elif self.server is not None and getattr(self.server, "all_answered", lambda: False)():
            self._advance(app)  # everyone still connected has answered - no need to wait
        self._decor.update(dt, app.surface.get_height())

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        pad = (w - CONTENT_W) // 2
        top = 32

        # -- "QUESTION X OF N" + countdown pill --
        tag_font = fonts.mono(12, bold=True)
        tag_text = f"QUESTION {self.index + 1} OF {self.total}"
        double = is_final_round(self.index, self.total)
        if double:
            tag_text += "  \u00b7  DOUBLE POINTS"
        tag_surf = tag_font.render(tag_text, True, colors.ACCENT_DARK if double else colors.MUTED)
        surface.blit(tag_surf, (pad, top + (30 - tag_surf.get_height()) // 2))

        seconds = max(0, math.ceil(self.time_left))
        pill_font = fonts.mono(14, bold=True)
        pill_text = pill_font.render(f"00:{seconds:02d}", True, colors.WHITE)
        pill_rect = pygame.Rect(0, 0, pill_text.get_width() + 32, 34)
        pill_rect.midright = (pad + CONTENT_W, top + 15)
        pygame.draw.rect(surface, colors.ACCENT, pill_rect, border_radius=17)
        surface.blit(pill_text, pill_text.get_rect(center=pill_rect.center))

        # -- "X / Y ANSWERED" (connected players only), left of the timer --
        counts = getattr(self.server, "answer_counts", None) if self.server is not None else None
        if counts is not None:
            answered, connected = counts()
            count_surf = tag_font.render(f"{answered} / {connected} ANSWERED", True, colors.INK)
            surface.blit(count_surf, count_surf.get_rect(midright=(pill_rect.left - 18, pill_rect.centery)))

        # -- overall progress bar (questions completed so far) --
        track_top = top + 30 + 16
        track_rect = pygame.Rect(pad, track_top, CONTENT_W, 8)
        pygame.draw.rect(surface, colors.LINE, track_rect, border_radius=4)
        progress = self.index / self.total if self.total else 0
        fill_w = int(track_rect.width * progress)
        if fill_w > 0:
            pygame.draw.rect(surface, colors.ACCENT, (track_rect.left, track_rect.top, fill_w, track_rect.height), border_radius=4)

        # -- question text, wrapped to a few lines --
        has_image = bool(storage.image_path(self.question.get("image")))
        q_font = fonts.display(28 if has_image else 32, bold=True)
        q_max_w = CONTENT_W - 80
        lines = _wrap_lines(self.question.get("text", ""), q_font, q_max_w)
        q_top = track_rect.bottom + 36
        line_h = q_font.get_linesize()
        for i, line in enumerate(lines):
            line_surf = q_font.render(line, True, colors.INK)
            surface.blit(line_surf, line_surf.get_rect(centerx=w // 2, top=q_top + i * line_h))
        q_bottom = q_top + len(lines) * line_h

        # -- single row of shape-coded answer tiles (2-4 of them,
        # depending on the question), vertically centered in the
        # space left below the question --
        hint_font = fonts.mono(10)
        hint_surf = hint_font.render("Tap to skip ahead", True, colors.MUTED)
        hint_top = h - 28 - hint_surf.get_height()

        answers = self.question.get("answers") or ["", ""]
        count = len(answers)

        tile_gap = 24
        # Fill the full content width when there are enough tiles to
        # need it (3 or 4), but cap how wide a tile gets with only two
        # answers rather than stretching them into two giant slabs.
        tile_w = min(_MAX_TILE_W, (CONTENT_W - (count - 1) * tile_gap) / count)
        tile_h = 150 if has_image else 180
        row_w = count * tile_w + (count - 1) * tile_gap
        row_left = pad + (CONTENT_W - row_w) / 2

        space_top = q_bottom + 24
        space_bottom = hint_top - 20
        if has_image:
            tile_top = min(space_bottom, h - 28 - 44 - 10) - tile_h   # clear of the END GAME button
            area = pygame.Rect(pad, space_top, CONTENT_W, max(0, tile_top - 16 - space_top))
            pic = image_cache.load(self.question.get("image"), min(area.width, 820), area.height, mode="fit", radius=12)
            if pic is not None:
                pic_rect = pic.get_rect(center=area.center)
                surface.blit(pic, pic_rect)
                pygame.draw.rect(surface, colors.INK, pic_rect, width=2, border_radius=12)
        else:
            tile_top = space_top + max(0, (space_bottom - space_top - tile_h) / 2)
        shape_dy, label_dy = (40, 72) if has_image else (54, 92)

        for i in range(count):
            tile_rect = pygame.Rect(row_left + i * (tile_w + tile_gap), tile_top, tile_w, tile_h)
            pygame.draw.rect(surface, colors.SURFACE, tile_rect, border_radius=14)
            pygame.draw.rect(surface, colors.INK, tile_rect, width=2, border_radius=14)

            shape_rect = pygame.Rect(0, 0, 44, 44)
            shape_rect.center = (tile_rect.centerx, tile_rect.top + shape_dy)
            _draw_shape_glyph(surface, shape_rect, _SHAPES[i], colors.INK)

            label_max_w = tile_rect.width - 24
            label_top = tile_rect.top + label_dy
            label_bottom = tile_rect.bottom - 14
            label_max_h = max(16, label_bottom - label_top)
            label_font, label_lines = _wrap_answer_lines(
                answers[i] or f"Answer {i + 1}", label_max_w, label_max_h,
                start_size=18, min_size=11, bold=True,
            )
            line_h = label_font.get_linesize()
            block_top = label_top + max(0, (label_max_h - line_h * len(label_lines)) // 2)
            for li, line in enumerate(label_lines):
                line_surf = label_font.render(line, True, colors.INK)
                surface.blit(line_surf, line_surf.get_rect(centerx=tile_rect.centerx, top=block_top + li * line_h))

        surface.blit(hint_surf, hint_surf.get_rect(centerx=w // 2, top=hint_top))
        self.end_button.draw(surface)
        if self.dialog is not None:
            self.dialog.draw(surface)
