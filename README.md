# Trivial Raspberry

A Kahoot-style quiz game. The host runs a Pygame app (Windows or Raspberry Pi);
players join from their phones in a browser by scanning a QR code or typing the
join address shown in the lobby. Phones and host must be on the same network.

## Run

```
python main.py
```

Requires Python 3.11 or newer.

## Setup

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

## Updating the Pi

On the laptop: `git add -A`, `git commit -m "message"`, `git push`.
On the Pi: `git pull`, then restart the app.

## Data is per machine

`quiz_app/data/` (quizzes, settings, saved game results) is not tracked by Git.
Each machine keeps its own, and the folder is created automatically on first
run. To move a quiz between machines, copy `quiz_app/data/quizzes.json` by hand.
This also means `git pull` never overwrites quizzes made on the Pi.

## Layout

- `main.py` - entry point
- `quiz_app/` - host app, screens, UI widgets, and the phone web server (`server.py`)
- `quiz_app/assets/` - avatars, fonts, images
- `tools/avatar_gen/` - scripts that generate the avatar images
