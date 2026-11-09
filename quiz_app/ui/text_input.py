"""
A clickable, typeable text field matching the wireframe's `.field`
boxes - click to focus, type to enter text, backspace to edit, with a
blinking cursor and placeholder text when empty. Used anywhere the
host needs to type something (quiz names, questions, answers, ...).
"""

import re

import pygame

from .. import colors, fonts

_CURSOR_BLINK_S = 0.5


def _get_clipboard():
    """Plain text from the system clipboard, or "" if unavailable. Tries
    pygame's clipboard support first, then tkinter (ships with Python on
    Windows and most Pi installs)."""
    try:
        if not pygame.scrap.get_init():
            pygame.scrap.init()
        getter = getattr(pygame.scrap, "get_text", None)
        if getter is not None:
            text = getter()
        else:
            raw = pygame.scrap.get(pygame.SCRAP_TEXT)
            text = raw.decode("utf-8", "ignore") if isinstance(raw, (bytes, bytearray)) else raw
        if text:
            return str(text)
    except Exception:
        pass
    try:
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        try:
            return root.clipboard_get()
        finally:
            root.destroy()
    except Exception:
        return ""


class TextInput:
    def __init__(self, rect, placeholder="", initial="", font_size=15, max_len=120):
        self.rect = pygame.Rect(rect)
        self.text = initial
        self.placeholder = placeholder
        self.font = fonts.display(font_size)
        self.max_len = max_len
        self.focused = False
        self._cursor_timer = 0.0
        self._cursor_visible = True

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.focused = self.rect.collidepoint(event.pos)
            if self.focused:
                self._cursor_visible = True
                self._cursor_timer = 0.0
        elif event.type == pygame.KEYDOWN and self.focused:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_TAB, pygame.K_ESCAPE):
                self.focused = False
            elif ((event.key == pygame.K_v and event.mod & pygame.KMOD_CTRL)
                  or (event.key == pygame.K_INSERT and event.mod & pygame.KMOD_SHIFT)):
                self._paste()
            elif event.unicode and event.unicode.isprintable():
                if self.max_len is None or len(self.text) < self.max_len:
                    self.text += event.unicode

    def _paste(self):
        """Insert clipboard text at the end: line breaks and tabs become
        spaces, anything unprintable is dropped, and it is cut to fit
        max_len."""
        text = _get_clipboard()
        cleaned = "".join(" " if c in "\r\n\t" else c for c in text if c.isprintable() or c in "\r\n\t")
        cleaned = re.sub(r" {2,}", " ", cleaned)
        if not self.text or self.text.endswith(" "):
            cleaned = cleaned.lstrip(" ")
        if self.max_len is not None:
            cleaned = cleaned[: max(0, self.max_len - len(self.text))]
        self.text += cleaned
        self._cursor_visible = True
        self._cursor_timer = 0.0

    def update(self, dt):
        if not self.focused:
            return
        self._cursor_timer += dt
        if self._cursor_timer >= _CURSOR_BLINK_S:
            self._cursor_timer = 0.0
            self._cursor_visible = not self._cursor_visible

    def draw(self, surface):
        border_color = colors.ACCENT if self.focused else colors.INK
        border_w = 3 if self.focused else 2
        pygame.draw.rect(surface, colors.SURFACE, self.rect, border_radius=8)
        pygame.draw.rect(surface, border_color, self.rect, width=border_w, border_radius=8)

        pad = 12
        clip_rect = self.rect.inflate(-2 * pad, -6)

        if self.text:
            text_surf = self.font.render(self.text, True, colors.INK)
        elif self.placeholder:
            text_surf = self.font.render(self.placeholder, True, colors.PLACEHOLDER)
        else:
            text_surf = None

        cursor_x = self.rect.left + pad
        if text_surf is not None:
            text_rect = text_surf.get_rect(midleft=(self.rect.left + pad, self.rect.centery))
            if text_rect.width > clip_rect.width:
                # keep the tail of the text visible (and the cursor with it)
                # while typing past the field's width.
                text_rect.right = clip_rect.right
            prev_clip = surface.get_clip()
            surface.set_clip(clip_rect)
            surface.blit(text_surf, text_rect)
            surface.set_clip(prev_clip)
            cursor_x = min(text_rect.right, clip_rect.right) + 2

        if self.focused and self._cursor_visible:
            pygame.draw.line(
                surface, colors.INK,
                (cursor_x, self.rect.top + 9), (cursor_x, self.rect.bottom - 9),
                2,
            )
