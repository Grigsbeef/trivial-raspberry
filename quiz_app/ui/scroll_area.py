"""
A generic vertical scroll viewport: tracks a scroll offset clamped to
its content height, and handles mouse wheel, click-drag, and keyboard
input. The screen using it is responsible for clipping to its rect
and drawing its own rows offset by `scroll_y` - this class only owns
the scroll math and the scrollbar indicator, so it can be reused
anywhere we need a scrollable list (leaderboards, question lists,
player rosters, ...).
"""

import pygame


class ScrollArea:
    WHEEL_STEP = 44
    KEY_STEP = 44

    def __init__(self, rect):
        self.rect = pygame.Rect(rect)
        self.scroll_y = 0
        self.content_height = 0
        self._dragging = False
        self._drag_start_mouse_y = 0
        self._drag_start_scroll = 0

    def set_content_height(self, height):
        self.content_height = max(0, height)
        self._clamp()

    def max_scroll(self):
        return max(0, self.content_height - self.rect.height)

    def _clamp(self):
        self.scroll_y = max(0, min(self.scroll_y, self.max_scroll()))

    def handle_event(self, event, mouse_pos=None):
        """mouse_pos: the current mouse position in whatever coordinate
        space `self.rect` is in (pass app.mouse_pos() - the app may be
        scaling a fixed logical surface onto a different-sized real
        display, which plain pygame.mouse.get_pos() wouldn't know
        about). Defaults to pygame.mouse.get_pos() for callers that
        don't need that translation (e.g. a 1:1 windowed test)."""
        mp = mouse_pos if mouse_pos is not None else pygame.mouse.get_pos()

        if event.type == pygame.MOUSEWHEEL:
            if self.rect.collidepoint(mp):
                self.scroll_y -= event.y * self.WHEEL_STEP
                self._clamp()

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self._dragging = True
                self._drag_start_mouse_y = event.pos[1]
                self._drag_start_scroll = self.scroll_y

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self._dragging = False

        elif event.type == pygame.MOUSEMOTION and self._dragging:
            delta = event.pos[1] - self._drag_start_mouse_y
            self.scroll_y = self._drag_start_scroll - delta
            self._clamp()

        elif event.type == pygame.KEYDOWN and self.rect.collidepoint(mp):
            if event.key == pygame.K_DOWN:
                self.scroll_y += self.KEY_STEP
            elif event.key == pygame.K_UP:
                self.scroll_y -= self.KEY_STEP
            elif event.key == pygame.K_PAGEDOWN:
                self.scroll_y += self.rect.height
            elif event.key == pygame.K_PAGEUP:
                self.scroll_y -= self.rect.height
            elif event.key == pygame.K_HOME:
                self.scroll_y = 0
            elif event.key == pygame.K_END:
                self.scroll_y = self.max_scroll()
            else:
                return
            self._clamp()

    def draw_scrollbar(self, surface, track_color, thumb_color, width=4):
        if self.max_scroll() <= 0:
            return

        track_x = self.rect.right - width - 2
        pygame.draw.rect(
            surface, track_color,
            (track_x, self.rect.top, width, self.rect.height),
            border_radius=width // 2,
        )

        visible_ratio = self.rect.height / self.content_height
        thumb_h = max(28, int(self.rect.height * visible_ratio))
        travel = self.rect.height - thumb_h
        thumb_y = self.rect.top + int(travel * (self.scroll_y / self.max_scroll()))
        pygame.draw.rect(
            surface, thumb_color,
            (track_x, thumb_y, width, thumb_h),
            border_radius=width // 2,
        )
