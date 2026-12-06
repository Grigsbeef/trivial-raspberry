"""
Importing and exporting quizzes - no pygame in here, so it can be
used from the in-app screen, the web page (admin_server.py) and tests.

Import understands three kinds of file (picked by file extension):

  .json  a quiz saved by this app's export, a whole quizzes.json, or
         {"quizzes": [...]}
  .xlsx  a spreadsheet with one row per question. Columns are found by
         their header text, so Kahoot's own spreadsheet layout works too:
         Question | Answer 1 .. Answer 4 | Time limit (sec) | Correct answer(s)
  .zip   a quiz exported with its pictures (quiz.json + images/)
  .pdf   the "Details" page Kahoot! lets you print/save for a kahoot.
         Question text and answers are read from the PDF's text; the
         green tick / red cross beside each answer is a drawing (not
         text), so it is found by its position and colour.

Everything comes back as an ImportResult: the quizzes (already in this
app's shape, not yet saved) plus a list of plain-English warnings about
anything that had to be skipped or changed. Anything that makes the
whole file unusable raises QuizImportError with a message fit to show
the host.
"""

import io
import json
import os
import re
import zipfile
from dataclasses import dataclass, field

from . import storage

MAX_IMPORT_BYTES = 20 * 1024 * 1024
MAX_PDF_PAGES = 200
MAX_QUESTIONS = 500
SUPPORTED_EXTENSIONS = (".pdf", ".xlsx", ".json", ".zip")
EXPORT_FORMATS = ("json", "xlsx", "zip")
_MAX_ZIP_ENTRIES = 600
_MAX_ZIP_TOTAL = 80 * 1024 * 1024
_PENDING = "pending:"

XLSX_HEADERS = ["Question", "Answer 1", "Answer 2", "Answer 3", "Answer 4",
                "Time limit (sec)", "Correct answer(s)"]


class QuizImportError(Exception):
    """The file could not be turned into a quiz; str(e) is shown to the host."""


@dataclass
class ImportResult:
    quizzes: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    source: str = ""
    pending_images: dict = field(default_factory=dict)   # "pending:N" -> picture bytes, saved on import

    @property
    def question_count(self):
        return sum(len(q["questions"]) for q in self.quizzes)

    @property
    def image_count(self):
        return sum(1 for q in self.quizzes for x in q["questions"] if x.get("image"))

    def add_image(self, data):
        """Hold a picture until the import is confirmed; returns the
        placeholder name stored on the question meanwhile."""
        token = f"{_PENDING}{len(self.pending_images)}"
        self.pending_images[token] = data
        return token


def _clean(text):
    return " ".join(str(text).split())


class _Collector:
    """Builds questions for one quiz and remembers what it had to drop."""

    def __init__(self, warnings):
        self.questions = []
        self.warnings = warnings
        self._time_changed = 0
        self._dupes = 0

    def add(self, label, text, answers, correct, time_limit=None, image=None):
        text = _clean(text)
        answers = [_clean(a) for a in answers if a is not None and _clean(a) != ""]
        if not text:
            self.warnings.append(f"{label}: skipped - no question text.")
            return
        if len(answers) < storage.MIN_ANSWERS:
            self.warnings.append(f"{label}: skipped - needs at least 2 answers.")
            return
        if len(answers) > storage.MAX_ANSWERS:
            self.warnings.append(f"{label}: only the first {storage.MAX_ANSWERS} answers were kept.")
            answers = answers[:storage.MAX_ANSWERS]
        if not correct:
            self.warnings.append(f"{label}: skipped - no correct answer could be found.")
            return
        if len(correct) > 1:
            self.warnings.append(
                f"{label}: has {len(correct)} correct answers; this app allows one, so the first was kept.")
        idx = correct[0]
        if not 0 <= idx < len(answers):
            self.warnings.append(f"{label}: skipped - the correct answer is not one of the answers.")
            return
        q = {"text": text, "answers": answers, "correct_index": idx}
        if image:
            q["image"] = image
        if time_limit is not None:
            try:
                t = int(round(float(time_limit)))
            except (TypeError, ValueError):
                t = None
            if t is not None:
                clamped = max(storage.MIN_TIME_LIMIT, min(storage.MAX_TIME_LIMIT, t))
                if clamped != t:
                    self._time_changed += 1
                q["time_limit"] = clamped
        if storage.has_duplicate_answers(answers):
            self._dupes += 1
        self.questions.append(q)

    def finish(self):
        if self._time_changed:
            self.warnings.append(
                f"{self._time_changed} time limit(s) were outside {storage.MIN_TIME_LIMIT}-"
                f"{storage.MAX_TIME_LIMIT} s and were adjusted.")
        if self._dupes:
            self.warnings.append(f"{self._dupes} question(s) have two identical answers - worth a look.")
        return self.questions


def _make_quiz(name, questions):
    name = _clean(name) or storage.DEFAULT_QUIZ_NAME
    return {"name": name, "questions": questions}


def _name_from_path(path):
    base = os.path.splitext(os.path.basename(path))[0]
    return _clean(base.replace("_", " ")) or storage.DEFAULT_QUIZ_NAME


# --------------------------------------------------------------- JSON

def _read_json_file(path):
    try:
        with open(path, "rb") as f:
            return json.loads(f.read().decode("utf-8-sig"))
    except (OSError, ValueError, UnicodeDecodeError) as e:
        raise QuizImportError(f"That file isn't valid JSON ({e.__class__.__name__}).")


def _local_image_reader(name):
    """Picture bytes for `name` from this machine's own pictures folder."""
    path = storage.image_path(name)
    if not path:
        return None
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def _quizzes_from_data(data, source, default_name, image_reader):
    if isinstance(data, dict) and isinstance(data.get("quizzes"), list):
        data = data["quizzes"]
    elif isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        raise QuizImportError("That JSON file doesn't contain a quiz.")
    result = ImportResult(source=source)
    missing = 0

    def picture(name):
        nonlocal missing
        if not isinstance(name, str) or not name:
            return None
        blob = image_reader(name) if image_reader else None
        if blob is None:
            missing += 1
            return None
        return result.add_image(blob)

    for n, raw in enumerate(data, 1):
        if not isinstance(raw, dict) or not isinstance(raw.get("questions"), list):
            result.warnings.append(f"Entry {n} is not a quiz and was skipped.")
            continue
        name = raw.get("name") or default_name
        col = _Collector(result.warnings)
        for i, q in enumerate(raw["questions"], 1):
            if not isinstance(q, dict) or not isinstance(q.get("answers"), list):
                result.warnings.append(f"{name} question {i}: skipped - not a question.")
                continue
            try:
                idx = int(q.get("correct_index", 0))
            except (TypeError, ValueError):
                idx = -1
            answers = [a if isinstance(a, str) else str(a) for a in q["answers"]]
            # blank answers shift positions, so work out the index on the cleaned list
            kept = [j for j, a in enumerate(answers) if _clean(a)]
            new_idx = kept.index(idx) if idx in kept else -1
            col.add(f"{name} question {i}", q.get("text", ""),
                    [answers[j] for j in kept], [new_idx] if new_idx >= 0 else [],
                    q.get("time_limit"), image=picture(q.get("image")))
        qs = col.finish()
        if qs:
            quiz = _make_quiz(name, qs)
            cover = picture(raw.get("image"))
            if cover:
                quiz["image"] = cover
            result.quizzes.append(quiz)
        else:
            result.warnings.append(f"{name}: no usable questions, skipped.")
    if missing:
        result.warnings.append(
            f"{missing} picture(s) in the file weren't available and were left out "
            f"(export as .zip to carry pictures between machines).")
    return result


def import_json(path):
    data = _read_json_file(path)
    return _quizzes_from_data(data, os.path.basename(path), _name_from_path(path), _local_image_reader)


def import_zip(path):
    """A .zip made by this app's export: quiz.json plus images/<name>."""
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise QuizImportError("That doesn't look like a valid .zip file.")
    with zf:
        infos = zf.infolist()
        if len(infos) > _MAX_ZIP_ENTRIES or sum(i.file_size for i in infos) > _MAX_ZIP_TOTAL:
            raise QuizImportError("That .zip is too large to import.")
        names = {i.filename: i for i in infos if not i.is_dir()}
        jname = "quiz.json" if "quiz.json" in names else next(
            (n for n in names if n.lower().endswith(".json") and "/" not in n), None)
        if jname is None:
            raise QuizImportError("That .zip has no quiz.json inside.")
        try:
            data = json.loads(zf.read(jname).decode("utf-8-sig"))
        except (ValueError, UnicodeDecodeError):
            raise QuizImportError("The quiz.json inside that .zip isn't valid.")

        def reader(name):
            base = os.path.basename(str(name))
            info = names.get("images/" + base)
            if info is None or base != name or info.file_size > 10 * 1024 * 1024:
                return None
            return zf.read(info)

        return _quizzes_from_data(data, os.path.basename(path), _name_from_path(path), reader)


# --------------------------------------------------------------- XLSX

def _col_map(header_cells):
    """Header text -> column index. Matching is by prefix, so Kahoot's
    'Answer 1 - max 75 characters' counts as 'Answer 1'."""
    cols = {}
    for i, cell in enumerate(header_cells):
        h = _clean(cell or "").casefold()
        if not h:
            continue
        m = re.match(r"answer\s*([1-4])\b", h)
        if m:
            cols.setdefault(f"a{m.group(1)}", i)
        elif h.startswith("question"):
            cols.setdefault("q", i)
        elif h.startswith("time"):
            cols.setdefault("t", i)
        elif h.startswith("correct"):
            cols.setdefault("c", i)
    return cols


def _parse_correct(value, n_answers):
    """'2' / 2 / '1, 3' / 'Answer 2' -> zero-based indexes."""
    if value is None:
        return []
    nums = re.findall(r"\d+", str(value))
    out = []
    for s in nums:
        i = int(s) - 1
        if 0 <= i < n_answers and i not in out:
            out.append(i)
    return out


def import_xlsx(path):
    try:
        import openpyxl
    except ImportError:
        raise QuizImportError("Spreadsheet import needs the 'openpyxl' package (pip install openpyxl).")
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as e:
        raise QuizImportError(f"That doesn't look like a valid .xlsx file ({e.__class__.__name__}).")
    result = ImportResult(source=os.path.basename(path))
    title = None
    try:
        for ws in wb.worksheets:
            rows = list(ws.iter_rows(values_only=True, max_row=MAX_QUESTIONS + 40))
            hdr = None
            for r, row in enumerate(rows[:40]):
                cols = _col_map(row)
                if "q" in cols and "a1" in cols and "a2" in cols:
                    hdr, cmap = r, cols
                    break
                if title is None and row and row[0] and str(row[0]).casefold().startswith("quiz name"):
                    title = _clean(str(row[0]).split(":", 1)[-1]) or None
            if hdr is None:
                continue
            name = title or (ws.title if len(wb.worksheets) > 1 else _name_from_path(path))
            col = _Collector(result.warnings)
            for r in range(hdr + 1, len(rows)):
                row = rows[r]

                def cell(key):
                    i = cmap.get(key)
                    return row[i] if i is not None and i < len(row) else None
                if not _clean(cell("q") or ""):
                    continue
                answers = [cell(f"a{k}") for k in range(1, 5)]
                # keep positions until the correct answer is resolved
                present = [j for j, a in enumerate(answers) if a is not None and _clean(a) != ""]
                correct_raw = _parse_correct(cell("c"), 4)
                correct = [present.index(j) for j in correct_raw if j in present]
                col.add(f"{name} row {r + 1}", cell("q"), [answers[j] for j in present], correct, cell("t"))
            qs = col.finish()
            if qs:
                result.quizzes.append(_make_quiz(name, qs))
    finally:
        wb.close()
    if not result.quizzes:
        raise QuizImportError(
            "No questions found. The spreadsheet needs a header row with 'Question', 'Answer 1', "
            "'Answer 2', ... and 'Correct answer(s)' columns.")
    return result


# ---------------------------------------------------------------- PDF

# Kahoot's four answer-tile colours (RGB 0-1, as the PDF stores them) and
# the tick / cross drawn beside each answer on the Details page.
_TILE_COLORS = {
    "red": (0.8863, 0.1059, 0.2353),
    "blue": (0.0745, 0.4078, 0.8078),
    "yellow": (0.8471, 0.6196, 0.0),
    "green": (0.149, 0.5373, 0.0471),
}
_TICK_COLOR = (0.4, 0.749, 0.2235)
_CROSS_COLOR = (1.0, 0.2, 0.3333)
_SUPPORTED_TYPES = {"quiz", "true or false"}
_HEADER_RE = re.compile(r"^(\d+)\s*-\s*(.+?)\s*$")


def _close(color, target, tol=0.04):
    try:
        return len(color) == 3 and all(abs(c - t) <= tol for c, t in zip(color, target))
    except TypeError:
        return False


def _page_items(page, offset):
    """(text lines, tiles, ticks, crosses, pictures) for one page, y shifted by
    offset so questions that run across a page break stay in one coordinate
    space."""
    lines = []
    for ln in page.extract_text_lines(layout=False, strip=True, return_chars=False):
        if ln["top"] < 28 or ln["bottom"] > page.height - 28:
            continue
        lines.append({"x0": ln["x0"], "top": ln["top"] + offset, "bottom": ln["bottom"] + offset,
                      "text": _clean(ln["text"])})
    tiles, ticks, crosses = [], [], []
    for o in page.curves + page.rects:
        col = o.get("non_stroking_color")
        w, h = o["x1"] - o["x0"], o["bottom"] - o["top"]
        if not o.get("fill") or col is None:
            continue
        item = {"x0": o["x0"], "x1": o["x1"], "top": o["top"] + offset, "bottom": o["bottom"] + offset}
        if 12 <= w <= 22 and 12 <= h <= 22 and o["x0"] < page.width * 0.2:
            for name, c in _TILE_COLORS.items():
                if _close(col, c):
                    item["color"] = name
                    tiles.append(item)
                    break
        elif 6 <= w <= 14 and 6 <= h <= 14 and o["x0"] > page.width * 0.7:
            if _close(col, _TICK_COLOR):
                ticks.append(item)
            elif _close(col, _CROSS_COLOR):
                crosses.append(item)
    pictures = []
    for im in page.images:
        w, h = im["x1"] - im["x0"], im["bottom"] - im["top"]
        if w >= 40 and h >= 30:                   # skip icons and thin rules
            pictures.append({"x0": im["x0"], "x1": im["x1"], "top": im["top"] + offset,
                             "bottom": im["bottom"] + offset, "page": page,
                             "box": (im["x0"], im["top"], im["x1"], im["bottom"]),
                             "src_w": (im.get("srcsize") or (0, 0))[0]})
    return lines, tiles, ticks, crosses, pictures


def _render_picture(pic):
    """The picture's area of its page as PNG bytes (None if it can't be drawn)."""
    page = pic["page"]
    x0, top, x1, bottom = pic["box"]
    box = (max(0, x0), max(0, top), min(page.width, x1), min(page.height, bottom))
    try:
        width_pt = max(1.0, box[2] - box[0])
        # draw at the picture's own pixel size (not the PDF's small on-page size)
        dpi = max(150, min(500, int(pic.get("src_w", 0) / (width_pt / 72)))) if pic.get("src_w") else 300
        im = page.crop(box).to_image(resolution=dpi).original
        buf = io.BytesIO()
        im.convert("RGB").save(buf, "PNG")
        return buf.getvalue()
    except Exception:
        return None


def import_pdf(path):
    try:
        import pdfplumber
    except ImportError:
        raise QuizImportError("PDF import needs the 'pdfplumber' package (pip install pdfplumber).")
    try:
        pdf = pdfplumber.open(path)
    except Exception as e:
        raise QuizImportError(f"That doesn't look like a readable PDF ({e.__class__.__name__}).")
    with pdf:
        try:
            if len(pdf.pages) > MAX_PDF_PAGES:
                raise QuizImportError(f"That PDF has {len(pdf.pages)} pages - the limit is {MAX_PDF_PAGES}.")
            lines, tiles, ticks, crosses, pics = [], [], [], [], []
            for n, page in enumerate(pdf.pages):
                a, b, c, d, e = _page_items(page, n * 2000)
                lines += a; tiles += b; ticks += c; crosses += d; pics += e
        except QuizImportError:
            raise
        except Exception as e:
            raise QuizImportError(f"That doesn't look like a readable PDF ({e.__class__.__name__}).")
        return _pdf_to_result(path, lines, tiles, ticks, crosses, pics)


def _pdf_to_result(path, lines, tiles, ticks, crosses, pics):
    lines.sort(key=lambda l: (l["top"], l["x0"]))
    headers = [(i, l) for i, l in enumerate(lines)
               if _HEADER_RE.match(l["text"]) and _HEADER_RE.match(l["text"]).group(2).strip().casefold()
               in _KNOWN_TYPE_LABELS]
    if not headers:
        raise QuizImportError(
            "This doesn't look like a Kahoot! quiz details PDF (no numbered questions were found).")

    # Title: the line after the 'Kahoot' logo text, before the description.
    title = None
    for j, l in enumerate(lines[:headers[0][0]]):
        if l["text"].casefold() == "kahoot" and j + 1 < len(lines):
            title = lines[j + 1]["text"]
            break
    if not title:
        title = _name_from_path(path)

    result = ImportResult(source=os.path.basename(path))
    col = _Collector(result.warnings)
    skipped_types = {}
    tf_pictures = False
    for h, (idx, head) in enumerate(headers):
        num, qtype = _HEADER_RE.match(head["text"]).groups()
        qtype_key = qtype.strip().casefold()
        end_idx = headers[h + 1][0] if h + 1 < len(headers) else len(lines)
        top, bottom = head["bottom"], (lines[end_idx]["top"] if end_idx < len(lines) else float("inf"))
        label = f"Question {num}"
        if qtype_key not in _SUPPORTED_TYPES:
            skipped_types.setdefault(qtype.strip(), []).append(num)
            continue
        block = [l for l in lines[idx + 1:end_idx]]
        q_tiles = sorted([t for t in tiles if top <= t["top"] < bottom], key=lambda t: t["top"])
        if len(q_tiles) < 2:
            result.warnings.append(f"{label}: skipped - couldn't find its answers.")
            continue
        first_tile_top = q_tiles[0]["top"]
        qlines = [l for l in block if l["bottom"] <= first_tile_top + 2]
        if qlines and qlines[0]["text"].casefold() == qtype_key:
            qlines = qlines[1:]          # the small 'Quiz' / 'True or false' tag
        text = " ".join(l["text"] for l in qlines)
        answers, correct = [], []
        for k, t in enumerate(q_tiles):
            lo = t["top"] - 4
            hi = q_tiles[k + 1]["top"] - 4 if k + 1 < len(q_tiles) else bottom
            band = [l for l in block if lo <= (l["top"] + l["bottom"]) / 2 <= max(hi, t["bottom"] + 4)
                    and l["x0"] >= t["x1"] - 1 and l["top"] >= first_tile_top - 4]
            answers.append(" ".join(l["text"] for l in band))
            cy = (t["top"] + t["bottom"]) / 2
            if any(lo <= (m["top"] + m["bottom"]) / 2 <= max(hi, t["bottom"] + 4) and abs(
                    (m["top"] + m["bottom"]) / 2 - cy) < 14 for m in ticks):
                correct.append(k)
        # the question's picture: sits between its header and its first answer
        token = None
        mine = [p for p in pics if top <= p["top"] and p["bottom"] <= first_tile_top + 4]
        if mine:
            if qtype_key == "true or false":
                tf_pictures = True          # Kahoot's stock true/false icon, not the author's picture
            else:
                data = _render_picture(max(mine, key=lambda p: (p["x1"] - p["x0"]) * (p["bottom"] - p["top"])))
                if data:
                    token = result.add_image(data)
        # drop tiles whose answer text is blank (shouldn't happen) while keeping positions
        keep = [k for k, a in enumerate(answers) if a.strip()]
        col.add(label, text, [answers[k] for k in keep], [keep.index(k) for k in correct if k in keep],
                image=token)
    for qtype, nums in skipped_types.items():
        result.warnings.append(
            f"{qtype} question(s) {', '.join(nums)} skipped - this app only supports multiple-choice "
            f"and true/false questions.")
    qs = col.finish()
    if not qs:
        raise QuizImportError("No importable questions were found in that PDF.")
    notes = ["Kahoot! time limits aren't in the PDF, so questions use the default time limit."]
    if tf_pictures:
        notes.append("True/false questions' pictures were left out (Kahoot! uses a stock icon there).")
    result.warnings[0:0] = notes
    quiz = _make_quiz(title, qs)
    # cover picture: above the first question, left side of the page
    covers = [p for p in pics if p["top"] < headers[0][1]["top"]]
    if covers:
        data = _render_picture(min(covers, key=lambda p: p["top"]))
        if data:
            quiz["image"] = result.add_image(data)
    result.quizzes.append(quiz)
    return result


_KNOWN_TYPE_LABELS = {
    "quiz", "true or false", "puzzle", "type answer", "slider", "poll", "word cloud",
    "open-ended", "open ended", "drop pin", "brainstorm", "drop-pin", "multiple select",
}


# ------------------------------------------------------------- driver

def import_file(path):
    """Read `path` (by extension) into an ImportResult; raises QuizImportError."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise QuizImportError("Unsupported file type - use a .pdf, .xlsx or .json file.")
    try:
        size = os.path.getsize(path)
    except OSError:
        raise QuizImportError("That file can't be read.")
    if size > MAX_IMPORT_BYTES:
        raise QuizImportError("That file is over 20 MB - too large to import.")
    result = {".pdf": import_pdf, ".xlsx": import_xlsx, ".json": import_json, ".zip": import_zip}[ext](path)
    if not result.quizzes:
        raise QuizImportError("No usable questions were found in that file.")
    return result


def save_import(result):
    """Save every quiz in `result`; returns the names they were saved under
    (a clash with an existing quiz becomes 'Name (2)')."""
    failed = 0

    def store(name):
        nonlocal failed
        if name not in result.pending_images:
            return None
        try:
            return storage.save_image_bytes(result.pending_images[name])
        except ValueError:
            failed += 1
            return None

    names = []
    for quiz in result.quizzes:
        for key_holder in [quiz] + quiz["questions"]:
            token = key_holder.pop("image", None)
            if token:
                saved = store(token)
                if saved:
                    key_holder["image"] = saved
        names.append(storage.save_quiz(quiz))
    if failed:
        result.warnings.append(f"{failed} picture(s) couldn't be saved and were left out.")
    return names


# ------------------------------------------------------------- export

def _safe_filename(name):
    return storage._slugify(name)


def _strip_images(q):
    q = dict(q)
    q.pop("image", None)
    q["questions"] = [{k: v for k, v in x.items() if k != "image"} for x in q["questions"]]
    return q


def export_json_bytes(quiz):
    """Plain JSON without pictures (their files stay on this machine) -
    use the .zip export to carry pictures along."""
    q = _strip_images(storage.normalize_quiz(quiz))
    return json.dumps(q, indent=2, ensure_ascii=False).encode("utf-8")


def export_zip_bytes(quiz):
    q = storage.normalize_quiz(quiz)
    used = [n for n in [q.get("image")] + [x.get("image") for x in q["questions"]] if storage.image_path(n)]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("quiz.json", json.dumps(q, indent=2, ensure_ascii=False))
        for name in dict.fromkeys(used):
            zf.write(storage.image_path(name), "images/" + name)
    return buf.getvalue()


def export_xlsx_bytes(quiz):
    import io
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    q = storage.normalize_quiz(quiz)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Quiz"
    ws["A1"] = f"Quiz name: {q['name']}"
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(XLSX_HEADERS)
    for c in ws[3]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="552B9A")
        c.alignment = Alignment(vertical="center", wrap_text=True)
    for question in q["questions"]:
        answers = list(question["answers"]) + [""] * (4 - len(question["answers"]))
        row = [question["text"]] + answers[:4] + [storage.question_time_limit(question),
                                                    question["correct_index"] + 1]
        ws.append(row)
        for c in ws[ws.max_row]:
            if isinstance(c.value, str):
                c.data_type = "s"   # plain text, never a formula (a question may start with "=")
    for col, width in zip("ABCDEFG", (60, 28, 28, 28, 28, 16, 18)):
        ws.column_dimensions[col].width = width
    for r in ws.iter_rows(min_row=4):
        for c in r:
            c.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "A4"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_bytes(quiz, fmt):
    if fmt == "json":
        return export_json_bytes(quiz)
    if fmt == "xlsx":
        return export_xlsx_bytes(quiz)
    if fmt == "zip":
        return export_zip_bytes(quiz)
    raise ValueError(f"unknown export format {fmt!r}")


def export_filename(quiz, fmt):
    return f"{_safe_filename(quiz.get('name'))}.{fmt}"


def export_to_folder(quiz, fmt, folder):
    """Write the quiz into `folder` (created if needed) without overwriting
    anything already there; returns the path written."""
    os.makedirs(folder, exist_ok=True)
    base, ext = os.path.splitext(export_filename(quiz, fmt))
    path, n = os.path.join(folder, base + ext), 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{base}_{n}{ext}")
        n += 1
    with open(path, "wb") as f:
        f.write(export_bytes(quiz, fmt))
    return path
