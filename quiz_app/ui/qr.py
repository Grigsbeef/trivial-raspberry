"""
Shared "render a URL as a scannable QR code" helper - used by the
Lobby screen (so players can scan to join a game) and the Past
Results screen (so the host can scan to grab saved result CSVs on
another device). Degrades gracefully to None if the optional
`qrcode`/Pillow dependency is ever missing - callers fall back to
showing the URL as plain text instead, same as before this was pulled
out into its own module.
"""

import pygame

try:
    import qrcode
except ImportError:  # pragma: no cover - degrade gracefully if missing
    qrcode = None


def make_qr_surface(url, box_size=6, border=2):
    if qrcode is None:
        return None
    try:
        img = qrcode.make(url, box_size=box_size, border=border).convert("RGB")
        return pygame.image.fromstring(img.tobytes(), img.size, "RGB")
    except Exception:
        # e.g. Pillow missing, or any other backend hiccup - the caller
        # still has the plain URL text to fall back on.
        return None
