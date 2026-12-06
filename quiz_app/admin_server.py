"""
A tiny, always-on local web server so the host can pull saved game-
results CSVs off the Raspberry Pi from another device on the same
WiFi - a laptop, say - without any cable, USB drive, or screen-sharing
between the two machines. See quiz_app/storage.py's
save_game_results() for where these CSVs come from (written the
moment a hosted game ends) and quiz_app/screens/past_results_screen.py
for the in-app viewer, which shows this server's address (as text and
a QR code) so the host always knows where to point a browser.

Deliberately separate from quiz_app/server.py's GameServer: that one
only exists for the lifetime of a single hosted game (created in
HostScreen._host, stopped when the host leaves the Lobby) - it can't
be what "view the results later" is served from, since there might not
be a game running, or even a quiz loaded, when the host wants to pull
a week-old CSV. This server is started once in main.py, alongside the
Pygame app itself, and just keeps running - on its own port (8766,
next to GameServer's player-facing 8765), so the two can run side by
side without conflicting if a download happens to overlap with a live
game.

No join/scoring logic here at all - just two routes: a plain HTML page
listing every saved game (storage.list_game_results()), and a download
for any one of them, read straight off disk.
"""

import html
import os
import tempfile
import threading
from urllib.parse import quote

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

from . import quiz_io, storage
from .server import _local_ip

PORT = 8766

_PAGE_TEMPLATE = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trivial Raspberry - Saved Results</title>
<style>
  :root { --ink: #171717; --paper: #FAF9F5; --line: #C7C2B4; --muted: #8A8574; --accent: #552B9A; }
  * { box-sizing: border-box; }
  body {
    background: var(--paper); color: var(--ink); margin: 0; padding: 28px 20px;
    font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
  }
  .wrap { max-width: 640px; margin: 0 auto; }
  h1 { font-size: 20px; margin: 0 0 4px; }
  p.sub { color: var(--muted); font-size: 13px; margin: 0 0 24px; }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: left; padding: 12px; border-bottom: 1px solid var(--line); font-size: 14px; }
  th { font-size: 11px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); font-weight: 700; }
  td.empty { color: var(--muted); text-align: center; padding: 32px 0; }
  a.dl {
    color: #fff; background: var(--accent); border-radius: 8px; padding: 8px 14px;
    font-weight: 700; font-size: 13px; text-decoration: none; display: inline-block;
  }
</style>
</head>
<body>
<div class="wrap">
  <h1>Trivial Raspberry &mdash; Saved Results</h1>
  <p class="sub">Every hosted game's scoreboard, newest first. Tap a button to download its CSV. <a href="/quizzes">Import or export quizzes</a></p>
  <table>
    <thead><tr><th>Quiz</th><th>Played</th><th>Players</th><th></th></tr></thead>
    <tbody>
__ROWS__
    </tbody>
  </table>
</div>
</body>
</html>
"""


_QUIZ_PAGE = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Trivial Raspberry - Quizzes</title>
<style>
  :root { --ink: #171717; --paper: #FAF9F5; --line: #C7C2B4; --muted: #8A8574; --accent: #552B9A; }
  * { box-sizing: border-box; }
  body { background: var(--paper); color: var(--ink); margin: 0; padding: 28px 20px;
         font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }
  .wrap { max-width: 640px; margin: 0 auto; }
  h1 { font-size: 20px; margin: 0 0 4px; } h2 { font-size: 15px; margin: 32px 0 8px; }
  p.sub { color: var(--muted); font-size: 13px; margin: 0 0 16px; }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: left; padding: 12px; border-bottom: 1px solid var(--line); font-size: 14px; }
  th { font-size: 11px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); }
  td.empty { color: var(--muted); text-align: center; padding: 24px 0; }
  a.dl, button { color: #fff; background: var(--accent); border: 0; border-radius: 8px; padding: 8px 14px;
         font-weight: 700; font-size: 13px; text-decoration: none; display: inline-block; cursor: pointer; margin-right: 6px; }
  #out { margin-top: 16px; font-size: 14px; white-space: pre-wrap; }
  .err { color: #B42318; } .ok { color: #067647; }
</style>
</head>
<body>
<div class="wrap">
  <h1>Trivial Raspberry &mdash; Quizzes</h1>
  <p class="sub"><a href="/">Saved results</a></p>
  <h2>Import a quiz</h2>
  <p class="sub">Choose a Kahoot! quiz details PDF, a spreadsheet (.xlsx), or a .json or .zip quiz file. ZIP keeps pictures; JSON and XLSX do not.</p>
  <input type="file" id="f" accept=".pdf,.xlsx,.json,.zip">
  <div id="out"></div>
  <h2>Export a quiz</h2>
  <table>
    <thead><tr><th>Quiz</th><th>Questions</th><th></th></tr></thead>
    <tbody>
__ROWS__
    </tbody>
  </table>
</div>
<script>
document.getElementById('f').addEventListener('change', async (e) => {
  const file = e.target.files[0]; const out = document.getElementById('out');
  if (!file) return;
  out.className = ''; out.textContent = 'Importing...';
  try {
    const r = await fetch('/quizzes/import?filename=' + encodeURIComponent(file.name),
      { method: 'POST', body: file, headers: { 'X-Requested-With': 'fetch' } });
    const j = await r.json();
    if (j.ok) {
      out.className = 'ok';
      out.textContent = 'Imported: ' + j.saved.join(', ') + (j.warnings.length ? '\n\nNotes:\n- ' + j.warnings.join('\n- ') : '');
      setTimeout(() => location.reload(), 4000);
    } else { out.className = 'err'; out.textContent = j.error; }
  } catch (err) { out.className = 'err'; out.textContent = 'Upload failed.'; }
  e.target.value = '';
});
</script>
</body>
</html>
"""


def _render_quizzes_page():
    quizzes = storage.load_quizzes()
    if not quizzes:
        rows = '<tr><td class="empty" colspan="3">No quizzes yet.</td></tr>'
    else:
        rows = "\n".join(
            "<tr><td>{name}</td><td>{count}</td><td>"
            '<a class="dl" href="/quizzes/download?fmt=xlsx&amp;name={q}">XLSX</a>'
            '<a class="dl" href="/quizzes/download?fmt=json&amp;name={q}">JSON</a>'
            '<a class="dl" href="/quizzes/download?fmt=zip&amp;name={q}">ZIP</a></td></tr>'.format(
                name=html.escape(q["name"]), count=len(q["questions"]), q=quote(q["name"], safe=""))
            for q in quizzes
        )
    return _QUIZ_PAGE.replace("__ROWS__", rows)


def _render_page():
    games = storage.list_game_results()
    if not games:
        rows = '<tr><td class="empty" colspan="4">No games played yet.</td></tr>'
    else:
        rows = "\n".join(
            "<tr><td>{quiz}</td><td>{played}</td><td>{count}</td>"
            '<td><a class="dl" href="/download/{file}">Download CSV</a></td></tr>'.format(
                quiz=html.escape(g["quiz_name"]),
                played=html.escape(g["played_at"]),
                count=g["player_count"],
                file=html.escape(g["filename"]),
            )
            for g in games
        )
    return _PAGE_TEMPLATE.replace("__ROWS__", rows)


class AdminServer:
    """Started once, in main.py, for the whole life of the app - not
    per-game like GameServer. host/port stay fixed so the Past Results
    screen can show a stable address."""

    def __init__(self, port=PORT):
        self.port = port
        self.local_ip = _local_ip()

        self._server = None
        self._thread = None

        self.app = FastAPI()
        self._register_routes()

    def _register_routes(self):
        app = self.app

        @app.get("/", response_class=HTMLResponse)
        async def index():
            return _render_page()

        @app.get("/quizzes", response_class=HTMLResponse)
        async def quizzes_page():
            return _render_quizzes_page()

        @app.get("/quizzes/download")
        async def quiz_download(name: str, fmt: str):
            if fmt not in quiz_io.EXPORT_FORMATS:
                raise HTTPException(status_code=404)
            quiz = next((q for q in storage.load_quizzes() if q["name"] == name), None)
            if quiz is None:
                raise HTTPException(status_code=404)
            media = {"json": "application/json", "zip": "application/zip",
                     "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}[fmt]
            return Response(
                quiz_io.export_bytes(quiz, fmt), media_type=media,
                headers={"Content-Disposition": f'attachment; filename="{quiz_io.export_filename(quiz, fmt)}"'})

        @app.post("/quizzes/import")
        async def quiz_import(request: Request, filename: str = "upload"):
            # The custom header makes this a "non-simple" request, so a web
            # page on another site can't trigger an import from a visitor's
            # browser (the browser's preflight check would refuse it).
            if request.headers.get("x-requested-with") != "fetch":
                return JSONResponse({"ok": False, "error": "Use the upload button on this page."}, 400)
            ext = os.path.splitext(os.path.basename(filename))[1].lower()
            if ext not in quiz_io.SUPPORTED_EXTENSIONS:
                return JSONResponse({"ok": False, "error": "Use a .pdf, .xlsx or .json file."}, 400)
            chunks, total = [], 0
            async for chunk in request.stream():
                total += len(chunk)
                if total > quiz_io.MAX_IMPORT_BYTES:
                    return JSONResponse({"ok": False, "error": "That file is over 20 MB."}, 413)
                chunks.append(chunk)
            tmp = tempfile.NamedTemporaryFile(suffix=ext, delete=False)
            try:
                with tmp:
                    tmp.write(b"".join(chunks))

                def work():
                    result = quiz_io.import_file(tmp.name)
                    return result, quiz_io.save_import(result)

                try:
                    result, saved = await run_in_threadpool(work)
                except quiz_io.QuizImportError as e:
                    return JSONResponse({"ok": False, "error": str(e)}, 400)
                except Exception as e:
                    return JSONResponse(
                        {"ok": False, "error": f"Unexpected problem: {e.__class__.__name__}"}, 500)
                return {"ok": True, "saved": saved, "warnings": result.warnings}
            finally:
                try:
                    os.unlink(tmp.name)
                except OSError:
                    pass

        @app.get("/download/{filename}")
        async def download(filename: str):
            # `filename` must be a bare basename that actually exists in
            # the results folder - this can't be tricked (e.g. "../..")
            # into serving some other file off the Pi.
            safe_name = os.path.basename(filename)
            if safe_name != filename or not safe_name.endswith(".csv"):
                raise HTTPException(status_code=404)
            path = os.path.join(storage.results_dir(), safe_name)
            if not os.path.isfile(path):
                raise HTTPException(status_code=404)
            return FileResponse(path, media_type="text/csv", filename=safe_name)

    def start(self):
        config = uvicorn.Config(self.app, host="0.0.0.0", port=self.port, log_level="warning")
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()

    def stop(self):
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout=2)
        self._server = None
        self._thread = None

    def url(self):
        return f"http://{self.local_ip}:{self.port}/"
