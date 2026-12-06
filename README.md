# Trivial Raspberry

A Kahoot-style quiz game. The host runs a Pygame app (Windows or Raspberry Pi);
players join from their phones in a browser by scanning a QR code or typing the
join address shown in the lobby. Phones and host must be on the same network.

## Quick start

```
python main.py
```

Requires Python 3.11 or newer. Phones and the host must be on the same Wi-Fi
(or use online play, below).

## Installation and setup

### Windows

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### Raspberry Pi

```
git clone <your-repo-url> trivial-raspberry
cd trivial-raspberry
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

If pygame-ce or pillow fail to install, install the system libraries first:
`sudo apt install python3-dev libsdl2-dev libjpeg-dev zlib1g-dev`.

### Dependencies

`requirements.txt` lists everything: pygame-ce (host window), FastAPI + uvicorn +
websockets (phone web server), qrcode and pillow (join QR code, pictures),
better-profanity (name filter), openpyxl and pdfplumber (quiz import/export).

### First run

The `quiz_app/data/` folder (quizzes, settings, results, images) is created
automatically. Nothing else needs configuring to play on the same Wi-Fi.

## Deployment (running a game night)

1. Run `python main.py` on the host machine (laptop or Raspberry Pi) and
   connect it to the same Wi-Fi as the players.
2. Choose HOST, pick a quiz, and press HOST SELECTED QUIZ. The lobby shows a
   room code, a QR code and the join address. Players scan the QR code (or type
   the address) on their phones. No app install is needed on the phones.
3. Press START GAME once everyone has joined.
4. If the Wi-Fi blocks devices from talking to each other (common on campus or
   guest networks), use online play (below).
5. Allow the app through the Windows firewall when asked on first run, or
   players on the same Wi-Fi won't be able to connect.

For an always-on setup, run the app on a Raspberry Pi connected to a screen
and update it with the steps under "Updating the Pi".

## Backend configuration

The phone side is a small FastAPI server that starts when you host a game.
There are no environment variables or config files to edit; everything is a
setting in the app or a plain text file.

| Item | Value / where |
|---|---|
| Player server | port **8765**, started per game (join page and `/ws` websocket) |
| Admin server | port **8766**, always running: results downloads at `/`, quiz import/export at `/quizzes` |
| Settings | the gear on the Start screen; saved to `quiz_app/data/settings.json` |
| Text size | small / medium / large |
| High contrast | on / off |
| Music and volume | on / off, 0-100 |
| Online play | on = players can join from any network through a free Cloudflare tunnel; off = same Wi-Fi only |
| Time limit per question | 15-90 s, default 20 s (set per question in the editor) |
| Answers per question | 2-4 |
| Player names | up to 20 characters, filtered (see below) |
| Name filter | `quiz_app/data/name_blacklist.txt` (extra blocked words) and `name_whitelist.txt` (allowed words), one per line, `#` comments, picked up without a restart |
| Quizzes | `quiz_app/data/quizzes.json` (a `.bak` copy is kept) |
| Results | `quiz_app/data/results/*.csv`, one file per game |
| Pictures, imports, exports | `quiz_app/data/images/`, `import/`, `exports/` |
| Log | `quiz_app/data/server.log` |

### Online play (optional)

Online play uses Cloudflare's free `cloudflared` program. Install it once:
`winget install --id Cloudflare.cloudflared` on Windows, or download the arm64
build from github.com/cloudflare/cloudflared/releases on a Raspberry Pi, or put
the program in the project's `tools/` folder. If it isn't installed or there is
no internet, the game carries on with the local Wi-Fi address. No Cloudflare
account is needed.

### Ports

Open or allow TCP **8765** (players) and **8766** (admin page) on the host's
firewall for same-Wi-Fi play. Online play needs no open ports.

## Scoring

Scoring is speed based, like Kahoot.

- **Correct answer:** 500-1000 points. 1000 for an instant answer, falling in a
  straight line to 500 when time runs out.
- **Wrong or missing answer:** 0 points, and it breaks the player's streak.
- Players are ranked by total score. The final standings are saved as a CSV
  (`quiz_name, played_at, rank, name, score, correct, total_questions, avatar_id`).

### Power-ups and bonuses

These apply automatically; players see the points added after each question.

| Bonus | When it applies | Reward |
|---|---|---|
| **Streak** | 3 or more correct answers in a row | +100 at 3, then +50 per further answer (4: +150, 5: +200, 6: +250), capped at +300 from 7 in a row |
| **Comeback** | A correct answer right after 3 or more wrong or missed answers in a row | +50 after 3 misses, +100 after 4, +150 after 5 or more |
| **Underdog** | A correct answer from a player in the bottom third of the standings (needs 3+ players; ties never count as underdogs) | +10% of the speed points |
| **Dethroned** | The clear leader is on a 4+ streak and misses a question | The points they would have earned are split evenly among players on a 3+ question losing streak who got that question right |
| **Final rounds** | The last 2 questions of a quiz with 3 or more questions | Everything earned on them is doubled, bonuses included |

Example: in a 10-question quiz, a player on a 5-answer streak who answers
question 9 correctly with 60% of the time left earns (800 speed + 200 streak)
x 2 = 2000 points.

## Updating the Pi

On the laptop: `git add -A`, `git commit -m "message"`, `git push`.
On the Pi: `git pull`, then restart the app.

## Pictures

A question can have one optional picture, shown above the answers on the host
screen only (players' phones don't show pictures). In the question editor click
the PICTURE box and choose a file, or drag a picture onto the window (on a Pi
without a file dialog, dragging is the way). Pictures are shrunk to at most
1280x720 and stored in `quiz_app/data/images/`. A quiz's thumbnail in the Edit
list is its first question's picture.

## Importing and exporting quizzes

From the Start screen choose CREATE, then IMPORT / EXPORT.

**Import** accepts three kinds of file:

- **Kahoot! quiz details PDF** - the page Kahoot! lets you print or save for a
  kahoot. Multiple-choice and true/false questions are imported with their
  correct answers. Puzzle, slider, poll, type-answer and other question types
  are skipped (a note says which), and pictures and time limits are not in the
  PDF, so imported questions use the default time limit. Each question's picture and the
  quiz's cover picture are imported (true/false questions' stock icons are not).
- **Spreadsheet (.xlsx)** - one row per question with the columns `Question`,
  `Answer 1` to `Answer 4`, `Time limit (sec)` and `Correct answer(s)` (the
  number of the right answer, 1-4). Kahoot!'s spreadsheet layout works too.
- **.json** - a quiz exported from this app (without pictures).
- **.zip** - a quiz exported from this app with its pictures.

Get a file in by dragging it onto the app window, copying it into
`quiz_app/data/import/`, or opening the address shown at the bottom of the
screen (`/quizzes` on the admin server) in a browser on the same WiFi and
uploading it there. A preview shows how many questions were found and anything
that was skipped or changed before you confirm.

**Export** saves a quiz as `.xlsx`, `.json` or `.zip` into `quiz_app/data/exports/`
(only `.zip` carries pictures);
the same `/quizzes` web page also offers each quiz as a download.

## Data is per machine

`quiz_app/data/` (quizzes, settings, saved game results) is not tracked by Git.
Each machine keeps its own, and the folder is created automatically on first
run. To move a quiz between machines, export it and import it on the other machine (see above), or copy `quiz_app/data/quizzes.json` by hand.
This also means `git pull` never overwrites quizzes made on the Pi.

## Layout

- `main.py` - entry point
- `quiz_app/` - host app, screens, UI widgets, and the phone web server (`server.py`)
- `quiz_app/assets/` - avatars, fonts, images
- `tools/avatar_gen/` - scripts that generate the avatar images
