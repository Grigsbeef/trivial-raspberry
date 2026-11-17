"""
Blocks inappropriate player names.

Uses the open-source `better-profanity` package (MIT licence,
https://github.com/snguyenthanh/better_profanity) and its bundled
profanity word list. It matches whole words, so innocent names like
"Scunthorpe" or "Assassin" pass, and it sees through common character
swaps ("sh1t", "a55hole", "@ss"). On top of that we also catch names
spelled out with separators ("f u c k", "f.u.c.k") and "!" used as an "i".

The host can tune it with two optional plain-text files in
quiz_app/data/ (one word per line, "#" starts a comment, case ignored):
    name_blacklist.txt   extra words to block
    name_whitelist.txt   words the stock list wrongly blocks (allow them)

If the package isn't installed the filter is switched off (names are
still cleaned, just not screened) - install it with
`pip install -r requirements.txt`.
"""

import os
import re

try:
    from better_profanity import Profanity
except ImportError:             # pragma: no cover - depends on the install
    Profanity = None

_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
BLACKLIST_PATH = os.path.join(_DATA_DIR, "name_blacklist.txt")
WHITELIST_PATH = os.path.join(_DATA_DIR, "name_whitelist.txt")

_SPELLED_OUT = re.compile(r"^\w(?:[\W_]+\w){2,}$")      # f u c k, f.u.c.k, f_u_c_k
_checker = None
_checker_stamp = None


def available():
    return Profanity is not None


def _read_words(path):
    words = []
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            for line in f:
                line = line.split("#", 1)[0].strip().lower()
                if line:
                    words.append(line)
    except OSError:
        pass
    return words


def _stamp():
    out = []
    for p in (BLACKLIST_PATH, WHITELIST_PATH):
        try:
            out.append(os.path.getmtime(p))
        except OSError:
            out.append(None)
    return tuple(out)


def _get_checker():
    """The configured checker, rebuilt if the host edited either list file."""
    global _checker, _checker_stamp
    if Profanity is None:
        return None
    stamp = _stamp()
    if _checker is None or stamp != _checker_stamp:
        c = Profanity()
        c.load_censor_words(custom_words=_read_words(BLACKLIST_PATH) or None,
                            whitelist_words=_read_words(WHITELIST_PATH) or None)
        _checker, _checker_stamp = c, stamp
    return _checker


def is_name_blocked(name):
    """True if `name` should be refused as inappropriate."""
    checker = _get_checker()
    if checker is None or not isinstance(name, str) or not name.strip():
        return False
    variants = {name, name.replace("!", "i").replace("|", "i")}
    stripped = name.strip()
    if _SPELLED_OUT.match(stripped):
        variants.add(re.sub(r"[\W_]+", "", stripped))
    return any(checker.contains_profanity(v) for v in variants)
