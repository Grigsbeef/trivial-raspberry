"""
Background music for the host display. Three tracks rotate at random
for regular questions (never the same one twice in a row); the last
FINAL_ROUNDS questions of a quiz that qualifies for double points get
their own two tracks, one each. Music plays only while a question is
on screen and fades out when the game moves on (App.goto stops it).

Audio is best-effort: if there's no sound device the game just runs
silent. The on/off switch is the "music" key in settings.json.
"""

import os
import random

import pygame

from . import storage
from .server import is_final_round

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "music")

QUESTION_TRACKS = ["question_1_bouncy.wav", "question_2_groove.wav", "question_3_sunny.wav"]
FINAL_TRACKS = ["final_1_showdown.wav", "final_2_last_call.wav"]  # 2nd-to-last, last

FADE_MS = 400

MENU_TRACK = "menu_theme.wav"
INTERIM_TRACK = "interim_results.wav"
FINAL_RESULTS_TRACK = "final_results.wav"

_last_question_track = None
_current = None     # which kind is playing: "menu" | "interim" | "question" | None


def _ready():
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        return True
    except pygame.error:
        return False


def pick_track(index, total):
    """File name of the track for question `index` (0-based) of `total`."""
    global _last_question_track
    if is_final_round(index, total):
        return FINAL_TRACKS[0] if index == total - 2 else FINAL_TRACKS[1]
    choices = [t for t in QUESTION_TRACKS if t != _last_question_track] or QUESTION_TRACKS
    track = random.choice(choices)
    _last_question_track = track
    return track


def _play(kind, filename):
    global _current
    settings = storage.load_settings()
    if not settings.get("music", True) or not _ready():
        _current = None
        return
    try:
        pygame.mixer.music.load(os.path.join(_DIR, filename))
        pygame.mixer.music.set_volume(settings.get("music_volume", 50) / 100)
        pygame.mixer.music.play(-1)
        _current = kind
    except (pygame.error, FileNotFoundError):
        _current = None


def play_for_question(index, total):
    stop(fade_ms=0)
    _play("question", pick_track(index, total))


def play_menu():
    """Menu theme; keeps playing unbroken as the host moves between menu screens."""
    try:
        if _current == "menu" and pygame.mixer.get_init() and pygame.mixer.music.get_busy():
            return
    except pygame.error:
        pass
    stop(fade_ms=0)
    _play("menu", MENU_TRACK)


def play_final_results():
    stop(fade_ms=0)
    _play("final_results", FINAL_RESULTS_TRACK)


def play_interim():
    stop(fade_ms=0)
    _play("interim", INTERIM_TRACK)


def set_volume(percent):
    """Set the music volume (0-100) right now."""
    try:
        if pygame.mixer.get_init():
            pygame.mixer.music.set_volume(max(0, min(100, percent)) / 100)
    except pygame.error:
        pass


def stop(fade_ms=FADE_MS):
    global _current
    _current = None
    try:
        if pygame.mixer.get_init() and pygame.mixer.music.get_busy():
            if fade_ms:
                pygame.mixer.music.fadeout(fade_ms)
            else:
                pygame.mixer.music.stop()
    except pygame.error:
        pass
