"""
The Settings screen (AdminSettings.dc.html): host-device ADA
accommodations - text size and a high-contrast/colorblind-safe theme.
Saved to disk (quiz_app/data/settings.json) so they stick between runs.

Both actually change the app the moment you hit SAVE CHANGES (see
colors.apply_high_contrast / fonts.set_text_scale, also applied once
at startup from whatever was last saved - see main.py).
"""

from .. import colors, fonts, music, storage
from ..ui.button import Button
from ..ui.segmented import SegmentedControl
from ..ui.slider import Slider
from ..ui.toggle import Toggle
from ..ui.topbar import TopBar
from .base import Screen

_SIZE_KEYS = ["small", "medium", "large"]
_SIZE_FONTS = [16, 20, 24]
CONTENT_W = 640


class SettingsScreen(Screen):
    def __init__(self, back_to="start"):
        self.back_to = back_to
        self.topbar = TopBar("Settings")
        self.settings = dict(storage.DEFAULT_SETTINGS)
        self.size_control = None
        self.contrast_toggle = None
        self.music_toggle = None
        self.volume_slider = None
        self.online_toggle = None
        self.save_button = None

    def on_enter(self, app):
        self.settings = storage.load_settings()
        self.topbar.on_back = lambda: app.goto(self.back_to)

        w, h = app.surface.get_size()
        pad = (w - CONTENT_W) // 2
        self.topbar.pad = pad

        y = TopBar.HEIGHT + 36
        self._section_label_y = y
        y += 36

        self._size_label_y = y
        y += 24
        seg_h = 52
        self.size_control = SegmentedControl(
            (pad, y, CONTENT_W, seg_h),
            ["A", "A", "A"],
            selected_index=_SIZE_KEYS.index(self.settings["text_size"]),
            on_change=lambda i: self.settings.__setitem__("text_size", _SIZE_KEYS[i]),
            font_sizes=_SIZE_FONTS,
        )
        y += seg_h + 40

        toggle_w, toggle_h = 44, 24
        label_max_w = CONTENT_W - toggle_w - 16

        self._contrast_label_max_w = label_max_w
        self._contrast_row_y = y
        self.contrast_toggle = Toggle(
            (pad + CONTENT_W - toggle_w, y - 2, toggle_w, toggle_h),
            value=self.settings["high_contrast"],
            on_change=lambda v: self.settings.__setitem__("high_contrast", v),
        )

        self._music_row_y = y + 48
        self.music_toggle = Toggle(
            (pad + CONTENT_W - toggle_w, self._music_row_y - 2, toggle_w, toggle_h),
            value=self.settings.get("music", True),
            on_change=lambda v: self.settings.__setitem__("music", v),
        )

        self._volume_row_y = y + 96
        slider_w = 300
        self.volume_slider = Slider(
            (pad + CONTENT_W - 60 - slider_w, self._volume_row_y - 8, slider_w, 28),
            value=self.settings.get("music_volume", 50),
            on_change=self._on_volume,
        )

        self._online_row_y = y + 144
        self.online_toggle = Toggle(
            (pad + CONTENT_W - toggle_w, self._online_row_y - 2, toggle_w, toggle_h),
            value=self.settings.get("online_play", True),
            on_change=lambda v: self.settings.__setitem__("online_play", v),
        )

        btn_h = 60
        self.save_button = Button(
            (pad, h - 32 - btn_h, CONTENT_W, btn_h),
            "SAVE CHANGES",
            on_click=lambda: self._save(app),
            style="primary",
        )

    def _on_volume(self, v):
        self.settings["music_volume"] = v
        music.set_volume(v)     # live preview if music happens to be playing

    def _save(self, app):
        storage.save_settings(self.settings)
        # Applied immediately (not just on the app's next launch): every
        # screen reads colors.* fresh each draw, and reads fonts.* fresh
        # or rebuilds its widgets in on_enter, so this takes effect the
        # moment we navigate away below.
        colors.apply_high_contrast(self.settings["high_contrast"])
        fonts.set_text_scale(self.settings["text_size"])
        app.goto(self.back_to)

    def handle_event(self, event, app):
        self.topbar.handle_event(event)
        self.size_control.handle_event(event)
        self.contrast_toggle.handle_event(event)
        self.music_toggle.handle_event(event)
        self.volume_slider.handle_event(event)
        self.online_toggle.handle_event(event)
        self.save_button.handle_event(event)

    def update(self, dt, app):
        pass

    def draw(self, surface, app):
        w, h = surface.get_size()
        surface.fill(colors.PAPER)
        self.topbar.draw(surface)
        pad = self.topbar.pad

        section = fonts.mono(12).render("ADA ACCOMMODATIONS", True, colors.MUTED)
        surface.blit(section, (pad, self._section_label_y))

        size_label = fonts.mono(11, bold=True).render("TEXT SIZE", True, colors.MUTED)
        surface.blit(size_label, (pad, self._size_label_y))
        self.size_control.draw(surface)

        contrast_label = fonts.fit_display(
            "High-Contrast Theme", self._contrast_label_max_w, start_size=15, min_size=11, color=colors.INK,
        )
        surface.blit(contrast_label, contrast_label.get_rect(left=pad, centery=self._contrast_row_y + 10))
        self.contrast_toggle.draw(surface)

        music_label = fonts.fit_display("Game Music", self._contrast_label_max_w, start_size=15, min_size=11, color=colors.INK)
        surface.blit(music_label, music_label.get_rect(left=pad, centery=self._music_row_y + 10))
        self.music_toggle.draw(surface)

        vol_label = fonts.fit_display("Music Volume", self._contrast_label_max_w, start_size=15, min_size=11, color=colors.INK)
        surface.blit(vol_label, vol_label.get_rect(left=pad, centery=self._volume_row_y + 6))
        self.volume_slider.draw(surface)
        vol_val = fonts.mono(13, bold=True).render(str(self.volume_slider.value), True, colors.INK)
        surface.blit(vol_val, vol_val.get_rect(right=pad + CONTENT_W, centery=self._volume_row_y + 6))

        online_label = fonts.fit_display("Online Play", self._contrast_label_max_w, start_size=15, min_size=11, color=colors.INK)
        surface.blit(online_label, online_label.get_rect(left=pad, centery=self._online_row_y + 10))
        self.online_toggle.draw(surface)
        hint = fonts.fit_display("Players join from any network. Needs internet + cloudflared. Off = same Wi-Fi only.",
                                 CONTENT_W, start_size=12, min_size=9, color=colors.MUTED)
        surface.blit(hint, hint.get_rect(left=pad, top=self._online_row_y + 30))

        self.save_button.draw(surface)
