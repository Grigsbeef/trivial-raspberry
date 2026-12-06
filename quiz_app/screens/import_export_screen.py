"""
Import / Export Quizzes: bring a quiz in from a Kahoot! details PDF, a
spreadsheet (.xlsx) or a .json file, or save one of your quizzes out as
.xlsx / .json. The file-reading itself lives in quiz_app/quiz_io.py.

There is no file-picker on a Raspberry Pi touchscreen, so files arrive
one of three ways: drag a file onto the app window, drop it in the
import folder (quiz_app/data/import/), or upload it from any browser on
the same network at the admin server's /quizzes page (shown here).
Exports are written to quiz_app/data/exports/ and can also be
downloaded from that same web page.
"""

import os
import shutil

import pygame

from .. import colors, fonts, quiz_io, storage
from ..ui import file_dialog
from ..ui.button import Button
from ..ui.qr import make_qr_surface
from ..ui.scroll_area import ScrollArea
from ..ui.topbar import TopBar
from .base import Screen
from .falling_shapes import FallingShapesDecoration

CONTENT_W = 760
ROW_H = 64
ROW_GAP = 10
_FOOTER_H = 104
_QR = 76


def _wrap(text, font, width):
    lines, line = [], ""
    for word in str(text).split():
        trial = f"{line} {word}".strip()
        if font.size(trial)[0] <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def _size_text(n):
    return f"{n / 1024:.0f} KB" if n < 1024 * 1024 else f"{n / 1024 / 1024:.1f} MB"


class ImportExportScreen(Screen):
    def __init__(self):
        self.topbar = TopBar("Import / Export")
        self.mode = "import"        # "import" | "export"
        self.view = "list"          # import only: "list" | "preview" | "message"
        self.files = []
        self.quizzes = []
        self.result = None
        self.message = ("", "")     # (heading, body) for the message view
        self.notice = ""
        self.scroll = None
        self.warn_scroll = None
        self.tab_buttons = []
        self.action_buttons = []
        self.qr_surface = None
        self._qr_url = None
        self._upload_url = None
        self._decor = FallingShapesDecoration()

    # ------------------------------------------------------------ setup
    def on_enter(self, app):
        self.mode, self.view, self.result, self.notice = "import", "list", None, ""
        self.topbar.on_back = lambda: self._back(app)
        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self._pad, self._w, self._h = pad, w, h
        self.topbar.pad = pad
        self._decor.layout(w, h, pad, pad + CONTENT_W)

        admin = getattr(app, "admin_server", None)
        self._upload_url = (admin.url() + "quizzes") if admin is not None else None
        if self._upload_url and self._qr_url != self._upload_url:
            self._qr_url = self._upload_url
            self.qr_surface = make_qr_surface(self._upload_url)

        self._tab_y = TopBar.HEIGHT + 20
        self.choose_button = Button((pad + CONTENT_W - 240, self._tab_y, 240, 40), "CHOOSE FILE...",
                                    self._choose_file, style="primary", font_size=13)
        self.tab_buttons = [
            Button((pad, self._tab_y, 150, 40), "IMPORT", lambda: self._set_mode("import"), font_size=13),
            Button((pad + 160, self._tab_y, 150, 40), "EXPORT", lambda: self._set_mode("export"), font_size=13),
        ]
        self._list_top = self._tab_y + 40 + 56
        footer = (_FOOTER_H + 16) if self._upload_url else 0
        self._footer_top = h - 28 - _FOOTER_H
        self.scroll = ScrollArea(pygame.Rect(pad, self._list_top, CONTENT_W, h - 28 - footer - self._list_top))
        self.warn_scroll = ScrollArea(pygame.Rect(pad + 20, self._list_top + 96, CONTENT_W - 40, 190))
        self._refresh()

    def _choose_file(self):
        path = file_dialog.choose_file(
            "Choose a quiz file",
            [("Quiz files", "*.pdf *.xlsx *.json *.zip"), ("All files", "*.*")])
        if path is None:
            self.notice = "No file dialog on this device - drag a file onto this window instead."
        elif path:
            self.notice = ""
            self._accept_drop(path)

    def _back(self, app):
        if self.mode == "import" and self.view != "list":
            self.view = "list"
            self._refresh()
        else:
            app.goto("create")

    def _set_mode(self, mode):
        self.mode, self.view, self.notice = mode, "list", ""
        self.scroll.scroll_y = 0
        self._refresh()

    def _refresh(self):
        self.files = []
        d = storage.import_dir()
        if os.path.isdir(d):
            for fn in sorted(os.listdir(d)):
                p = os.path.join(d, fn)
                if os.path.isfile(p) and fn.lower().endswith(quiz_io.SUPPORTED_EXTENSIONS):
                    self.files.append({"name": fn, "path": p, "size": os.path.getsize(p),
                                       "mtime": os.path.getmtime(p)})
        self.files.sort(key=lambda f: f["mtime"], reverse=True)
        self.quizzes = storage.load_quizzes()
        self._build_actions()

    # --------------------------------------------------------- importing
    def _open_file(self, path):
        try:
            self.result = quiz_io.import_file(path)
        except quiz_io.QuizImportError as e:
            self.result = None
            self.message = ("Couldn't import that file", str(e))
            self.view = "message"
        except Exception as e:      # a malformed file must never crash the app
            self.result = None
            self.message = ("Couldn't import that file", f"Unexpected problem: {e.__class__.__name__}")
            self.view = "message"
        else:
            self.view = "preview"
            self.warn_scroll.scroll_y = 0
        self._build_actions()

    def _do_import(self):
        names = quiz_io.save_import(self.result)
        qn = self.result.question_count
        self.message = ("Imported", f"{qn} question{'s' if qn != 1 else ''} saved as: " + ", ".join(names))
        self.result, self.view = None, "message"
        self._refresh()

    def _accept_drop(self, path):
        if not os.path.isfile(path) or not path.lower().endswith(quiz_io.SUPPORTED_EXTENSIONS):
            self.mode, self.view = "import", "message"
            self.message = ("Can't use that file", "Drop a .pdf, .xlsx or .json file.")
            self._build_actions()
            return
        d = storage.import_dir()
        os.makedirs(d, exist_ok=True)
        base, ext = os.path.splitext(os.path.basename(path))
        dest, n = os.path.join(d, base + ext), 2
        while os.path.exists(dest):
            dest = os.path.join(d, f"{base}_{n}{ext}")
            n += 1
        try:
            shutil.copy2(path, dest)
        except OSError:
            self.mode, self.view = "import", "message"
            self.message = ("Can't use that file", "It couldn't be copied into the import folder.")
            self._build_actions()
            return
        self.mode = "import"
        self._refresh()
        self._open_file(dest)

    # --------------------------------------------------------- exporting
    def _export(self, quiz, fmt):
        try:
            path = quiz_io.export_to_folder(quiz, fmt, storage.exports_dir())
            self.notice = f"Saved {os.path.basename(path)} to the exports folder (data/exports)."
        except Exception as e:
            self.notice = f"Export failed: {e.__class__.__name__}"

    # ---------------------------------------------------------- buttons
    def _build_actions(self):
        self.action_buttons = []
        pad, h = self._pad, self._h
        if self.mode == "import" and self.view == "preview":
            self.action_buttons = [
                Button((pad, h - 28 - 56, 220, 56), "CANCEL", lambda: self._back_to_list(), font_size=14),
                Button((pad + CONTENT_W - 300, h - 28 - 56, 300, 56), "IMPORT", self._do_import,
                       style="primary", font_size=15),
            ]
        elif self.mode == "import" and self.view == "message":
            self.action_buttons = [
                Button((pad, h - 28 - 56, 220, 56), "DONE", lambda: self._back_to_list(),
                       style="primary", font_size=14)]

    def _back_to_list(self):
        self.view, self.result = "list", None
        self._refresh()

    # ------------------------------------------------------------ events
    def _rows_rects(self, count):
        top = self.scroll.rect.top - self.scroll.scroll_y
        return [pygame.Rect(self.scroll.rect.left, top + i * (ROW_H + ROW_GAP), self.scroll.rect.width, ROW_H)
                for i in range(count)]

    @staticmethod
    def _export_rects(row):
        z = pygame.Rect(0, 0, 70, 36)
        z.midright = (row.right - 16, row.centery)
        j = pygame.Rect(0, 0, 70, 36)
        j.midright = (z.left - 8, row.centery)
        x = pygame.Rect(0, 0, 70, 36)
        x.midright = (j.left - 8, row.centery)
        return x, j, z

    def handle_event(self, event, app):
        if event.type == pygame.DROPFILE:
            self._accept_drop(event.file)
            return
        self.topbar.handle_event(event)
        for b in self.tab_buttons:
            b.handle_event(event)
        if self.mode == "import" and self.view == "list":
            self.choose_button.handle_event(event)
        for b in self.action_buttons:
            b.handle_event(event)
        mp = app.mouse_pos()
        if self.mode == "import" and self.view == "list":
            self.scroll.handle_event(event, mp)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.scroll.rect.collidepoint(event.pos):
                for f, r in zip(self.files, self._rows_rects(len(self.files))):
                    if r.collidepoint(event.pos):
                        self._open_file(f["path"])
                        return
        elif self.mode == "import" and self.view == "preview":
            self.warn_scroll.handle_event(event, mp)
        elif self.mode == "export":
            self.scroll.handle_event(event, mp)
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.scroll.rect.collidepoint(event.pos):
                for q, r in zip(self.quizzes, self._rows_rects(len(self.quizzes))):
                    xr, jr, zr = self._export_rects(r)
                    if xr.collidepoint(event.pos):
                        self._export(q, "xlsx")
                    elif jr.collidepoint(event.pos):
                        self._export(q, "json")
                    elif zr.collidepoint(event.pos):
                        self._export(q, "zip")

    def update(self, dt, app):
        self._decor.update(dt, app.surface.get_height())

    # -------------------------------------------------------------- draw
    def draw(self, surface, app):
        w, h = surface.get_size()
        pad = self._pad
        surface.fill(colors.PAPER)
        self._decor.draw(surface)
        self.topbar.draw(surface)
        for i, b in enumerate(self.tab_buttons):
            b.style = "primary" if (i == 0) == (self.mode == "import") else "outline"
            b.draw(surface)

        if self.mode == "import" and self.view == "list":
            self.choose_button.draw(surface)
        if self.mode == "export":
            self._draw_export(surface)
        elif self.view == "list":
            self._draw_import_list(surface)
        elif self.view == "preview":
            self._draw_preview(surface)
        else:
            self._draw_message(surface)
        for b in self.action_buttons:
            b.draw(surface)

    def _caption(self, surface, text, y=None):
        y = y if y is not None else self._tab_y + 40 + 16
        for i, line in enumerate(_wrap(text, fonts.mono(12), CONTENT_W)[:2]):
            surface.blit(fonts.mono(12).render(line, True, colors.MUTED), (self._pad, y + i * 18))

    def _row(self, surface, rect, title, sub):
        pygame.draw.rect(surface, colors.SURFACE, rect, border_radius=10)
        pygame.draw.rect(surface, colors.LINE, rect, width=2, border_radius=10)
        return rect

    def _draw_import_list(self, surface):
        if not self.notice:
            self._caption(surface, "Choose a .pdf, .xlsx, .json or .zip file, drag one onto this window, or tap one below.")
        else:
            surface.blit(fonts.mono(11, bold=True).render(self.notice, True, colors.ACCENT),
                         (self._pad, self._tab_y + 40 + 16))
        if not self.files:
            m = fonts.display(15, bold=True).render("No files in the import folder yet", True, colors.INK)
            surface.blit(m, m.get_rect(centerx=self._w // 2, top=self._list_top + 40))
        else:
            self.scroll.set_content_height(len(self.files) * (ROW_H + ROW_GAP) - ROW_GAP)
            surface.set_clip(self.scroll.rect)
            for f, r in zip(self.files, self._rows_rects(len(self.files))):
                if r.bottom < self.scroll.rect.top or r.top > self.scroll.rect.bottom:
                    continue
                self._row(surface, r, "", "")
                chev = fonts.display(18, bold=True).render(">", True, colors.MUTED)
                surface.blit(chev, chev.get_rect(midright=(r.right - 16, r.centery)))
                name = fonts.fit_display(f["name"], r.width - 80, start_size=15, min_size=11, bold=True, color=colors.INK)
                surface.blit(name, (r.left + 16, r.top + 12))
                kind = os.path.splitext(f["name"])[1][1:].upper()
                sub = fonts.mono(11).render(f"{kind}  ·  {_size_text(f['size'])}", True, colors.MUTED)
                surface.blit(sub, (r.left + 16, r.top + 12 + name.get_height() + 5))
            surface.set_clip(None)
            self.scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)
        self._draw_footer(surface)

    def _draw_footer(self, surface):
        if not self._upload_url:
            return
        box = pygame.Rect(self._pad, self._footer_top, CONTENT_W, _FOOTER_H)
        pygame.draw.rect(surface, colors.SURFACE, box, border_radius=12)
        pygame.draw.rect(surface, colors.LINE, box, width=2, border_radius=12)
        if self.qr_surface is not None:
            qr = pygame.transform.smoothscale(self.qr_surface, (_QR, _QR))
            surface.blit(qr, qr.get_rect(midright=(box.right - 18, box.centery)))
        x = box.left + 18
        surface.blit(fonts.mono(11, bold=True).render("UPLOAD OR DOWNLOAD FROM ANOTHER DEVICE", True, colors.MUTED),
                     (x, box.top + 16))
        surface.blit(fonts.mono(12).render("Same WiFi, any browser - scan or visit:", True, colors.MUTED),
                     (x, box.top + 38))
        url = fonts.fit_display(self._upload_url, box.width - 36 - _QR - 20, start_size=18, min_size=12,
                                bold=True, color=colors.ACCENT)
        surface.blit(url, (x, box.top + 60))

    def _draw_preview(self, surface):
        r, pad = self.result, self._pad
        top = self._list_top - 30
        names = ", ".join(q["name"] for q in r.quizzes)
        name = fonts.fit_display(names, CONTENT_W, start_size=24, min_size=14, bold=True, color=colors.INK)
        surface.blit(name, (pad, top))
        qn = r.question_count
        pics = f"  ·  {r.image_count} picture{'s' if r.image_count != 1 else ''}" if r.image_count else ""
        sub = f"{qn} question{'s' if qn != 1 else ''}{pics} ready to import  ·  from {r.source}"
        surface.blit(fonts.mono(13).render(sub, True, colors.MUTED), (pad, top + name.get_height() + 6))
        first = r.quizzes[0]["questions"][0]
        surface.blit(fonts.mono(11, bold=True).render("FIRST QUESTION", True, colors.MUTED), (pad, top + 70))
        ft = fonts.fit_display(first["text"], CONTENT_W, start_size=14, min_size=10, color=colors.INK)
        surface.blit(ft, (pad, top + 88))
        box = pygame.Rect(pad, top + 126, CONTENT_W, self._h - 28 - 56 - 16 - (top + 126))
        pygame.draw.rect(surface, colors.SURFACE, box, border_radius=10)
        pygame.draw.rect(surface, colors.LINE, box, width=2, border_radius=10)
        surface.blit(fonts.mono(11, bold=True).render(
            f"NOTES ({len(r.warnings)})" if r.warnings else "NO PROBLEMS FOUND", True, colors.MUTED),
            (box.left + 16, box.top + 12))
        self.warn_scroll.rect = pygame.Rect(box.left + 16, box.top + 36, box.width - 32, box.height - 48)
        font, lines = fonts.mono(12), []
        for wmsg in r.warnings:
            wrapped = _wrap(wmsg, font, self.warn_scroll.rect.width - 20)
            lines += [("•  " if i == 0 else "    ") + t for i, t in enumerate(wrapped)]
        lh = font.get_height() + 4
        self.warn_scroll.set_content_height(len(lines) * lh)
        surface.set_clip(self.warn_scroll.rect)
        y = self.warn_scroll.rect.top - self.warn_scroll.scroll_y
        for t in lines:
            surface.blit(font.render(t, True, colors.INK), (self.warn_scroll.rect.left, y))
            y += lh
        surface.set_clip(None)
        self.warn_scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)

    def _draw_message(self, surface):
        head, body = self.message
        y = self._list_top + 20
        surface.blit(fonts.display(22, bold=True).render(head, True, colors.INK), (self._pad, y))
        font = fonts.mono(13)
        for i, line in enumerate(_wrap(body, font, CONTENT_W)[:10]):
            surface.blit(font.render(line, True, colors.INK), (self._pad, y + 44 + i * 22))

    def _draw_export(self, surface):
        if not self.notice:
            self._caption(surface, "Save a quiz as .xlsx or .json (no pictures) or .zip (with pictures) into the exports folder, or download it below.")
        else:
            surface.blit(fonts.mono(11, bold=True).render(self.notice, True, colors.ACCENT),
                         (self._pad, self._tab_y + 40 + 16))
        if not self.quizzes:
            m = fonts.display(15, bold=True).render("No quizzes to export yet", True, colors.INK)
            surface.blit(m, m.get_rect(centerx=self._w // 2, top=self._list_top + 40))
        else:
            self.scroll.set_content_height(len(self.quizzes) * (ROW_H + ROW_GAP) - ROW_GAP)
            surface.set_clip(self.scroll.rect)
            for q, r in zip(self.quizzes, self._rows_rects(len(self.quizzes))):
                if r.bottom < self.scroll.rect.top or r.top > self.scroll.rect.bottom:
                    continue
                self._row(surface, r, "", "")
                xr, jr, zr = self._export_rects(r)
                for rect, label in ((xr, "XLSX"), (jr, "JSON"), (zr, "ZIP")):
                    pygame.draw.rect(surface, colors.ACCENT, rect, border_radius=18)
                    t = fonts.mono(11, bold=True).render(label, True, colors.WHITE)
                    surface.blit(t, t.get_rect(center=rect.center))
                name = fonts.fit_display(q.get("name", "Untitled Quiz"), xr.left - 20 - (r.left + 16),
                                         start_size=15, min_size=11, bold=True, color=colors.INK)
                surface.blit(name, (r.left + 16, r.top + 12))
                n = len(q.get("questions", []))
                surface.blit(fonts.mono(11).render(f"{n} question{'s' if n != 1 else ''}", True, colors.MUTED),
                             (r.left + 16, r.top + 12 + name.get_height() + 5))
            surface.set_clip(None)
            self.scroll.draw_scrollbar(surface, colors.LINE, colors.MUTED)
        self._draw_footer(surface)
