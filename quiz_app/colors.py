"""
Brand palette for Trivial Raspberry.

Mirrors the tokens used in the wireframe (wireframe.css) so the coded
screens stay visually consistent with the approved mockups, with the
blue placeholder accent swapped for GCU Purple.

Every screen reads these as `colors.INK`, `colors.MUTED`, etc. (never
`from ..colors import INK`), so apply_high_contrast() below can switch
the whole app's palette just by reassigning these module attributes -
no screen needs to know the setting exists.
"""

INK = (23, 23, 23)            # #171717 - text, borders
PAPER = (250, 249, 245)       # #FAF9F5 - screen background
SURFACE = (255, 255, 255)     # #FFFFFF - card/row/input backgrounds, elevated over PAPER
LINE = (199, 194, 180)        # #C7C2B4 - dividers, inactive borders
PLACEHOLDER = (218, 213, 198)  # #DAD5C6 - image/photo placeholder fill
MUTED = (138, 133, 116)       # #8A8574 - secondary/mono label text
WHITE = (255, 255, 255)       # always literal white - for text/icons drawn ON a
                              # colored fill (an accent pill, a result circle).
                              # Never touched by high-contrast mode: a dark fill
                              # still needs light text/icons on it either way, in
                              # both themes - it's not the "page background" role
                              # that SURFACE/PAPER are, so it never inverts.

# GCU brand accent (replaces the wireframe's blue placeholder accent)
ACCENT = (85, 43, 154)        # #552B9A - GCU Purple
ACCENT_DARK = (64, 22, 101)   # #401665 - GCU Deep Purple (hover)
ACCENT_SOFT = (230, 223, 240)  # #E6DFF0 - GCU Purple, ~15% tint

# Secondary brand colors, kept on hand for later screens
SUNRISE = (236, 107, 0)       # #EC6B00
NATIVE_TURQUOISE = (74, 146, 143)  # #4A928F
SUNSET_BLUE = (20, 109, 148)  # #146D94

# -- the values above, kept so high-contrast mode can be switched off --
_DEFAULT_INK = INK
_DEFAULT_PAPER = PAPER
_DEFAULT_SURFACE = SURFACE
_DEFAULT_LINE = LINE
_DEFAULT_MUTED = MUTED
_DEFAULT_PLACEHOLDER = PLACEHOLDER
_DEFAULT_ACCENT = ACCENT
_DEFAULT_ACCENT_DARK = ACCENT_DARK
_DEFAULT_ACCENT_SOFT = ACCENT_SOFT

# High-contrast accommodation: a genuine inverted black/white theme, not
# just a subtle re-tint - a change low-vision players can actually SEE
# at a glance is the whole point, and an earlier version of this that
# only darkened MUTED/LINE/PLACEHOLDER (while leaving the page background,
# titles, and buttons untouched) read as "nothing happened" in practice.
#
#   - PAPER flips to true black, INK to true white, so every screen's
#     background and every INK-colored title/border/icon swap at once.
#   - SURFACE (card/row/input backgrounds, which used to just be WHITE
#     and so would've stayed a white box floating on a black page) drops
#     to a dark elevated gray instead, with the same INK/LINE borders
#     already drawn around those boxes making them read clearly as
#     panels rather than disappearing into the black background.
#   - MUTED/LINE/PLACEHOLDER become light grays - the brand tones
#     measured only ~3.5:1 and ~1.7:1 against the cream background
#     (WCAG 2.1 needs 4.5:1 for small text, 3:1 for UI borders), so
#     captions and dividers were already hard to read even before
#     considering the inversion.
#   - ACCENT (and its hover/tint variants) brightens: the brand purple
#     measured only ~2.2:1 against pure black, so buttons/pills/badges
#     would have nearly vanished into the new background otherwise.
_HIGH_CONTRAST_INK = (255, 255, 255)
_HIGH_CONTRAST_PAPER = (0, 0, 0)
_HIGH_CONTRAST_SURFACE = (40, 40, 40)
_HIGH_CONTRAST_LINE = (235, 235, 235)
_HIGH_CONTRAST_MUTED = (200, 200, 200)
_HIGH_CONTRAST_PLACEHOLDER = (95, 95, 95)
_HIGH_CONTRAST_ACCENT = (150, 90, 220)
_HIGH_CONTRAST_ACCENT_DARK = (182, 132, 235)
_HIGH_CONTRAST_ACCENT_SOFT = (46, 36, 61)


def apply_high_contrast(enabled):
    """Switch the whole app between the normal brand palette and a true
    black/white high-contrast theme. Safe to call at startup and again
    every time the setting changes - every screen reads colors.INK/
    .PAPER/etc. fresh on each draw (or rebuilds its widgets in
    on_enter), so this takes effect immediately; no screen needs to be
    told the setting exists."""
    global INK, PAPER, SURFACE, LINE, MUTED, PLACEHOLDER, ACCENT, ACCENT_DARK, ACCENT_SOFT
    if enabled:
        INK, PAPER, SURFACE = _HIGH_CONTRAST_INK, _HIGH_CONTRAST_PAPER, _HIGH_CONTRAST_SURFACE
        LINE, MUTED, PLACEHOLDER = _HIGH_CONTRAST_LINE, _HIGH_CONTRAST_MUTED, _HIGH_CONTRAST_PLACEHOLDER
        ACCENT, ACCENT_DARK, ACCENT_SOFT = (
            _HIGH_CONTRAST_ACCENT,
            _HIGH_CONTRAST_ACCENT_DARK,
            _HIGH_CONTRAST_ACCENT_SOFT,
        )
    else:
        INK, PAPER, SURFACE = _DEFAULT_INK, _DEFAULT_PAPER, _DEFAULT_SURFACE
        LINE, MUTED, PLACEHOLDER = _DEFAULT_LINE, _DEFAULT_MUTED, _DEFAULT_PLACEHOLDER
        ACCENT, ACCENT_DARK, ACCENT_SOFT = _DEFAULT_ACCENT, _DEFAULT_ACCENT_DARK, _DEFAULT_ACCENT_SOFT
