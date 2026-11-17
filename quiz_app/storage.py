"""
Plain file persistence - quizzes built in the Create flow and
host-device settings (accessibility options) live as JSON, and
finished games' scoreboards live as CSV, all on disk next to the
code. Nothing external to configure, and it reads back fine on
Windows or the Raspberry Pi alike.

Game results (save_game_results / list_game_results /
load_game_result_rows below) are written once per hosted game, right
when it ends (see interim_results_screen.py's _next()), so the host
can come back later - from the in-app Past Results screen - and see
who played and how they did, even on a Pi with no screen-sharing or
monitor attached to anything else. See quiz_app/screens/
past_results_screen.py for the viewer and its own docstring for the
plan to get these files off the Pi and onto the admin's own machine.
"""

import csv
import json
import os
import re
import shutil
import time

_DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
_QUIZZES_PATH = os.path.join(_DATA_DIR, "quizzes.json")
_SETTINGS_PATH = os.path.join(_DATA_DIR, "settings.json")
_RESULTS_DIR = os.path.join(_DATA_DIR, "results")

_RESULTS_FIELDS = ["quiz_name", "played_at", "rank", "name", "score", "correct", "total_questions", "avatar_id"]

DEFAULT_SETTINGS = {
    "text_size": "medium",  # "small" | "medium" | "large"
    "high_contrast": False,
    "music": True,
    "music_volume": 50,  # 0-100
    "online_play": True,  # players join over the internet (Cloudflare tunnel); off = same Wi-Fi only
}


def _ensure_data_dir():
    os.makedirs(_DATA_DIR, exist_ok=True)


DEFAULT_QUIZ_NAME = "Untitled Quiz"
MIN_ANSWERS = 2
MAX_ANSWERS = 4
_ORIGIN_KEY = "_origin_name"   # bookkeeping on a draft; never written to disk


def _as_text(value, default=""):
    """str for str/int/float, `default` for anything else (None, lists...)."""
    if isinstance(value, bool):
        return default
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return str(value)
    return default


def normalize_question(q):
    """Repair one question from disk so every screen can rely on its
    shape: text is a str, answers is a list of 2-4 strs, correct_index is
    an in-range int, time_limit (if present) is 15-90. Returns None for
    something that isn't a question at all."""
    if not isinstance(q, dict):
        return None
    out = dict(q)
    out["text"] = _as_text(q.get("text"))
    answers = q.get("answers")
    if not isinstance(answers, list):
        answers = []
    answers = [_as_text(a) for a in answers][:MAX_ANSWERS]
    while len(answers) < MIN_ANSWERS:
        answers.append("")
    out["answers"] = answers
    idx = q.get("correct_index", 0)
    if isinstance(idx, bool):
        idx = 0
    try:
        idx = int(idx)
    except (TypeError, ValueError, OverflowError):
        idx = 0
    out["correct_index"] = idx if 0 <= idx < len(answers) else 0
    if "time_limit" in q:
        out["time_limit"] = question_time_limit(q)
    return out


def normalize_quiz(quiz):
    """Repair one quiz from disk (see normalize_question). Returns None
    for something that isn't a quiz."""
    if not isinstance(quiz, dict):
        return None
    out = dict(quiz)
    out.pop(_ORIGIN_KEY, None)
    out["name"] = _as_text(quiz.get("name")).strip() or DEFAULT_QUIZ_NAME
    questions = quiz.get("questions")
    if not isinstance(questions, list):
        questions = []
    out["questions"] = [nq for nq in (normalize_question(q) for q in questions) if nq is not None]
    return out


def _backup_unreadable(raw):
    """Keep a copy of a quizzes file we could not read, so the next save
    cannot destroy it. Identical copies are not repeated."""
    try:
        d = os.path.dirname(_QUIZZES_PATH)
        for fn in os.listdir(d):
            if fn.startswith("quizzes.corrupt-"):
                with open(os.path.join(d, fn), "rb") as f:
                    if f.read() == raw:
                        return
        path = os.path.join(d, "quizzes.corrupt-" + time.strftime("%Y%m%d_%H%M%S") + ".json")
        with open(path, "wb") as f:
            f.write(raw)
    except OSError:
        pass


def load_quizzes():
    """All saved quizzes, repaired into a safe shape. Tolerates a UTF-8
    byte-order mark (Notepad / PowerShell write one), junk entries, and a
    corrupt or truncated file - which is copied aside to
    data/quizzes.corrupt-<time>.json rather than being silently lost."""
    if not os.path.exists(_QUIZZES_PATH):
        return []
    try:
        with open(_QUIZZES_PATH, "rb") as f:
            raw = f.read()
    except OSError:
        return []
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        _backup_unreadable(raw)
        return []
    if not isinstance(data, list):
        _backup_unreadable(raw)
        return []
    return [nq for nq in (normalize_quiz(q) for q in data) if nq is not None]


def _write_quizzes(quizzes):
    """Write the whole list atomically (temp file + replace) and keep the
    previous version as quizzes.json.bak, so a crash or power cut mid-save
    can never leave a half-written file."""
    _ensure_data_dir()
    tmp = _QUIZZES_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(quizzes, f, indent=2, ensure_ascii=False)
        f.flush()
        try:
            os.fsync(f.fileno())
        except OSError:
            pass
    if os.path.exists(_QUIZZES_PATH):
        try:
            shutil.copyfile(_QUIZZES_PATH, _QUIZZES_PATH + ".bak")
        except OSError:
            pass
    os.replace(tmp, _QUIZZES_PATH)


def _unique_name(name, taken):
    """`name`, or "name (2)", "name (3)"... - whichever is the first not in
    `taken` (a set of casefolded names)."""
    if name.casefold() not in taken:
        return name
    n = 2
    while f"{name} ({n})".casefold() in taken:
        n += 1
    return f"{name} ({n})"


def save_quiz(quiz):
    """Save a quiz draft to disk and return the name it was saved under.

    A draft that has never been saved (a new quiz) never replaces an
    existing quiz: if its name is already in use - ignoring case and
    surrounding spaces - it is saved as "Name (2)", "Name (3)" and so on,
    and the draft's name is updated to match. A draft loaded for editing
    replaces the quiz it came from; if its name was changed, the old entry
    is renamed rather than duplicated."""
    quiz["name"] = _as_text(quiz.get("name")).strip() or DEFAULT_QUIZ_NAME
    quizzes = load_quizzes()
    origin = quiz.get(_ORIGIN_KEY)

    others = [q for q in quizzes if origin is None or q["name"] != origin]
    if origin is None or quiz["name"].casefold() != str(origin).casefold():
        quiz["name"] = _unique_name(quiz["name"], {q["name"].casefold() for q in others})

    saved = normalize_quiz(quiz)
    saved["name"] = quiz["name"]
    if origin is not None and any(q["name"] == origin for q in quizzes):
        # replace in place so the quiz keeps its position in the list
        out, placed = [], False
        for q in quizzes:
            if q["name"] == origin and not placed:
                out.append(saved); placed = True
            elif q["name"] != origin:
                out.append(q)
        quizzes = out
    else:
        quizzes = others + [saved]
    _write_quizzes(quizzes)
    quiz[_ORIGIN_KEY] = quiz["name"]
    return quiz["name"]


def delete_quiz(name):
    """Remove the quiz named `name` from the quizzes file, if present."""
    quizzes = [q for q in load_quizzes() if q.get("name") != name]
    _write_quizzes(quizzes)


def has_duplicate_answers(answers):
    """True if two answers read the same (ignoring case, spacing and
    surrounding whitespace) - players could not tell those tiles apart."""
    seen = set()
    for a in answers:
        key = " ".join(str(a).split()).casefold()
        if key in seen:
            return True
        seen.add(key)
    return False


def begin_edit(quiz):
    """A deep copy of a saved quiz, marked as the quiz it came from, for
    the edit screens to work on."""
    import copy
    draft = copy.deepcopy(quiz)
    draft[_ORIGIN_KEY] = draft.get("name")
    return draft


def load_settings():
    if not os.path.exists(_SETTINGS_PATH):
        return dict(DEFAULT_SETTINGS)
    try:
        with open(_SETTINGS_PATH, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        merged = dict(DEFAULT_SETTINGS)
        merged.update(data)
        return merged
    except (json.JSONDecodeError, OSError):
        return dict(DEFAULT_SETTINGS)


def save_settings(settings):
    _ensure_data_dir()
    with open(_SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


def _csv_safe(value):
    """Neutralise spreadsheet formula injection: a cell that starts with
    = + - @ (or a tab/CR) is prefixed with an apostrophe so Excel/Sheets
    treat it as plain text."""
    value = "" if value is None else str(value)
    if value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _slugify(name):
    slug = re.sub(r"[^A-Za-z0-9]+", "_", (name or "").strip()).strip("_")
    return slug[:60].strip("_") or "quiz"


def save_game_results(quiz_name, players):
    """Write one CSV file for a just-finished hosted game: one row per
    player, highest score first (the order `players` is already in -
    see interim_results_screen.py's _next(), which builds this list
    straight from the live GameServer's scoreboard()). Each row
    repeats the quiz name and when it was played so the file is
    self-describing on its own - handy once there are a bunch of
    these sitting in a folder, or if several get copied off the Pi and
    opened together later. Returns the path written, or None if there
    were no players to record."""
    if not players:
        return None

    _ensure_data_dir()
    os.makedirs(_RESULTS_DIR, exist_ok=True)

    played_at = time.strftime("%Y-%m-%d %H:%M")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    path = os.path.join(_RESULTS_DIR, f"{_slugify(quiz_name)}_{stamp}.csv")

    with open(path, "w", newline="", encoding="utf-8", errors="replace") as f:
        writer = csv.writer(f)
        writer.writerow(_RESULTS_FIELDS)
        quiz_name = _csv_safe(quiz_name)
        for rank, p in enumerate(players, start=1):
            writer.writerow([quiz_name, played_at, rank, _csv_safe(p.name), p.score, p.correct, p.total_questions,
                             "" if p.avatar_id is None else p.avatar_id])

    return path


def list_game_results():
    """Light metadata for every saved game-results CSV, newest game
    first, for the Past Results screen's list view - quiz name, when
    it was played, and how many players - without the caller needing
    to parse every file itself just to show that list."""
    if not os.path.isdir(_RESULTS_DIR):
        return []

    items = []
    for filename in os.listdir(_RESULTS_DIR):
        if not filename.endswith(".csv"):
            continue
        path = os.path.join(_RESULTS_DIR, filename)
        try:
            rows = load_game_result_rows(path)
        except (OSError, csv.Error):
            continue
        if not rows:
            continue
        items.append({
            "filename": filename,
            "path": path,
            "quiz_name": rows[0].get("quiz_name") or "Untitled Quiz",
            "played_at": rows[0].get("played_at") or "",
            "player_count": len(rows),
            "mtime": os.path.getmtime(path),
        })

    items.sort(key=lambda it: it["mtime"], reverse=True)
    return items


def load_game_result_rows(path):
    """One saved game's rows as plain dicts (already rank-ordered, the
    order they were written in), for the Past Results screen's detail
    view."""
    with open(path, "r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def results_dir():
    """Where saved game-results CSVs live on disk - see the export
    plan in past_results_screen.py's docstring."""
    return _RESULTS_DIR


MIN_TIME_LIMIT = 15
MAX_TIME_LIMIT = 90
DEFAULT_TIME_LIMIT = 20


def question_time_limit(question):
    """A question's answer timer in seconds, clamped to 15-90; older
    questions saved without one get the 20 s default."""
    try:
        value = int(round(float((question or {}).get("time_limit", DEFAULT_TIME_LIMIT))))
    except (TypeError, ValueError, OverflowError):
        value = DEFAULT_TIME_LIMIT
    return max(MIN_TIME_LIMIT, min(MAX_TIME_LIMIT, value))
