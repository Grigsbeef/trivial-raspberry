"""
The player-connection server: a small FastAPI app, run in a background
thread via uvicorn, that lets players join a hosted game from their
own phone's browser - no app install, per the "players join from their
browsers" requirement.

Scope for now: same-WiFi (LAN) play only. The join link/QR code point
at the host machine's local IP address, so every player device needs
to be on the same network as the host. Playing over the open internet
(e.g. via a tunneling service like ngrok) is a planned follow-up, not
built yet - see the docstring in quiz_app/screens/lobby_screen.py.

One GameServer is created per hosted game (see HostScreen._host). It
owns:
  - the room code (currently cosmetic - one game per running server,
    so there's nothing to route between yet, but it's what's shown on
    screen and typed/scanned by players)
  - the live player list (name, chosen avatar, live websocket), guarded
    by a lock since it's written from the server's asyncio thread and
    read from the Pygame thread
  - the full player-facing single-page app (join -> avatar picker ->
    lobby -> question -> locked-in -> correct/wrong -> game over),
    served as one self-contained page (PLAYER_PAGE_TEMPLATE below) that
    swaps which section is visible as messages arrive over its one
    websocket connection
  - the game state needed to score answers: which question is live,
    when it started, who answered what and when, running per-player
    scores and correct-answer counts

Scoring: speed-based, same idea as Kahoot - a correct answer is worth
500-1000 points depending on how much of the time limit was left when
it was submitted; a wrong or missing answer is worth 0 and breaks the
player's streak. Streak bonus: from 3 correct answers in a row a
correct answer also earns +100, growing by 50 for each further answer
in the streak (4 -> +150, 5 -> +200, 6 -> +250) until it stops growing
at +300 for a streak of 7 or more (see streak_bonus()). Comeback
bonus: a correct answer right after 3 wrong/missed answers in a row
earns +50, after 4 it earns +100, after 5 or more +150 (see
comeback_bonus()). Dethroned: if the player in first place (a clear
first, not a tie) is on a win streak of 4+ and misses a question, the
points they would have earned (speed points + streak bonus) are split
evenly among every player on a 3+ question losing streak who got that
question right. Underdog: a correct answer from a player in the bottom
third of the standings (as they stood before the question) earns +10%
of its speed points (see underdog_players()). Final rounds: the last 2
questions of a quiz of 3+ questions pay double - everything a player
earns on them, bonuses included (see is_final_round()).

The Pygame-side screens (gameplay_screen.py, interim_results_screen.py)
drive this via three calls: start_question() when a question appears,
finish_question() when the host moves on (revealing correct/wrong to
everyone and updating scores), and finish_game() once the last
question's results have been shown. Those calls happen on the Pygame
thread, but the actual sends have to run on the server's own asyncio
event loop (captured at startup into self._loop), so they're handed
off with asyncio.run_coroutine_threadsafe rather than awaited directly.
"""

import asyncio
import json
import os
import unicodedata
import html as _html
import secrets
import socket
import threading
import time
import uuid

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse, Response

from .name_filter import is_name_blocked
from .tunnel import Tunnel
from .avatars import AVATAR_COUNT, AVATAR_NAMES, SHEET_COLS, SHEET_ROWS, avatar_path, sheet_path

PORT = 8765

STREAK_MIN = 3          # correct answers in a row before a bonus starts
STREAK_BASE_BONUS = 100  # bonus at STREAK_MIN
STREAK_STEP = 50         # extra bonus per additional answer in the streak
STREAK_CAP = 7           # the bonus stops growing at this streak length


MAX_NAME_LEN = 20


def clean_player_name(raw):
    """Make a player-supplied name safe to show and store: must be a str,
    NFC-normalised, with control / format / unassigned / surrogate / private-use
    characters removed (keeps the zero-width joiner so emoji sequences
    survive), whitespace collapsed, runs of combining marks capped at 2
    (no "zalgo" towers), and cut to MAX_NAME_LEN characters. Returns ""
    when nothing visible is left (the caller substitutes "Player")."""
    if not isinstance(raw, str):
        return ""
    out = []
    marks = 0
    for ch in unicodedata.normalize("NFC", raw):
        cat = unicodedata.category(ch)
        if ch == "\u200d":
            out.append(ch)
            continue
        if cat in ("Cc", "Cf", "Cs", "Co", "Cn"):
            if ch in "\t\r\n":
                out.append(" ")
            continue
        if cat in ("Zs", "Zl", "Zp"):
            out.append(" ")
            marks = 0
            continue
        if cat in ("Mn", "Me"):
            marks += 1
            if marks > 2:
                continue
        else:
            marks = 0
        out.append(ch)
    text = " ".join("".join(out).split())
    text = text[:MAX_NAME_LEN].strip()
    if not any(unicodedata.category(c)[0] in "LNPS" for c in text):
        return ""
    return text


def streak_bonus(streak):
    """Bonus points for a correct answer that brings a player's streak
    to `streak` in a row: 0 below 3, then 100, 150, 200, 250, 300, and
    300 for every answer after the 7th while the streak lasts."""
    if streak < STREAK_MIN:
        return 0
    return STREAK_BASE_BONUS + STREAK_STEP * (min(streak, STREAK_CAP) - STREAK_MIN)


DETHRONE_MIN_STREAK = 4  # leader's win streak needed to be dethroned
DETHRONE_MIN_MISSES = 3  # losing streak needed to share the dethroned pot

UNDERDOG_PCT = 0.10      # of speed points, for players in the bottom third
FINAL_ROUNDS = 2         # the last N questions are worth double...
FINAL_MIN_QUESTIONS = 3  # ...in quizzes with at least this many
FINAL_MULTIPLIER = 2
COMEBACK_MIN = 3    # wrong/missed answers in a row before a comeback bonus
COMEBACK_STEP = 50  # bonus at 3 misses, +50 more per extra miss
COMEBACK_CAP = 5    # the bonus stops growing at this many misses


def underdog_players(scores):
    """Ids in the bottom third of the standings. `scores` maps player id
    -> score before the question. Uses competition ranking (rank = 1 +
    number of players with a strictly higher score), so ties never push
    anyone into the bottom third by accident: when everyone is level,
    nobody is an underdog. Quizzes with fewer than 3 players have none."""
    n = len(scores)
    k = n // 3
    if k == 0:
        return set()
    return {pid for pid, sc in scores.items()
            if 1 + sum(1 for other in scores.values() if other > sc) > n - k}


def is_final_round(index, total_questions):
    """True for the last FINAL_ROUNDS questions of a quiz that has at
    least FINAL_MIN_QUESTIONS questions (and a known length)."""
    if not total_questions or total_questions < FINAL_MIN_QUESTIONS:
        return False
    return index >= total_questions - FINAL_ROUNDS


def comeback_bonus(misses):
    """Bonus points for a correct answer that ends a run of `misses`
    wrong or unanswered questions in a row: 0 below 3, then 50 (3),
    100 (4) and 150 (5 or more)."""
    if misses < COMEBACK_MIN:
        return 0
    return COMEBACK_STEP * (min(misses, COMEBACK_CAP) - COMEBACK_MIN + 1)


_PLAYER_PAGE_TEMPLATE = r"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>__QUIZ_NAME__</title>
<style>
  :root {
    --ink: #171717; --paper: #FAF9F5; --line: #C7C2B4; --ph: #DAD5C6; --muted: #8A8574;
    --accent: #552B9A;
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { height: 100%; margin: 0; }
  body {
    background: var(--paper); color: var(--ink);
    font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
  }
  body.contrast { --paper: #000000; --ink: #ffffff; --line: #ffffff; --ph: #333333; --muted: #dddddd; }
  body.text-large { font-size: 19px; }
  body.text-small { font-size: 14px; }
  .screen { min-height: 100vh; max-width: 480px; margin: 0 auto; display: flex; flex-direction: column; padding: 20px; }
  .hidden { display: none !important; }
  .conn-banner { position: fixed; top: 0; left: 0; right: 0; z-index: 10; background: var(--ink); color: var(--paper); text-align: center; font-weight: 700; font-size: 14px; padding: 10px 12px; }
  .topbar { display: flex; align-items: center; gap: 12px; padding-bottom: 16px; border-bottom: 2px solid var(--ink); margin-bottom: 22px; }
  .topbar .title { flex: 1; font-weight: 700; font-size: 19px; }
  .icon-btn { width: 26px; height: 26px; display: flex; align-items: center; justify-content: center; background: none; border: none; padding: 0; cursor: pointer; color: var(--ink); }
  .icon-btn svg { width: 100%; height: 100%; }
  .grow { flex: 1; }
  .center { text-align: center; }
  .label { font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); display: block; margin-bottom: 8px; font-weight: 600; }
  .field-group { margin-bottom: 18px; }
  input.field {
    width: 100%; border: 2px solid var(--ink); border-radius: 8px; padding: 14px;
    font-size: 16px; font-family: inherit; background: #fff; color: var(--ink);
  }
  .btn {
    border: 2px solid var(--ink); border-radius: 10px; padding: 16px; text-align: center;
    font-weight: 700; font-size: 16px; background: #fff; color: var(--ink); cursor: pointer;
    display: flex; align-items: center; justify-content: center; gap: 8px; user-select: none;
  }
  .btn:active { transform: scale(0.98); }
  .btn-primary { background: var(--accent); color: #fff; border-color: var(--accent); }
  .btn.disabled { opacity: 0.5; pointer-events: none; }
  .avatar-circle { border-radius: 50%; border: 2px solid var(--ink); flex-shrink: 0; }
  .avatar-pic { background-repeat: no-repeat; image-rendering: pixelated; }
  #view-avatar { height: 100vh; height: 100dvh; min-height: 0; }
  .avatar-grid {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px;
    position: relative; flex: 1 1 auto; min-height: 0; overflow-y: auto; padding: 8px 9px 10px; margin-bottom: 16px;
    -webkit-overflow-scrolling: touch;
  }
  .avatar-option {
    width: 100%; aspect-ratio: 1; border-radius: 50%; padding: 0; background: none; cursor: pointer;
    border: 3px solid transparent; display: block;
  }
  .avatar-option .avatar-sprite { width: 100%; height: 100%; display: block; border-radius: 50%; }
  .avatar-option:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; }
  .avatar-option.selected { border-color: var(--accent); box-shadow: 0 0 0 3px #fff, 0 0 0 6px var(--accent); }
  .avatar-name { text-align: center; font-weight: 700; font-size: 15px; min-height: 22px; margin-bottom: 12px; }
  .pill { border: 2px solid var(--ink); border-radius: 999px; padding: 8px 14px; font-weight: 700; font-size: 13px; }
  .pill.accent { background: var(--accent); color: #fff; border-color: var(--accent); }
  .spread { display: flex; align-items: center; justify-content: space-between; margin-bottom: 20px; }
  .choice-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .choice-box {
    border: 2px solid var(--ink); border-radius: 14px; background: #fff; aspect-ratio: 1;
    display: flex; align-items: center; justify-content: center; cursor: pointer; color: var(--ink);
  }
  .choice-box svg { width: 38%; height: 38%; }
  .choice-box.selected { background: var(--accent); border-color: var(--accent); color: #fff; }
  .choice-box.disabled { pointer-events: none; }
  .result-icon { width: 80px; height: 80px; border-radius: 50%; display: flex; align-items: center; justify-content: center; margin: 0 auto 18px; }
  .result-icon svg { width: 40%; height: 40%; }
  .result-title { font-weight: 700; font-size: 20px; text-align: center; margin-bottom: 10px; }
  .result-streak { white-space: pre-line; line-height: 1.6; text-align: center; margin-top: 10px; font-size: 14px; font-weight: 700; color: var(--accent); }
  body.contrast .result-streak { color: var(--ink); }
  .result-score { text-align: center; color: var(--muted); font-size: 13px; font-weight: 600; letter-spacing: 0.04em; }
  .toggle { width: 44px; height: 24px; border: 2px solid var(--ink); border-radius: 999px; position: relative; background: #fff; cursor: pointer; flex-shrink: 0; }
  .toggle .knob { width: 16px; height: 16px; border-radius: 50%; background: var(--ink); position: absolute; top: 2px; left: 2px; transition: left .15s; }
  .toggle.on { background: var(--accent); border-color: var(--accent); }
  .toggle.on .knob { left: 22px; background: #fff; }
  .settings-row { display: flex; align-items: center; justify-content: space-between; padding: 14px 0; border-bottom: 1px solid var(--line); }
  .size-row { display: flex; gap: 10px; margin-bottom: 22px; }
  .size-btn { flex: 1; border: 2px solid var(--ink); border-radius: 10px; padding: 12px; text-align: center; font-weight: 700; cursor: pointer; background: #fff; color: var(--ink); }
  .size-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
  .status-text { text-align: center; color: var(--muted); font-size: 13px; margin-top: 12px; min-height: 18px; }
  .rank-number { font-size: 44px; font-weight: 700; }
  .final-score { font-size: 28px; font-weight: 700; }
</style>
</head>
<body>

<div id="conn-banner" class="conn-banner hidden" role="status" aria-live="polite">Connection lost &mdash; reconnecting&hellip;</div>

<section id="view-start" class="screen">
  <div class="spread" style="margin-bottom: 8px;">
    <div style="width: 26px;"></div>
    <button class="icon-btn" onclick="showView('settings')" aria-label="Settings">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 11-2.83 2.83l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 008.6 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 11-2.83-2.83l.06-.06a1.65 1.65 0 00.33-1.82 1.65 1.65 0 00-1.51-1H2.5a2 2 0 010-4h.09A1.65 1.65 0 004.6 8.6a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 112.83-2.83l.06.06a1.65 1.65 0 001.82.33H9a1.65 1.65 0 001-1.51V2.5a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 112.83 2.83l-.06.06a1.65 1.65 0 00-.33 1.82V9a1.65 1.65 0 001.51 1H21.5a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z"/></svg>
    </button>
  </div>
  <div class="grow"></div>
  <div class="center" style="margin-bottom: 26px;">
    <button id="start-avatar-btn" class="avatar-circle" style="width: 84px; height: 84px; background: var(--ph); cursor: pointer; margin: 0 auto 10px; padding: 0;" onclick="openAvatarPicker()" aria-label="Choose avatar">
      <span id="start-avatar-preview" class="avatar-pic" style="display: block; width: 100%; height: 100%; border-radius: 50%;"></span>
    </button>
    <span class="label" style="margin: 0;">Avatar</span>
  </div>
  <div class="field-group">
    <span class="label">Name</span>
    <input class="field" id="name-input" maxlength="20" autocomplete="off" placeholder="Your name">
  </div>
  <div class="field-group">
    <span class="label">Room Code</span>
    <input class="field" id="room-input" maxlength="4" inputmode="numeric" autocomplete="off" value="__ROOM_CODE__">
  </div>
  <div class="grow"></div>
  <button class="btn btn-primary" id="join-btn" onclick="joinGame()">JOIN</button>
  <div class="status-text" id="start-status"></div>
</section>

<section id="view-avatar" class="screen hidden">
  <div class="topbar">
    <button class="icon-btn" onclick="cancelAvatarPicker()" aria-label="Back">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg>
    </button>
    <div class="title">Choose Avatar</div>
    <div style="width: 26px;"></div>
  </div>
  <span class="label" id="avatar-label">Choose an Avatar</span>
  <div class="avatar-grid" id="avatar-grid" role="group" aria-labelledby="avatar-label"></div>
  <div class="avatar-name" id="avatar-name" aria-live="polite"></div>
  <button class="btn btn-primary" onclick="confirmAvatar()">CONFIRM</button>
</section>

<section id="view-lobby" class="screen hidden">
  <div class="topbar"><div style="width: 26px;"></div><div class="title">Lobby</div><div style="width: 26px;"></div></div>
  <div class="grow"></div>
  <div class="center">
    <div class="avatar-circle avatar-pic" id="lobby-avatar" style="width: 84px; height: 84px; margin: 0 auto 14px;"></div>
    <div style="font-weight: 700; font-size: 18px; margin-bottom: 8px;" id="lobby-name"></div>
    <span class="label" id="lobby-wait">Waiting for host to start&hellip;</span>
  </div>
  <div class="grow"></div>
  <button class="btn" onclick="openAvatarPicker()">CHANGE AVATAR</button>
</section>

<section id="view-question" class="screen hidden">
  <div class="spread">
    <div class="pill accent" id="question-score">SCORE 0</div>
    <div class="pill" id="question-timer">00:20</div>
  </div>
  <div class="label center hidden" id="double-banner" style="margin-top:10px;color:#c2410c;font-weight:800;">DOUBLE POINTS &middot; FINAL ROUNDS</div>
  <div class="grow"></div>
  <span class="label center">Choice</span>
  <div class="choice-grid" id="choice-grid"></div>
  <div class="grow"></div>
</section>

<section id="view-locked" class="screen hidden">
  <div class="spread">
    <div class="pill accent" id="locked-score">SCORE 0</div>
    <div class="pill" id="locked-timer">00:20</div>
  </div>
  <div class="grow"></div>
  <span class="label center">Answer locked in!</span>
  <div class="choice-grid" id="locked-grid"></div>
  <div class="grow"></div>
</section>

<section id="view-correct" class="screen hidden">
  <div class="grow"></div>
  <div class="result-icon" style="background: var(--accent);">
    <svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 13l4 4L19 7"/></svg>
  </div>
  <div class="result-title">Nice job &mdash; keep it up!</div>
  <div class="result-score" id="correct-score">SCORE 0 &middot; +0</div>
  <div class="result-streak hidden" id="correct-streak"></div>
  <div class="grow"></div>
</section>

<section id="view-wrong" class="screen hidden">
  <div class="grow"></div>
  <div class="result-icon" style="background: var(--ink);">
    <svg viewBox="0 0 24 24" fill="none" stroke="var(--paper)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6l12 12M18 6L6 18"/></svg>
  </div>
  <div class="result-title">So close &mdash; you've got this!</div>
  <div class="result-score" id="wrong-score">SCORE 0 &middot; +0</div>
  <div class="result-streak hidden" id="wrong-streak">Streak ended</div>
  <div class="grow"></div>
</section>

<section id="view-gameover" class="screen hidden">
  <div class="topbar"><div style="width: 26px;"></div><div class="title">Game Over</div><div style="width: 26px;"></div></div>
  <div class="grow"></div>
  <div class="center">
    <span class="label">Your Ranking</span>
    <div class="rank-number" id="final-rank">#1</div>
    <div class="avatar-circle avatar-pic" id="gameover-avatar" style="width: 64px; height: 64px; margin: 12px auto;"></div>
    <div style="font-weight: 700; font-size: 18px;" id="gameover-name"></div>
    <span class="label" style="margin-top: 16px;">Final Score</span>
    <div class="final-score" id="final-score">0</div>
  </div>
  <div class="grow"></div>
  <div class="center"><span class="label">Thanks for playing!</span></div>
</section>

<section id="view-settings" class="screen hidden">
  <div class="topbar">
    <button class="icon-btn" onclick="closeSettings()" aria-label="Back">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg>
    </button>
    <div class="title">Settings</div>
    <div style="width: 26px;"></div>
  </div>
  <span class="label">ADA Accommodations</span>
  <div class="field-group">
    <span class="label">Text Size</span>
    <div class="size-row">
      <div class="size-btn" data-size="small" style="font-size: 13px;" onclick="setTextSize('small')">A</div>
      <div class="size-btn" data-size="medium" style="font-size: 17px;" onclick="setTextSize('medium')">A</div>
      <div class="size-btn" data-size="large" style="font-size: 21px;" onclick="setTextSize('large')">A</div>
    </div>
  </div>
  <div class="settings-row">
    <span class="label" style="margin: 0;">High-Contrast Theme</span>
    <div class="toggle" id="contrast-toggle" onclick="toggleContrast()"><div class="knob"></div></div>
  </div>
  <div class="settings-row">
    <span class="label" style="margin: 0;">Reduce Motion</span>
    <div class="toggle" id="motion-toggle" onclick="toggleMotion()"><div class="knob"></div></div>
  </div>
  <div class="grow"></div>
  <button class="btn btn-primary" onclick="saveSettings()">SAVE CHANGES</button>
</section>

<script>
var AVATAR_NAMES = __AVATAR_NAMES__;
var AVATAR_COUNT = AVATAR_NAMES.length;
var SHEET_COLS = __SHEET_COLS__, SHEET_ROWS = __SHEET_ROWS__;
// every avatar lives in one sprite sheet (one request instead of 51)
function spriteStyle(el, i) {
  el.style.backgroundImage = "url(/avatars/sheet.png)";
  el.style.backgroundRepeat = "no-repeat";
  el.style.backgroundSize = (SHEET_COLS * 100) + "% " + (SHEET_ROWS * 100) + "%";
  var c = i % SHEET_COLS, r = Math.floor(i / SHEET_COLS);
  el.style.backgroundPosition = (SHEET_COLS > 1 ? c * 100 / (SHEET_COLS - 1) : 0) + "% " + (SHEET_ROWS > 1 ? r * 100 / (SHEET_ROWS - 1) : 0) + "%";
  el.style.imageRendering = "pixelated";
}
var SHAPE_SVGS = [
  '<svg viewBox="0 0 24 24"><polygon points="12,3 22,20 2,20" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round"/></svg>',
  '<svg viewBox="0 0 24 24"><polygon points="12,2 22,12 12,22 2,12" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round"/></svg>',
  '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2.4"/></svg>',
  '<svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2" fill="none" stroke="currentColor" stroke-width="2.4"/></svg>'
];

var state = {
  ws: null, joined: false, name: "", avatarId: Math.floor(Math.random() * AVATAR_NAMES.length), pendingAvatarId: 0,
  score: 0, currentQuestionIndex: -1, remaining: 0, timerHandle: null, answered: false,
  choiceCount: 4, token: null, reconnecting: false, retryTimer: null, retries: 0
};
var ROOM_CODE = "__ROOM_CODE__";
var SESSION_KEY = "tr-session-" + ROOM_CODE;
function loadSession() {
  try { return JSON.parse(localStorage.getItem(SESSION_KEY) || "null"); } catch (e) { return null; }
}
function saveSession() {
  try { localStorage.setItem(SESSION_KEY, JSON.stringify({ name: state.name, token: state.token })); } catch (e) {}
}

function $(id) { return document.getElementById(id); }

function showView(id) {
  document.querySelectorAll(".screen").forEach(function (el) { el.classList.add("hidden"); });
  $("view-" + id).classList.remove("hidden");
}

function selectPendingAvatar(i) {
  state.pendingAvatarId = i;
  document.querySelectorAll(".avatar-option").forEach(function (o, k) {
    var on = (k === i);
    o.classList.toggle("selected", on);
    o.setAttribute("aria-pressed", on ? "true" : "false");
  });
  $("avatar-name").textContent = AVATAR_NAMES[i];
}

function buildAvatarGrid() {
  var grid = $("avatar-grid");
  grid.innerHTML = "";
  AVATAR_NAMES.forEach(function (name, i) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "avatar-option";
    b.setAttribute("aria-label", name);
    b.setAttribute("aria-pressed", "false");
    var pic = document.createElement("span");
    pic.className = "avatar-sprite";
    spriteStyle(pic, i);
    b.appendChild(pic);
    b.onclick = function () { selectPendingAvatar(i); };
    grid.appendChild(b);
  });
  selectPendingAvatar(state.pendingAvatarId);
}

function scrollPickerToSelection() {
  var grid = $("avatar-grid");
  var sel = grid.children[state.pendingAvatarId];
  if (sel) { grid.scrollTop = sel.offsetTop - (grid.clientHeight - sel.offsetHeight) / 2; }
}

function setAvatarPic(el, id) {
  spriteStyle(el, id);
}

function refreshAvatarPreview() {
  setAvatarPic($("start-avatar-preview"), state.avatarId);
  setAvatarPic($("lobby-avatar"), state.avatarId);
  setAvatarPic($("gameover-avatar"), state.avatarId);
  $("start-avatar-btn").setAttribute("aria-label", "Choose avatar (current: " + AVATAR_NAMES[state.avatarId] + ")");
}

function openAvatarPicker() {
  state.pendingAvatarId = state.avatarId;
  buildAvatarGrid();
  showView("avatar");
  scrollPickerToSelection();
}
function cancelAvatarPicker() {
  showView(state.joined ? "lobby" : "start");
}
function confirmAvatar() {
  state.avatarId = state.pendingAvatarId;
  refreshAvatarPreview();
  if (state.joined && state.ws) {
    state.ws.send(JSON.stringify({ type: "avatar", avatar_id: state.avatarId }));
    showView("lobby");
  } else {
    showView("start");
  }
}

function joinGame() {
  var name = $("name-input").value.trim();
  if (!name) { $("start-status").textContent = "Enter your name first."; return; }
  state.name = name;
  $("join-btn").classList.add("disabled");
  $("start-status").textContent = "Connecting…";
  connect();
}

function connect() {
  var scheme = (location.protocol === "https:") ? "wss://" : "ws://";
  var ws = new WebSocket(scheme + location.host + "/ws");
  state.ws = ws;

  ws.onopen = function () {
    var saved = loadSession();
    var token = (state.token || (saved && saved.name && saved.name.toLowerCase() === state.name.toLowerCase() ? saved.token : null)) || undefined;
    ws.send(JSON.stringify({ name: state.name, avatar_id: state.avatarId, token: token }));
  };
  ws.onmessage = onServerMessage;
  ws.onclose = function () {
    if (state.ws !== ws) { return; }          // a newer socket replaced this one
    if (state.refused) { state.refused = false; return; }
    if (state.joined || state.reconnecting) {
      state.joined = false;
      state.reconnecting = true;
      $("conn-banner").textContent = "Connection lost — reconnecting…";
      $("conn-banner").classList.remove("hidden");
      scheduleReconnect();
    } else {
      $("join-btn").classList.remove("disabled");
      $("start-status").textContent = "Could not connect — check the room code and try again.";
    }
  };
}

function scheduleReconnect() {
  clearTimeout(state.retryTimer);
  state.retries += 1;
  if (state.retries > 90) {                     // ~3 minutes of trying
    state.reconnecting = false;
    $("conn-banner").classList.add("hidden");
    $("join-btn").classList.remove("disabled");
    showView("start");
    $("start-status").textContent = "Disconnected — tap JOIN to rejoin.";
    return;
  }
  state.retryTimer = setTimeout(connect, 2000);
}

function onServerMessage(evt) {
  var msg = JSON.parse(evt.data);
  if (msg.type === "error") {
    state.refused = true;
    state.reconnecting = false;
    $("conn-banner").classList.add("hidden");
    $("join-btn").classList.remove("disabled");
    $("start-status").textContent = (msg.reason === "replaced")
      ? "This game was opened on another device or tab."
      : (msg.reason === "name_blocked")
        ? "That name isn't allowed — pick another."
        : "That name is already in use — pick another.";
    showView("start");
  } else if (msg.type === "joined") {
    state.joined = true;
    state.reconnecting = false;
    state.retries = 0;
    clearTimeout(state.retryTimer);
    $("conn-banner").classList.add("hidden");
    state.name = msg.name || state.name;
    state.token = msg.token || state.token;
    state.score = msg.score || 0;
    state.avatarId = (msg.avatar_id >= 0 && msg.avatar_id < AVATAR_COUNT) ? msg.avatar_id : 0;
    saveSession();
    refreshAvatarPreview();
    $("name-input").value = state.name;
    $("lobby-name").textContent = state.name;
    $("lobby-wait").innerHTML = msg.in_progress ? "Waiting for the next question&hellip;" : "Waiting for host to start&hellip;";
    $("start-status").textContent = "";
    showView("lobby");
  } else if (msg.type === "question") {
    startQuestion(msg);
  } else if (msg.type === "result") {
    showResult(msg);
  } else if (msg.type === "game_over") {
    showGameOver(msg);
  }
}

function buildChoiceGrid(elId, clickable) {
  var grid = $(elId);
  grid.innerHTML = "";
  for (var i = 0; i < state.choiceCount; i++) {
    (function (i) {
      var box = document.createElement("div");
      box.className = "choice-box" + (clickable ? "" : " disabled");
      box.innerHTML = SHAPE_SVGS[i];
      if (clickable) { box.onclick = function () { submitAnswer(i); }; }
      grid.appendChild(box);
    })(i);
  }
}

function startQuestion(msg) {
  state.currentQuestionIndex = msg.index;
  state.answered = false;
  state.remaining = msg.time_limit;
  state.choiceCount = msg.choice_count || 4;
  $("double-banner").classList.toggle("hidden", !msg.double);

  buildChoiceGrid("choice-grid", true);
  $("question-score").textContent = "SCORE " + state.score.toLocaleString();
  updateTimerDisplays();
  showView("question");
  if (msg.already_answered) {              // rejoined after answering this one
    state.answered = true;
    buildChoiceGrid("locked-grid", false);
    $("locked-score").textContent = $("question-score").textContent;
    showView("locked");
  }

  clearInterval(state.timerHandle);
  state.timerHandle = setInterval(function () {
    state.remaining = Math.max(0, state.remaining - 1);
    updateTimerDisplays();
    if (state.remaining <= 0) { clearInterval(state.timerHandle); }
  }, 1000);
}

function updateTimerDisplays() {
  var t = formatTime(state.remaining);
  $("question-timer").textContent = t;
  $("locked-timer").textContent = t;
}
function formatTime(s) {
  s = Math.max(0, Math.round(s));
  return "00:" + (s < 10 ? "0" + s : s);
}

function submitAnswer(choiceIndex) {
  if (state.answered || state.currentQuestionIndex < 0) { return; }
  state.answered = true;
  if (state.ws) {
    state.ws.send(JSON.stringify({ type: "answer", question_index: state.currentQuestionIndex, choice: choiceIndex }));
  }
  buildChoiceGrid("locked-grid", false);
  $("locked-grid").children[choiceIndex].classList.add("selected");
  $("locked-score").textContent = $("question-score").textContent;
  updateTimerDisplays();
  showView("locked");
}

function showResult(msg) {
  clearInterval(state.timerHandle);
  state.score = msg.score;
  var line = "SCORE " + state.score.toLocaleString() + "  ·  +" + msg.delta;
  if (msg.correct) {
    $("correct-score").textContent = line;
    var st = $("correct-streak");
    var parts = [];
    if (msg.streak_bonus > 0) { parts.push(msg.streak + " IN A ROW  ·  +" + msg.streak_bonus + " STREAK BONUS"); }
    if (msg.comeback_bonus > 0) { parts.push("COMEBACK  ·  +" + msg.comeback_bonus + " BONUS"); }
    if (msg.dethroned_bonus > 0) { parts.push("DETHRONED  ·  +" + msg.dethroned_bonus + " BONUS"); }
    if (msg.underdog_bonus > 0) { parts.push("UNDERDOG  ·  +" + msg.underdog_bonus + " BONUS"); }
    if (msg.multiplier > 1) { parts.push("FINAL ROUNDS  ·  POINTS x" + msg.multiplier); }
    st.textContent = parts.join("\n");
    st.classList.toggle("hidden", parts.length === 0);
    showView("correct");
  } else {
    $("wrong-score").textContent = line;
    $("wrong-streak").classList.toggle("hidden", !msg.streak_lost);
    showView("wrong");
  }
}

function showGameOver(msg) {
  $("final-rank").textContent = "#" + msg.rank;
  refreshAvatarPreview();
  $("gameover-name").textContent = state.name;
  $("final-score").textContent = msg.score.toLocaleString();
  showView("gameover");
}

// -- settings: local device prefs only (this browser, this phone) --
function loadPrefs() {
  try {
    var raw = localStorage.getItem("trivial_raspberry_player_prefs");
    return raw ? JSON.parse(raw) : {};
  } catch (e) { return {}; }
}
function savePrefsToStorage() {
  try { localStorage.setItem("trivial_raspberry_player_prefs", JSON.stringify(prefs)); } catch (e) {}
}
var prefs = Object.assign({ textSize: "medium", highContrast: false, reduceMotion: false }, loadPrefs());

function applyPrefs() {
  document.body.classList.toggle("contrast", prefs.highContrast);
  document.body.classList.remove("text-small", "text-large");
  if (prefs.textSize === "small") { document.body.classList.add("text-small"); }
  if (prefs.textSize === "large") { document.body.classList.add("text-large"); }
  document.querySelectorAll(".size-btn").forEach(function (b) {
    b.classList.toggle("active", b.dataset.size === prefs.textSize);
  });
  $("contrast-toggle").classList.toggle("on", prefs.highContrast);
  $("motion-toggle").classList.toggle("on", prefs.reduceMotion);
}
function setTextSize(size) { prefs.textSize = size; applyPrefs(); }
function toggleContrast() { prefs.highContrast = !prefs.highContrast; applyPrefs(); }
function toggleMotion() { prefs.reduceMotion = !prefs.reduceMotion; applyPrefs(); }
function saveSettings() { savePrefsToStorage(); closeSettings(); }
function closeSettings() { showView("start"); }

applyPrefs();
refreshAvatarPreview();
(function autoRejoin() {
  var saved = loadSession();
  if (saved && saved.name && saved.token) {
    state.name = saved.name;
    state.token = saved.token;
    $("name-input").value = saved.name;
    state.reconnecting = true;               // quietly try to get back in
    $("conn-banner").textContent = "Rejoining…";
    $("conn-banner").classList.remove("hidden");
    state.retries = 85;                      // only a few tries on a fresh page load
    connect();
  }
})();
</script>
</body>
</html>
"""


def _local_ip():
    """Best-effort LAN IP for this machine, so players on the same
    WiFi can reach it. Doesn't actually send any data anywhere."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()



def _setup_request_log():
    """Write every request the phones make (and any server error) to
    data/server.log, so a player who can't connect can be diagnosed
    afterwards: the log shows their IP, what they asked for and the
    status code. Best-effort and kept small by rotation."""
    import logging
    from logging.handlers import RotatingFileHandler
    try:
        data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
        os.makedirs(data_dir, exist_ok=True)
        handler = RotatingFileHandler(os.path.join(data_dir, "server.log"),
                                      maxBytes=1_000_000, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
        for name in ("uvicorn.access", "uvicorn.error"):
            lg = logging.getLogger(name)
            if not any(getattr(h, "_trivial_log", False) for h in lg.handlers):
                handler._trivial_log = True
                lg.addHandler(handler)
            lg.propagate = False
        err = logging.StreamHandler()
        err.setLevel(logging.WARNING)
        if not any(getattr(h, "_trivial_err", False) for h in logging.getLogger("uvicorn.error").handlers):
            err._trivial_err = True
            logging.getLogger("uvicorn.error").addHandler(err)
    except OSError:
        pass

class ServerStartError(OSError):
    """The game server could not bind its port."""


class GameServer:
    """One instance per hosted game: owns the FastAPI app, the
    background uvicorn thread, the room code, the live player list,
    and the per-question scoring state."""

    def __init__(self, quiz, port=PORT):
        self.quiz = quiz
        self.port = port
        self.room_code = f"{secrets.randbelow(10000):04d}"
        self.local_ip = _local_ip()
        self.tunnel = None          # online play (Cloudflare), see start_online()

        self._lock = threading.Lock()
        # id -> {"name", "avatar_id", "joined_at", "ws", "token", "connected"}.
        # Once the game has started a player who drops stays in here (ws=None,
        # connected=False) so they can rejoin with their score; before the game
        # starts a dropped player is simply removed.
        self._players = {}
        self._game_started = False
        self._question_open = False
        self._current_time_limit = 0
        self._total_questions = None
        self._finished = False

        self._current_question_index = -1
        self._current_question_start = None
        self._current_choice_count = 4  # how many shape choices the live question has (2-4)
        self._answers = {}  # question_index -> {player_id: {"choice", "at"}}
        self._scores = {}  # player_id -> int
        self._correct_counts = {}  # player_id -> int
        self._streaks = {}  # player_id -> current run of correct answers
        self._misses = {}  # player_id -> current run of wrong/missed answers

        self._server = None
        self._thread = None
        self._loop = None  # the server's own asyncio loop, captured at startup

        self.app = FastAPI()
        self._register_routes()

    def _register_routes(self):
        app = self.app
        page = (
            _PLAYER_PAGE_TEMPLATE
            .replace("__QUIZ_NAME__", _html.escape(str(self.quiz.get("name", "Trivial Raspberry")), quote=True))
            .replace("__ROOM_CODE__", self.room_code)
            .replace("__AVATAR_NAMES__", json.dumps(AVATAR_NAMES).replace("<", "\\u003c"))
            .replace("__SHEET_COLS__", str(SHEET_COLS))
            .replace("__SHEET_ROWS__", str(SHEET_ROWS))
        )

        @app.on_event("startup")
        async def _capture_loop():
            self._loop = asyncio.get_running_loop()

        @app.get("/", response_class=HTMLResponse)
        async def join_page():
            return page

        @app.get("/avatars/sheet.png")
        async def avatar_sheet():
            path = sheet_path()
            if path is None:
                return Response(status_code=404)
            return FileResponse(path, media_type="image/png",
                                headers={"Cache-Control": "public, max-age=86400"})

        @app.get("/avatars/{avatar_id}.png")
        async def avatar_image(avatar_id: int):
            path = avatar_path(avatar_id)
            if path is None or not os.path.exists(path):
                return Response(status_code=404)
            return FileResponse(path, media_type="image/png",
                                headers={"Cache-Control": "public, max-age=86400"})

        @app.websocket("/ws")
        async def ws_endpoint(websocket: WebSocket):
            await websocket.accept()

            try:
                raw = await websocket.receive_text()
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError("join must be an object")
                name = clean_player_name(data.get("name"))
                blank = not name
                avatar_id = data.get("avatar_id")
                if (not isinstance(avatar_id, int) or isinstance(avatar_id, bool)
                        or not (0 <= avatar_id < AVATAR_COUNT)):
                    avatar_id = 0
                token = data.get("token")
                token = token if isinstance(token, str) and 0 < len(token) <= 128 else None
            except WebSocketDisconnect:
                return
            except Exception:
                try:
                    await websocket.close()
                except Exception:
                    pass
                return

            if not blank and is_name_blocked(name):
                try:
                    import logging
                    logging.getLogger("uvicorn.error").warning("refused join: blocked name %r", name)
                    await websocket.send_text(json.dumps({"type": "error", "reason": "name_blocked"}))
                    await websocket.close()
                except Exception:
                    pass
                return

            result = self._admit(websocket, name, avatar_id, token, blank)
            if result is None:
                try:
                    await websocket.send_text(json.dumps({"type": "error", "reason": "name_taken"}))
                    await websocket.close()
                except Exception:
                    pass
                return
            player_id, old_ws = result
            if old_ws is not None:
                try:
                    await old_ws.send_text(json.dumps({"type": "error", "reason": "replaced"}))
                    await old_ws.close()
                except Exception:
                    pass

            await websocket.send_text(json.dumps(self._joined_message(player_id)))
            for extra in self._catch_up_messages(player_id):
                await websocket.send_text(json.dumps(extra))

            try:
                while True:
                    raw = await websocket.receive_text()
                    try:
                        data = json.loads(raw)
                    except (json.JSONDecodeError, TypeError, ValueError, RecursionError):
                        continue
                    if not isinstance(data, dict):
                        continue

                    msg_type = data.get("type")
                    if msg_type == "avatar":
                        new_avatar = data.get("avatar_id")
                        if (isinstance(new_avatar, int) and not isinstance(new_avatar, bool)
                                and 0 <= new_avatar < AVATAR_COUNT):
                            with self._lock:
                                if player_id in self._players:
                                    self._players[player_id]["avatar_id"] = new_avatar
                    elif msg_type == "answer":
                        q_index = data.get("question_index")
                        choice = data.get("choice")
                        if (isinstance(q_index, int) and isinstance(choice, int)
                                and not isinstance(q_index, bool) and not isinstance(choice, bool)):
                            self.submit_answer(player_id, q_index, choice)
            except (WebSocketDisconnect, RuntimeError, KeyError):
                pass
            finally:
                self._drop(player_id, websocket)

    # -- joining, dropping and rejoining ------------------------------

    def _admit(self, websocket, name, avatar_id, token, blank=False):
        """Decide who a freshly-connected socket is. Returns
        (player_id, old_websocket_or_None), or None if the name is already
        taken by someone who is connected right now.

        Rejoin rules: a matching rejoin token always wins (that is the same
        phone coming back - any stale old socket is replaced). Without a
        token, a name matching a player who is currently disconnected (case
        insensitive) takes over that player, keeping their score and avatar.
        A name used by a connected player is refused."""
        with self._lock:
            pid = None
            if token:
                for cand, p in self._players.items():
                    if p.get("token") == token:
                        pid = cand
                        break
            if pid is None and blank:
                taken = {p["name"].casefold() for p in self._players.values()}
                name, n = "Player", 1
                while name.casefold() in taken:
                    n += 1
                    name = f"Player {n}"
            if pid is None:
                lowered = name.casefold()
                for cand, p in self._players.items():
                    if p["name"].casefold() == lowered:
                        if p.get("connected"):
                            return None
                        pid = cand
                        break

            if pid is not None:
                p = self._players[pid]
                old_ws = p["ws"] if p.get("connected") else None
                p["ws"] = websocket
                p["connected"] = True
                return pid, old_ws

            pid = uuid.uuid4().hex[:8]
            self._players[pid] = {
                "name": name, "avatar_id": avatar_id, "joined_at": time.time(),
                "ws": websocket, "connected": True, "token": secrets.token_urlsafe(12),
            }
            return pid, None

    def _drop(self, player_id, websocket):
        """A socket closed. Only acts if it is still that player's CURRENT
        socket (a rejoin may already have replaced it)."""
        with self._lock:
            p = self._players.get(player_id)
            if p is None or p["ws"] is not websocket:
                return
            if self._game_started:
                p["ws"] = None
                p["connected"] = False
            else:
                self._players.pop(player_id, None)

    def _joined_message(self, player_id):
        with self._lock:
            p = self._players[player_id]
            return {
                "type": "joined", "id": player_id, "name": p["name"],
                "avatar_id": p.get("avatar_id", 0), "token": p["token"],
                "score": self._scores.get(player_id, 0),
                "in_progress": self._game_started and not self._finished,
            }

    def _catch_up_messages(self, player_id):
        """What a (re)joining phone needs to see right away: the live
        question with the time actually left (and whether it already
        answered it), or the game-over screen if the game has finished.
        Nothing for a brand-new lobby join."""
        with self._lock:
            if self._finished:
                board = sorted(self._players.items(), key=lambda kv: self._scores.get(kv[0], 0), reverse=True)
                for rank, (pid, _p) in enumerate(board, start=1):
                    if pid == player_id:
                        return [{"type": "game_over", "rank": rank,
                                 "score": self._scores.get(pid, 0), "total_players": len(board)}]
                return []
            if self._question_open:
                idx = self._current_question_index
                left = self._current_time_limit - (time.time() - (self._current_question_start or time.time()))
                return [{
                    "type": "question", "index": idx, "time_limit": max(1, int(left + 0.5)),
                    "choice_count": self._current_choice_count,
                    "already_answered": player_id in self._answers.get(idx, {}),
                    "double": is_final_round(idx, self._total_questions),
                }]
        return []

    def start(self):
        """Start serving in a background thread and wait until it is
        actually listening. Raises ServerStartError if it cannot (most
        often: the port is still held by another copy of the app or a
        previous game's server) instead of silently serving nothing."""
        _setup_request_log()
        config = uvicorn.Config(self.app, host="0.0.0.0", port=self.port, log_level="info",
                                log_config=None, timeout_graceful_shutdown=1)
        self._server = uvicorn.Server(config)

        def _run():
            try:
                self._server.run()
            except BaseException:       # uvicorn exits the thread via SystemExit on a bind error
                pass

        self._thread = threading.Thread(target=_run, daemon=True)
        self._thread.start()
        deadline = time.time() + 8.0
        while time.time() < deadline:
            if self._server.started:
                return
            if not self._thread.is_alive():
                break
            time.sleep(0.02)
        self._server = None
        self._thread = None
        raise ServerStartError(f"Could not start the game server on port {self.port} - is it already in use?")

    def stop(self):
        """Shut the server down and free its port. Players' sockets are
        closed first (otherwise uvicorn waits on them), and the thread is
        forced to exit if it has not finished in a few seconds."""
        server, thread, loop = self._server, self._thread, self._loop
        if self.tunnel is not None:
            self.tunnel.stop()
            self.tunnel = None
        if loop is not None:
            with self._lock:
                sockets = [p.get("ws") for p in self._players.values() if p.get("ws") is not None]

            async def _close_all():
                for ws in sockets:
                    try:
                        await ws.close()
                    except Exception:
                        pass
            try:
                asyncio.run_coroutine_threadsafe(_close_all(), loop).result(timeout=2)
            except Exception:
                pass
        if server is not None:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=5)
            if thread.is_alive() and server is not None:
                server.force_exit = True
                thread.join(timeout=3)
        self._server = None
        self._thread = None
        self._loop = None

    def players(self):
        """A snapshot list of currently-connected players, newest last."""
        with self._lock:
            items = sorted(((k, v) for k, v in self._players.items() if v.get("connected")),
                           key=lambda kv: kv[1]["joined_at"])
            return [{"id": pid, "name": p["name"], "avatar_id": p.get("avatar_id", 0)} for pid, p in items]

    def local_url(self):
        return f"http://{self.local_ip}:{self.port}/"

    def start_online(self):
        """Start the Cloudflare tunnel in the background (returns at once)."""
        if self.tunnel is None:
            self.tunnel = Tunnel(self.port)
            self.tunnel.start()

    def online_status(self):
        """"off" | "starting" | "ready" | "missing" | "failed"."""
        return "off" if self.tunnel is None else self.tunnel.status

    def join_url(self):
        """What players should open: the public tunnel address when online
        play is up, otherwise the same-Wi-Fi address."""
        if self.tunnel is not None and self.tunnel.status == "ready" and self.tunnel.url:
            return self.tunnel.url
        return self.local_url()

    # -- gameplay: called from the Pygame thread --------------------

    def submit_answer(self, player_id, index, choice):
        """Record a player's answer for the currently-live question -
        called from the websocket handler (already on the server's own
        event loop), the moment their phone sends it. First answer for
        a given question wins; late or duplicate submissions are
        ignored, as is a choice index outside the live question's
        actual answer count (2-4) - a stale page or a bad client can't
        submit a shape that question doesn't have. Scoring itself
        happens later, in finish_question."""
        with self._lock:
            if index != self._current_question_index:
                return
            if not (0 <= choice < self._current_choice_count):
                return
            bucket = self._answers.setdefault(index, {})
            if player_id in bucket:
                return
            bucket[player_id] = {"choice": choice, "at": time.time()}

    def answer_counts(self):
        """(answered, connected) for the live question - how many of the
        currently-connected players have submitted an answer, and how many
        are connected. Shown on the host's gameplay screen."""
        with self._lock:
            connected = [pid for pid, p in self._players.items() if p.get("connected")]
            bucket = self._answers.get(self._current_question_index, {}) if self._question_open else {}
            return sum(1 for pid in connected if pid in bucket), len(connected)

    def all_answered(self):
        """True once the live question is open, at least one player is
        connected, and EVERY connected player has submitted an answer.
        Players who are disconnected are not waited for. The host's
        gameplay screen polls this to end a question early."""
        with self._lock:
            if not self._question_open:
                return False
            connected = [pid for pid, p in self._players.items() if p.get("connected")]
            if not connected:
                return False
            bucket = self._answers.get(self._current_question_index, {})
            return all(pid in bucket for pid in connected)

    def start_question(self, index, time_limit, choice_count=4, total_questions=None):
        """Called once a question appears on the host display: opens
        the answer window and tells every connected phone to show its
        shape choices - `choice_count` of them (2-4, matching however
        many answers this question actually has)."""
        with self._lock:
            self._game_started = True
            self._question_open = True
            self._current_time_limit = time_limit
            if total_questions is not None:
                self._total_questions = total_questions
            self._current_question_index = index
            self._current_question_start = time.time()
            self._current_choice_count = choice_count
            self._answers[index] = {}
        self._broadcast({
            "type": "question", "index": index, "time_limit": time_limit,
            "choice_count": choice_count,
            "double": is_final_round(index, self._total_questions),
        })

    def finish_question(self, index, correct_index, time_limit):
        """Called once the host moves on from a question: scores every
        submitted answer (500-1000 points for a correct one, scaled by
        how much time was left when it came in; 0 for wrong or no
        answer), adds the streak / comeback / dethroned bonuses,
        updates running totals, and sends each player their own
        correct/wrong + score. Everything is decided from the standings
        as they were BEFORE this question, so the order players are
        processed in never matters."""
        with self._lock:
            answers = dict(self._answers.get(index, {}))
            start = self._current_question_start or time.time()
            all_ids = list(self._players.keys())
            self._question_open = False
            prev_scores = {pid: self._scores.get(pid, 0) for pid in all_ids}
            prev_streaks = {pid: self._streaks.get(pid, 0) for pid in all_ids}
            prev_misses = {pid: self._misses.get(pid, 0) for pid in all_ids}
            multiplier = FINAL_MULTIPLIER if is_final_round(index, self._total_questions) else 1

        def speed_points(answer):
            """500-1000 by how much of the time limit was left."""
            elapsed = max(0.0, min(time_limit, answer["at"] - start))
            fraction = 1 - (elapsed / time_limit if time_limit else 0)
            return round(500 + 500 * fraction)

        correct_of = {}
        base_of = {}
        for pid in all_ids:
            answer = answers.get(pid)
            ok = answer is not None and answer["choice"] == correct_index
            correct_of[pid] = ok
            base_of[pid] = speed_points(answer) if ok else 0

        # -- Dethroned: the sole leader, on a win streak of 4+, gets it
        # wrong -> what they WOULD have earned (speed points, using the
        # time of their wrong answer, or the 500 minimum if they never
        # answered, plus the streak bonus their next win would have
        # brought) is split evenly among everyone on a loss streak of
        # 3+ who got this question right.
        dethroned_each = 0
        dethroned_ids = set()
        top = max(prev_scores.values(), default=0)
        leaders = [pid for pid, sc in prev_scores.items() if sc == top]
        if len(leaders) == 1:
            leader = leaders[0]
            if prev_streaks[leader] >= DETHRONE_MIN_STREAK and not correct_of[leader]:
                dethroned_ids = {
                    pid for pid in all_ids
                    if correct_of[pid] and prev_misses[pid] >= DETHRONE_MIN_MISSES
                }
                if dethroned_ids:
                    leader_answer = answers.get(leader)
                    would_base = speed_points(leader_answer) if leader_answer else 500
                    pot = would_base + streak_bonus(prev_streaks[leader] + 1)
                    dethroned_each = pot // len(dethroned_ids)

        underdogs = underdog_players(prev_scores)

        for pid in all_ids:
            correct = correct_of[pid]
            points = base_of[pid]
            streak = prev_streaks[pid] + 1 if correct else 0
            streak_pts = streak_bonus(streak) if correct else 0
            comeback_pts = comeback_bonus(prev_misses[pid]) if correct else 0
            dethrone_pts = dethroned_each if pid in dethroned_ids else 0
            underdog_pts = round(points * UNDERDOG_PCT) if (correct and pid in underdogs) else 0
            bonus = streak_pts + comeback_pts + dethrone_pts + underdog_pts
            delta = (points + bonus) * multiplier

            with self._lock:
                self._streaks[pid] = streak
                self._misses[pid] = 0 if correct else prev_misses[pid] + 1
                new_score = self._scores.get(pid, 0) + delta
                self._scores[pid] = new_score
                if correct:
                    self._correct_counts[pid] = self._correct_counts.get(pid, 0) + 1

            self._send_to(pid, {
                "type": "result", "correct": correct, "delta": delta, "score": new_score,
                "points": points, "bonus": bonus, "streak": streak,
                "streak_bonus": streak_pts, "comeback_bonus": comeback_pts,
                "dethroned_bonus": dethrone_pts, "underdog_bonus": underdog_pts,
                "multiplier": multiplier,
                "streak_lost": (not correct) and prev_streaks[pid] >= STREAK_MIN,
            })

    def finish_game(self):
        """Called once the last question's results have been shown:
        tells each player their final rank and score (players who are
        disconnected at that moment are still ranked; if they rejoin
        they are shown their result then)."""
        with self._lock:
            self._finished = True
        board = self.scoreboard()
        total = len(board)
        for rank, p in enumerate(board, start=1):
            self._send_to(p["id"], {"type": "game_over", "rank": rank, "score": p["score"], "total_players": total})

    def scoreboard(self):
        """Every player in the game - including ones who have dropped
        and may still rejoin - with their running score and
        correct-answer count, highest score first. "connected" says
        whether their phone is currently online."""
        with self._lock:
            items = [
                {
                    "id": pid,
                    "name": p["name"],
                    "avatar_id": p.get("avatar_id", 0),
                    "score": self._scores.get(pid, 0),
                    "correct": self._correct_counts.get(pid, 0),
                    "connected": bool(p.get("connected")),
                }
                for pid, p in self._players.items()
            ]
        return sorted(items, key=lambda p: p["score"], reverse=True)

    # -- threadsafe sends: hop from the Pygame thread onto the -------
    # -- server's own asyncio loop, where the websockets actually live --

    def _broadcast(self, message):
        with self._lock:
            ids = list(self._players.keys())
        for pid in ids:
            self._send_to(pid, message)

    def _send_to(self, player_id, message):
        if self._loop is None:
            return
        asyncio.run_coroutine_threadsafe(self._send_to_async(player_id, message), self._loop)

    async def _send_to_async(self, player_id, message):
        with self._lock:
            p = self._players.get(player_id)
            ws = p["ws"] if p else None
        if ws is None:
            return
        try:
            await ws.send_text(json.dumps(message))
        except Exception:
            pass
