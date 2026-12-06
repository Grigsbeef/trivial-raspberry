"""
The Edit a Quiz screen (AdminEditQuizList.dc.html): pick one of your
saved quizzes to edit, or delete one outright. Tapping the row body
loads it into the same in-progress "quiz_draft" the New Quiz flow
uses, and moves on to its question list; the trash icon deletes it
after a confirmation, since that can't be undone.
"""

import copy

import pygame

from .. import colors, fonts, storage
from ..ui import image_cache
from ..ui.confirm_dialog import ConfirmDialog
from ..ui.icons import draw_trash
from ..ui.scroll_area import ScrollArea
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

ROW_H = 76
ROW_GAP = 10
CONTENT_W = 760


def _row_action_rects(rect):
    pad = 14
    edit_label_w = fonts.mono(10, bold=True).size("EDIT")[0] + 26
    edit_rect = pygame.Rect(0, 0, edit_label_w, 32)
    edit_rect.midright = (rect.right - pad, rect.centery)

    trash_rect = pygame.Rect(0, 0, 30, 30)
    trash_rect.midright = (edit_rect.left - 14, rect.centery)

    return trash_rect, edit_rect


class EditQuizListScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Edit a Quiz")
        self.quizzes = []
        self.scroll = None
        self.confirm = None
        self._decor = FallingShapesDecoration()

    def on_enter(self, app):
        self.topbar.on_back = lambda: app.goto("create")
        self.quizzes = storage.load_quizzes()
        self.confirm = None

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)
        list_top = TopBar.HEIGHT + 24
        viewport = pygame.Rect(pad, list_top, CONTENT_W, h - 32 - list_top)
        self.scroll = ScrollArea(viewport)
        self._surface_size = (w, h)

    def _edit(self, app, quiz):
        app.quiz_draft = storage.begin_edit(quiz)
        app.goto("edit_quiz_questions")

    def _confirm_delete(self, app, quiz):
        name = quiz.get("name", "Untitled Quiz")

        def do_delete():
            storage.delete_quiz(name)
            self.quizzes = storage.load_quizzes()
            self.confirm = None

        self.confirm = ConfirmDialog(
            self._surface_size,
            f"Delete “{name}”?",
            "This deletes the quiz and all of its questions. This can't be undone.",
            on_confirm=do_delete,
            on_cancel=lambda: setattr(self, "confirm", None),
        )

    def handle_event(self, event, app):
        if self.confirm is not None:
            self.confirm.handle_event(event)
            return

        self.topbar.handle_event(event)
        if not self.quizzes:
            return

        self.scroll.handle_event(event, app.mouse_pos())
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            row_y = self.scroll.rect.top - self.scroll.scroll_y
            for quiz in self.quizzes:
                row_rect = pygame.Rect(self.scroll.rect.left, row_y, self.scroll.rect.width, ROW_H)
                if row_rect.collidepoint(event.pos):
                    trash_rect, _ = _row_action_rects(row_rect)
                    if trash_rect.collidepoint(event.pos):
                        self._confirm_delete(app, quiz)
                    else:
                        self._edit(app, quiz)
                    return
                row_y += ROW_H + ROW_GAP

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
            sub = fonts.mono(12).render("Create one first to edit it.", True, colors.MUTED)
            surface.blit(sub, sub.get_rect(centerx=w // 2, top=TopBar.HEIGHT + 128))
        else:
            content_h = len(self.quizzes) * (ROW_H + ROW_GAP) - ROW_GAP
            self.scroll.set_content_height(content_h)

            surface.set_clip(self.scroll.rect)
            row_y = self.scroll.rect.top - self.scroll.scroll_y
            for quiz in self.quizzes:
                row_rect = pygame.Rect(self.scroll.rect.left, row_y, self.scroll.rect.width, ROW_H)
                if row_rect.bottom >= self.scroll.rect.top and row_rect.top <= self.scroll.rect.bottom:
                    _draw_row(surface, row_rect, quiz)
                row_y += ROW_H + ROW_GAP
            surface.set_clip(None)
            self.scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)

        if self.confirm is not None:
            self.confirm.draw(surface)


def _draw_row(surface, rect, quiz):
    pygame.draw.rect(surface, colors.SURFACE, rect, border_radius=8)
    pygame.draw.rect(surface, colors.LINE, rect, width=2, border_radius=8)

    pad = 14
    thumb = pygame.Rect(rect.left + pad, rect.centery - 24, 48, 48)
    pygame.draw.rect(surface, colors.PLACEHOLDER, thumb, border_radius=6)
    thumb_name = storage.quiz_thumbnail_name(quiz)
    thumb_img = image_cache.load(thumb_name, thumb.width, thumb.height, mode="fill", radius=6) if thumb_name else None
    if thumb_img is not None:
        surface.blit(thumb_img, thumb)
    pygame.draw.rect(surface, colors.INK, thumb, width=2, border_radius=6)

    trash_rect, edit_rect = _row_action_rects(rect)

    draw_trash(surface, trash_rect, colors.SUNRISE)

    pygame.draw.rect(surface, colors.ACCENT, edit_rect, border_radius=16)
    edit_label = fonts.mono(10, bold=True).render("EDIT", True, colors.WHITE)
    surface.blit(edit_label, edit_label.get_rect(center=edit_rect.center))

    text_x = thumb.right + 14
    text_max_w = trash_rect.left - 12 - text_x
    name_surf = fonts.fit_display(
        quiz.get("name", "Untitled Quiz"), text_max_w, start_size=16, min_size=11,
        bold=True, color=colors.INK,
    )
    surface.blit(name_surf, (text_x, rect.top + 16))

    count = len(quiz.get("questions", []))
    sub_surf = fonts.mono(11).render(f"{count} question{'s' if count != 1 else ''}", True, colors.MUTED)
    surface.blit(sub_surf, (text_x, rect.top + 16 + name_surf.get_height() + 5))
