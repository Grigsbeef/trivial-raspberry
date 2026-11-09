"""
Base class every screen (start screen, settings, create, host/join,
gameplay, results, ...) will implement. Keeping this contract small
now makes it easy to drop in each new screen as we build it.
"""


class Screen:
    def on_enter(self, app):
        """Called once, right after the app switches to this screen."""
        pass

    def handle_event(self, event, app):
        """Called once per pygame event."""
        pass

    def update(self, dt, app):
        """Called once per frame, dt in seconds."""
        pass

    def draw(self, surface, app):
        """Called once per frame. Draw the whole screen into `surface`."""
        raise NotImplementedError
