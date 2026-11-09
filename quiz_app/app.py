"""
The App shell: owns the pygame window and the main loop, and switches
between named screens. Each new screen we build gets registered here
(see main.py) so the buttons on earlier screens have somewhere real
to navigate to.

The host device runs full screen by default. Every screen draws onto a
fixed 1280x720 "logical" surface - `self.surface` below - and the App
scales that logical surface up to fill whatever the real display's
actual resolution turns out to be, centered with letterbox bars if the
aspect ratio doesn't match (the same approach plenty of fixed-layout
games use to support arbitrary monitor/TV/Pi-touchscreen sizes without
every screen having to be fully responsive). 1280x720 is a 16:9 shape
that matches most real displays closely enough that those bars are
rarely even visible in practice - see WIDTH/HEIGHT below. Mouse
positions are translated from real screen pixels back into logical
coordinates in _to_logical_pos() before any screen or widget ever sees
them, so nothing downstream needs to know this translation exists.
"""

import pygame

from . import colors, music

GAME_NAME = "Trivial Raspberry"

# A 16:9 landscape canvas - matches a laptop, TV, or Pi touchscreen's
# actual shape closely enough that there's normally no letterboxing at
# all once this is scaled to fill a real display (see _update_scale
# below); the narrow 360x740 portrait canvas this used to be is what
# caused the black pillarboxing on the sides of a real widescreen
# display. Every screen was rebuilt for this wider shape.
WIDTH, HEIGHT = 1280, 720
FPS = 60

# Events carrying a .pos that needs translating from real display pixels
# into the fixed logical surface's coordinate space before a screen or
# widget sees them (every rect.collidepoint() check in this codebase is
# written against logical coordinates).
_MOUSE_POS_EVENTS = (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION)


class App:
    def __init__(self, title=GAME_NAME, fullscreen=True):
        pygame.init()

        # The real OS window/screen - whatever resolution that turns out
        # to be. (0, 0) with FULLSCREEN tells SDL to use the current
        # display mode, so this works unchanged on a Windows laptop, a
        # Raspberry Pi touchscreen, or anything else. `fullscreen=False`
        # is there for local debugging (a resizable window instead) -
        # main.py doesn't need it, the default is what ships.
        if fullscreen:
            self._display = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self._display = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
        pygame.display.set_caption(title)

        # What every screen actually draws on - fixed size regardless of
        # the real display, so no screen's layout math needs to change.
        self.surface = pygame.Surface((WIDTH, HEIGHT))
        self._scale = 1.0
        self._offset = (0, 0)
        self._scaled_size = (WIDTH, HEIGHT)
        self._update_scale()

        self.clock = pygame.time.Clock()
        self.running = False

        self._screens = {}
        self.current_name = None
        self.current_screen = None

    def _update_scale(self):
        """Recompute how the fixed logical surface maps onto the real
        display: the largest integer-free scale that fits the logical
        1280x720 surface inside the real display without distorting its
        aspect ratio, plus the centering offset for whatever's left
        over as letterbox bars. Called at startup and again on
        VIDEORESIZE (only reachable in windowed/fullscreen=False mode -
        a true fullscreen display doesn't resize mid-run, but this
        keeps that path correct too)."""
        dw, dh = self._display.get_size()
        self._scale = max(0.01, min(dw / WIDTH, dh / HEIGHT))
        scaled_w, scaled_h = round(WIDTH * self._scale), round(HEIGHT * self._scale)
        self._scaled_size = (scaled_w, scaled_h)
        self._offset = ((dw - scaled_w) // 2, (dh - scaled_h) // 2)

    def _to_logical_pos(self, pos):
        """Translate a real-display pixel position into a position on
        the fixed 1280x720 logical surface that every screen's hit-
        testing is written against."""
        ox, oy = self._offset
        return ((pos[0] - ox) / self._scale, (pos[1] - oy) / self._scale)

    def mouse_pos(self):
        """The current mouse position in logical coordinates - for code
        that needs "where's the mouse right now" outside of a
        positional mouse event (e.g. ScrollArea only scrolling on a
        keypress if the mouse already happens to be over it)."""
        return self._to_logical_pos(pygame.mouse.get_pos())

    def register(self, name, screen):
        """Register a screen instance under a name so other screens
        (and buttons) can navigate to it with app.goto(name)."""
        self._screens[name] = screen

    # Screens that belong to a hosted game; the player-connection server
    # must stay up through them and only them.
    GAME_FLOW_SCREENS = ("lobby", "gameplay", "interim_results", "final_results")

    def shutdown_game_server(self):
        """Stop the live GameServer (if any) and forget it, freeing its
        port so the next hosted game's phones reach the NEW server."""
        server = getattr(self, "game_server", None)
        self.game_server = None
        if server is not None:
            try:
                server.stop()
            except Exception:
                pass

    def goto(self, name):
        screen = self._screens.get(name)
        if screen is None:
            raise KeyError(f"No screen registered under {name!r}")
        if name not in self.GAME_FLOW_SCREENS and getattr(self, "game_server", None) is not None:
            self.shutdown_game_server()     # left the game: don't leave its server running
        if name == "interim_results":
            music.play_interim()
        elif name == "final_results":
            music.play_final_results()
        elif name != "gameplay":    # gameplay starts its own track in on_enter
            music.play_menu()
        self.current_name = name
        self.current_screen = screen
        screen.on_enter(self)

    def run(self, start_screen_name):
        self.goto(start_screen_name)
        self.running = True

        while self.running:
            dt = self.clock.tick(FPS) / 1000.0

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self.running = False
                elif event.type == pygame.VIDEORESIZE:
                    self._update_scale()
                elif (
                    event.type == pygame.KEYDOWN
                    and event.key == pygame.K_F5
                    and "final_results" in self._screens
                ):
                    # TEMPORARY: jump straight to the final results screen
                    # (with sample data) to preview it. Remove once the real
                    # gameplay screen exists and reaches it on its own after
                    # the last question.
                    self.goto("final_results")
                else:
                    if event.type in _MOUSE_POS_EVENTS:
                        event.pos = self._to_logical_pos(event.pos)
                    self.current_screen.handle_event(event, self)

            self.current_screen.update(dt, self)

            self.surface.fill(colors.PAPER)
            self.current_screen.draw(self.surface, self)

            # 1280x720 matches most real displays closely enough that this
            # fill is rarely even visible - it's a thin safety margin for
            # a display with a slightly different shape (21:9 ultrawide, a
            # 4:3 projector, etc.), and uses the app's own background
            # instead of plain black so any sliver that does show up reads
            # as part of the page rather than a letterboxing artifact.
            self._display.fill(colors.PAPER)
            scaled = pygame.transform.smoothscale(self.surface, self._scaled_size)
            self._display.blit(scaled, self._offset)
            pygame.display.flip()

        pygame.quit()
