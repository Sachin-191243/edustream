from __future__ import annotations

import base64
import email
import hashlib
import hmac
import io
import json
import mimetypes
import os
import re
import secrets
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


class UploadedFile:
    def __init__(self, filename: str, content: bytes, content_type: str = "") -> None:
        self.filename = filename
        self.file = io.BytesIO(content)
        self.content_type = content_type
        self.value = content


class FormField:
    def __init__(self, value: str) -> None:
        self.value = value
        self.filename = None


class FormData:
    def __init__(self) -> None:
        self.fields: dict[str, str] = {}
        self.files: dict[str, UploadedFile] = {}

    def __contains__(self, key: str) -> bool:
        return key in self.files or key in self.fields

    def __getitem__(self, key: str) -> Any:
        if key in self.files:
            return self.files[key]
        if key in self.fields:
            return FormField(self.fields[key])
        raise KeyError(key)


def parse_multipart(content_type: str, body: bytes) -> FormData:
    form = FormData()
    if not content_type or not body:
        return form

    header = f"Content-Type: {content_type}\r\n\r\n".encode("latin1")
    msg = email.message_from_bytes(header + body)
    if not msg.is_multipart():
        return form

    for part in msg.get_payload():
        if isinstance(part, str):
            continue
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename is not None:
            form.files[name] = UploadedFile(filename, payload, part.get_content_type())
        else:
            charset = part.get_content_charset() or "utf-8"
            form.fields[name] = payload.decode(charset, errors="replace")

    return form
import re
import secrets
import shutil
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"
DATA_DIR = ROOT / "data"
UPLOADS_DIR = ROOT / "uploads"
DB_PATH = DATA_DIR / "edustream.db"

SESSION_COOKIE = "edustream_session"
STUDENT_COOKIE = "edustream_student_session"
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin123"
PASSWORD_ITERATIONS = 200_000
MAX_UPLOAD_BYTES = 200 * 1024 * 1024

VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".mkv"}
PAPER_EXTENSIONS = {".pdf"}

SESSIONS: dict[str, int] = {}
STUDENT_SESSIONS: dict[str, int] = {}


def safe_print(*parts: Any) -> None:
    try:
        print(*parts, flush=True)
    except Exception:
        pass


def load_env() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return (
        base64.urlsafe_b64encode(salt).decode("ascii")
        + "$"
        + base64.urlsafe_b64encode(digest).decode("ascii")
    )


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_text, digest_text = stored_hash.split("$", 1)
        salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
        expected = hash_password(password, salt).split("$", 1)[1]
        return hmac.compare_digest(expected, digest_text)
    except Exception:
        return False


def init_db() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    UPLOADS_DIR.mkdir(exist_ok=True)
    (UPLOADS_DIR / "videos").mkdir(exist_ok=True)
    (UPLOADS_DIR / "papers").mkdir(exist_ok=True)

    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                semester TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                UNIQUE(semester, name)
            );

            CREATE TABLE IF NOT EXISTS videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                storage_url TEXT NOT NULL,
                storage_type TEXT NOT NULL,
                file_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS papers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                year TEXT NOT NULL,
                storage_url TEXT NOT NULL,
                storage_type TEXT NOT NULL,
                file_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS enrollments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                subject_id INTEGER NOT NULL,
                enrolled_at TEXT NOT NULL,
                UNIQUE(student_id, subject_id),
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS watch_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                video_id INTEGER NOT NULL,
                last_timestamp REAL DEFAULT 0,
                completed INTEGER DEFAULT 0,
                updated_at TEXT NOT NULL,
                UNIQUE(student_id, video_id),
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY(video_id) REFERENCES videos(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS bookmarks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                video_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(student_id, video_id),
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY(video_id) REFERENCES videos(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS quizzes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                passing_score INTEGER DEFAULT 60,
                created_at TEXT NOT NULL,
                FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quiz_id INTEGER NOT NULL,
                question TEXT NOT NULL,
                option_a TEXT NOT NULL,
                option_b TEXT NOT NULL,
                option_c TEXT NOT NULL,
                option_d TEXT NOT NULL,
                correct_option TEXT NOT NULL,
                FOREIGN KEY(quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS quiz_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                quiz_id INTEGER NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                passed INTEGER DEFAULT 0,
                attempted_at TEXT NOT NULL,
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY(quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS certificates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                subject_id INTEGER NOT NULL,
                issue_date TEXT NOT NULL,
                UNIQUE(student_id, subject_id),
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY(subject_id) REFERENCES subjects(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notification_reads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                notification_id INTEGER NOT NULL,
                UNIQUE(student_id, notification_id),
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY(notification_id) REFERENCES notifications(id) ON DELETE CASCADE
            );
            """
        )

        admin_count = conn.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
        if admin_count == 0:
            conn.execute(
                """
                INSERT INTO admins (username, password_hash, created_at)
                VALUES (?, ?, ?)
                """,
                (
                    DEFAULT_ADMIN_USERNAME,
                    hash_password(DEFAULT_ADMIN_PASSWORD),
                    now_iso(),
                ),
            )

        subject_count = conn.execute("SELECT COUNT(*) FROM subjects").fetchone()[0]
        if subject_count == 0:
            seed_subjects = [
                ("Semester 3", "Data Structures", "Core concepts, algorithms, and practice resources."),
                ("Semester 3", "DBMS", "Database design, SQL, normalization, and transactions."),
                ("Semester 4", "Operating Systems", "Processes, memory, scheduling, and file systems."),
                ("Semester 4", "Computer Networks", "Network models, HTTP, routing, and protocols."),
            ]
            conn.executemany(
                """
                INSERT INTO subjects (semester, name, description, created_at)
                VALUES (?, ?, ?, ?)
                """,
                [(semester, name, description, now_iso()) for semester, name, description in seed_subjects],
            )


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {key: row[key] for key in row.keys()}


def public_payload() -> dict[str, Any]:
    with db() as conn:
        subjects = [
            row_to_dict(row)
            for row in conn.execute(
                """
                SELECT id, semester, name, description, created_at
                FROM subjects
                ORDER BY semester, name
                """
            )
        ]
        videos = [
            row_to_dict(row)
            for row in conn.execute(
                """
                SELECT id, subject_id, title, description, storage_url,
                       storage_type, file_name, created_at
                FROM videos
                ORDER BY created_at DESC
                """
            )
        ]
        papers = [
            row_to_dict(row)
            for row in conn.execute(
                """
                SELECT id, subject_id, title, year, storage_url,
                       storage_type, file_name, created_at
                FROM papers
                ORDER BY year DESC, created_at DESC
                """
            )
        ]

    by_subject: dict[int, dict[str, Any]] = {}
    for subject in subjects:
        subject["videos"] = []
        subject["papers"] = []
        by_subject[subject["id"]] = subject

    for video in videos:
        if video["subject_id"] in by_subject:
            by_subject[video["subject_id"]]["videos"].append(video)

    for paper in papers:
        if paper["subject_id"] in by_subject:
            by_subject[paper["subject_id"]]["papers"].append(paper)

    return {"subjects": subjects}


def safe_json(data: bytes) -> dict[str, Any]:
    try:
        parsed = json.loads(data.decode("utf-8") or "{}")
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    return {}


def slugify_filename(filename: str) -> str:
    name = Path(filename or "upload").name
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "-", Path(name).stem).strip("-")
    extension = Path(name).suffix.lower()
    return f"{stem or 'file'}{extension}"


def json_error(message: str, status: HTTPStatus = HTTPStatus.BAD_REQUEST) -> tuple[int, dict[str, Any]]:
    return int(status), {"ok": False, "error": message}


def build_cloudinary_multipart(fields: dict[str, str], file_field: str, filename: str, content: bytes) -> tuple[bytes, str]:
    boundary = "----EduStream" + secrets.token_hex(16)
    lines: list[bytes] = []
    for key, value in fields.items():
        lines.extend(
            [
                f"--{boundary}\r\n".encode("ascii"),
                f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode("ascii"),
                value.encode("utf-8"),
                b"\r\n",
            ]
        )

    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    lines.extend(
        [
            f"--{boundary}\r\n".encode("ascii"),
            (
                f'Content-Disposition: form-data; name="{file_field}"; '
                f'filename="{filename}"\r\n'
            ).encode("ascii", "ignore"),
            f"Content-Type: {content_type}\r\n\r\n".encode("ascii"),
            content,
            b"\r\n",
            f"--{boundary}--\r\n".encode("ascii"),
        ]
    )
    return b"".join(lines), f"multipart/form-data; boundary={boundary}"


def upload_to_cloudinary(kind: str, filename: str, content: bytes) -> str | None:
    cloud_name = os.environ.get("CLOUDINARY_CLOUD_NAME", "").strip()
    upload_preset = os.environ.get("CLOUDINARY_UPLOAD_PRESET", "").strip()
    storage_mode = os.environ.get("STORAGE_MODE", "auto").strip().lower()

    if storage_mode == "local" or not cloud_name or not upload_preset:
        return None

    resource_type = "video" if kind == "video" else "raw"
    endpoint = f"https://api.cloudinary.com/v1_1/{cloud_name}/{resource_type}/upload"
    body, content_type = build_cloudinary_multipart(
        {
            "upload_preset": upload_preset,
            "folder": f"edustream/{'videos' if kind == 'video' else 'papers'}",
        },
        "file",
        filename,
        content,
    )

    request = urllib.request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "Content-Type": content_type,
            "Content-Length": str(len(body)),
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
            return payload.get("secure_url")
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
        if storage_mode == "cloudinary":
            raise
        return None


def store_upload(kind: str, filename: str, content: bytes) -> tuple[str, str]:
    clean_name = slugify_filename(filename)
    url = upload_to_cloudinary(kind, clean_name, content)
    if url:
        return url, "cloudinary"

    folder = "videos" if kind == "video" else "papers"
    unique_name = f"{int(time.time())}-{secrets.token_hex(5)}-{clean_name}"
    destination = UPLOADS_DIR / folder / unique_name
    destination.write_bytes(content)
    return f"/uploads/{folder}/{unique_name}", "local"


# ---------------------------------------------------------------------------
# Certificate HTML template
# ---------------------------------------------------------------------------

CERTIFICATE_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Certificate of Completion - EduStream</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@400;700&family=Inter:wght@300;400;600&display=swap');

  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}

  body {{
    display: flex; justify-content: center; align-items: center;
    min-height: 100vh; background: #f0f2f5;
    font-family: 'Inter', sans-serif;
  }}

  .certificate {{
    width: 900px; padding: 60px;
    background: #fffdf7;
    border: 4px double #bfa15e;
    box-shadow: 0 8px 32px rgba(0,0,0,0.12);
    position: relative; text-align: center;
  }}

  .certificate::before {{
    content: ''; position: absolute; inset: 12px;
    border: 2px solid #d4b96e; pointer-events: none;
  }}

  .cert-header {{ margin-bottom: 20px; }}
  .cert-logo {{
    font-family: 'Playfair Display', serif; font-size: 2.2rem;
    color: #1a1a2e; font-weight: 700; letter-spacing: 2px;
  }}
  .cert-logo span {{ color: #bfa15e; }}

  .cert-title {{
    font-family: 'Playfair Display', serif; font-size: 2.6rem;
    color: #1a1a2e; margin: 24px 0 8px; letter-spacing: 3px;
  }}

  .cert-subtitle {{
    font-size: 1rem; color: #666; letter-spacing: 1px; text-transform: uppercase;
  }}

  .cert-divider {{
    width: 120px; height: 2px; background: linear-gradient(90deg, transparent, #bfa15e, transparent);
    margin: 28px auto;
  }}

  .cert-body {{ margin: 20px 0; }}
  .cert-body p {{ font-size: 1.05rem; color: #444; line-height: 1.8; }}

  .cert-name {{
    font-family: 'Playfair Display', serif; font-size: 2rem;
    color: #1a1a2e; font-weight: 700; margin: 8px 0;
  }}

  .cert-subject {{
    font-size: 1.3rem; color: #bfa15e; font-weight: 600; margin: 4px 0;
  }}

  .cert-semester {{ font-size: 0.95rem; color: #888; margin-top: 2px; }}

  .cert-footer {{
    display: flex; justify-content: space-between; align-items: flex-end;
    margin-top: 48px; padding-top: 20px;
    border-top: 1px solid #e8e0cc;
  }}

  .cert-footer div {{ text-align: center; }}
  .cert-footer .label {{ font-size: 0.8rem; color: #999; text-transform: uppercase; letter-spacing: 1px; }}
  .cert-footer .value {{ font-size: 0.95rem; color: #333; margin-top: 4px; }}

  .cert-seal {{
    width: 80px; height: 80px; border-radius: 50%;
    border: 3px solid #bfa15e; display: flex; align-items: center;
    justify-content: center; font-family: 'Playfair Display', serif;
    font-size: 0.7rem; color: #bfa15e; text-transform: uppercase;
    letter-spacing: 1px; line-height: 1.3;
  }}

  @media print {{
    body {{ background: white; }}
    .certificate {{ box-shadow: none; page-break-inside: avoid; }}
  }}
</style>
</head>
<body>
<div class="certificate">
  <div class="cert-header">
    <div class="cert-logo">Edu<span>Stream</span></div>
  </div>
  <h1 class="cert-title">Certificate</h1>
  <p class="cert-subtitle">of Completion</p>
  <div class="cert-divider"></div>
  <div class="cert-body">
    <p>This is to certify that</p>
    <p class="cert-name">{student_name}</p>
    <p>has successfully completed the course</p>
    <p class="cert-subject">{subject_name}</p>
    <p class="cert-semester">{semester}</p>
    <p style="margin-top:18px;">having fulfilled all requirements including video lectures and assessments.</p>
  </div>
  <div class="cert-footer">
    <div>
      <div class="label">Date Issued</div>
      <div class="value">{issue_date}</div>
    </div>
    <div class="cert-seal">EduStream<br>Verified</div>
    <div>
      <div class="label">Certificate ID</div>
      <div class="value">ES-{cert_id:06d}</div>
    </div>
  </div>
</div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Handler
# ---------------------------------------------------------------------------

class EduStreamHandler(SimpleHTTPRequestHandler):
    server_version = "EduStream/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        try:
            if sys.stdout is None:
                return
            sys.stdout.write("%s - - [%s] %s\n" % (self.address_string(), self.log_date_time_string(), format % args))
        except Exception:
            pass

    # -----------------------------------------------------------------------
    # Routing
    # -----------------------------------------------------------------------

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]

        if path == "/":
            self.serve_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
        elif path == "/admin":
            self.serve_file(STATIC_DIR / "admin.html", "text/html; charset=utf-8")
        elif path.startswith("/static/"):
            self.serve_static(path.removeprefix("/static/"), STATIC_DIR)
        elif path.startswith("/uploads/"):
            self.serve_static(path.removeprefix("/uploads/"), UPLOADS_DIR)
        elif path == "/api/content":
            self.send_json({"ok": True, **public_payload()})
        elif path == "/api/admin/me":
            admin_id = self.current_admin_id()
            self.send_json({"ok": True, "authenticated": bool(admin_id)})
        elif path == "/api/admin/analytics":
            self.require_admin_then(self.handle_admin_analytics)
        # --- Student endpoints (GET) ---
        elif path == "/api/student/me":
            self.handle_student_me()
        elif path == "/api/student/dashboard":
            self.require_student_then(self.handle_student_dashboard)
        elif path == "/api/student/certificates":
            self.require_student_then(self.handle_student_certificates)
        elif path.startswith("/api/certificate/"):
            cert_id_str = path.rsplit("/", 1)[-1]
            self.handle_certificate_page(cert_id_str)
        elif path.startswith("/api/quiz/"):
            subject_id_str = path.rsplit("/", 1)[-1]
            self.handle_get_quiz(subject_id_str)
        else:
            self.send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]

        if path == "/api/admin/login":
            self.handle_login()
        elif path == "/api/admin/logout":
            self.handle_logout()
        elif path == "/api/admin/subjects":
            self.require_admin_then(self.handle_create_subject)
        elif path == "/api/admin/videos":
            self.require_admin_then(lambda: self.handle_upload("video"))
        elif path == "/api/admin/papers":
            self.require_admin_then(lambda: self.handle_upload("paper"))
        elif path == "/api/admin/quizzes":
            self.require_admin_then(self.handle_admin_create_quiz)
        elif path == "/api/admin/questions":
            self.require_admin_then(self.handle_admin_add_question)
        elif path == "/api/admin/notifications":
            self.require_admin_then(self.handle_admin_create_notification)
        # --- Student endpoints (POST) ---
        elif path == "/api/student/register":
            self.handle_student_register()
        elif path == "/api/student/login":
            self.handle_student_login()
        elif path == "/api/student/logout":
            self.handle_student_logout()
        elif path == "/api/student/enroll":
            self.require_student_then(self.handle_student_enroll)
        elif path == "/api/student/unenroll":
            self.require_student_then(self.handle_student_unenroll)
        elif path == "/api/student/watch-progress":
            self.require_student_then(self.handle_student_watch_progress)
        elif path == "/api/student/bookmark":
            self.require_student_then(self.handle_student_bookmark)
        elif path == "/api/student/quiz-submit":
            self.require_student_then(self.handle_student_quiz_submit)
        elif path == "/api/student/notification-read":
            self.require_student_then(self.handle_student_notification_read)
        else:
            self.send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

    def do_DELETE(self) -> None:
        path = self.path.split("?", 1)[0]

        if path.startswith("/api/admin/videos/"):
            self.require_admin_then(lambda: self.handle_delete("videos", path.rsplit("/", 1)[-1]))
        elif path.startswith("/api/admin/papers/"):
            self.require_admin_then(lambda: self.handle_delete("papers", path.rsplit("/", 1)[-1]))
        elif path.startswith("/api/admin/subjects/"):
            self.require_admin_then(lambda: self.handle_delete("subjects", path.rsplit("/", 1)[-1]))
        elif path.startswith("/api/admin/quizzes/"):
            self.require_admin_then(lambda: self.handle_admin_delete_quiz(path.rsplit("/", 1)[-1]))
        else:
            self.send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

    # -----------------------------------------------------------------------
    # Shared helpers
    # -----------------------------------------------------------------------

    def serve_file(self, path: Path, content_type: str) -> None:
        if not path.exists():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        body = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def serve_static(self, request_path: str, root: Path) -> None:
        candidate = (root / request_path).resolve()
        try:
            candidate.relative_to(root.resolve())
        except ValueError:
            self.send_error(HTTPStatus.FORBIDDEN)
            return

        if not candidate.exists() or not candidate.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self.serve_file(candidate, content_type)

    def read_body(self) -> bytes:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length > MAX_UPLOAD_BYTES:
            raise ValueError("Upload is too large for this demo server.")
        return self.rfile.read(length)

    def read_json(self) -> dict[str, Any]:
        return safe_json(self.read_body())

    def read_multipart(self) -> FormData:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length > MAX_UPLOAD_BYTES:
            raise ValueError("Upload is too large for this demo server.")
        content_type = self.headers.get("Content-Type", "")
        body = self.rfile.read(length)
        return parse_multipart(content_type, body)

    def send_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK, extra_headers: dict[str, str] | None = None) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, html: str, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # -----------------------------------------------------------------------
    # Admin session management
    # -----------------------------------------------------------------------

    def current_admin_id(self) -> int | None:
        raw_cookie = self.headers.get("Cookie", "")
        cookie = SimpleCookie(raw_cookie)
        token = cookie.get(SESSION_COOKIE)
        if token is None:
            return None
        return SESSIONS.get(token.value)

    def require_admin_then(self, callback: Any) -> None:
        if not self.current_admin_id():
            self.send_json({"ok": False, "error": "Admin login required"}, HTTPStatus.UNAUTHORIZED)
            return
        callback()

    # -----------------------------------------------------------------------
    # Student session management
    # -----------------------------------------------------------------------

    def current_student_id(self) -> int | None:
        raw_cookie = self.headers.get("Cookie", "")
        cookie = SimpleCookie(raw_cookie)
        token = cookie.get(STUDENT_COOKIE)
        if token is None:
            return None
        return STUDENT_SESSIONS.get(token.value)

    def require_student_then(self, callback: Any) -> None:
        if not self.current_student_id():
            self.send_json({"ok": False, "error": "Student login required"}, HTTPStatus.UNAUTHORIZED)
            return
        callback()

    # -----------------------------------------------------------------------
    # Admin auth handlers (unchanged)
    # -----------------------------------------------------------------------

    def handle_login(self) -> None:
        payload = self.read_json()
        username = str(payload.get("username", "")).strip()
        password = str(payload.get("password", ""))

        with db() as conn:
            admin = conn.execute(
                "SELECT id, password_hash FROM admins WHERE username = ?",
                (username,),
            ).fetchone()

        if not admin or not verify_password(password, admin["password_hash"]):
            self.send_json({"ok": False, "error": "Invalid username or password"}, HTTPStatus.UNAUTHORIZED)
            return

        token = secrets.token_urlsafe(32)
        SESSIONS[token] = int(admin["id"])
        self.send_json(
            {"ok": True},
            extra_headers={
                "Set-Cookie": f"{SESSION_COOKIE}={token}; HttpOnly; SameSite=Lax; Path=/"
            },
        )

    def handle_logout(self) -> None:
        raw_cookie = self.headers.get("Cookie", "")
        cookie = SimpleCookie(raw_cookie)
        token = cookie.get(SESSION_COOKIE)
        if token is not None:
            SESSIONS.pop(token.value, None)
        self.send_json(
            {"ok": True},
            extra_headers={
                "Set-Cookie": f"{SESSION_COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"
            },
        )

    # -----------------------------------------------------------------------
    # Admin content handlers (unchanged)
    # -----------------------------------------------------------------------

    def handle_create_subject(self) -> None:
        payload = self.read_json()
        semester = str(payload.get("semester", "")).strip()
        name = str(payload.get("name", "")).strip()
        description = str(payload.get("description", "")).strip()

        if not semester or not name:
            self.send_json({"ok": False, "error": "Semester and subject name are required"}, HTTPStatus.BAD_REQUEST)
            return

        try:
            with db() as conn:
                conn.execute(
                    """
                    INSERT INTO subjects (semester, name, description, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (semester, name, description, now_iso()),
                )
            self.send_json({"ok": True, **public_payload()}, HTTPStatus.CREATED)
        except sqlite3.IntegrityError:
            self.send_json({"ok": False, "error": "This subject already exists for the selected semester"}, HTTPStatus.CONFLICT)

    def handle_upload(self, kind: str) -> None:
        try:
            form = self.read_multipart()
        except ValueError as exc:
            self.send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
            return

        subject_id = form_value(form, "subject_id")
        title = form_value(form, "title")
        description = form_value(form, "description")
        year = form_value(form, "year")
        file_item = form["file"] if "file" in form else None

        if not subject_id or not title or file_item is None or not getattr(file_item, "filename", ""):
            self.send_json({"ok": False, "error": "Subject, title, and file are required"}, HTTPStatus.BAD_REQUEST)
            return

        filename = slugify_filename(file_item.filename)
        extension = Path(filename).suffix.lower()
        allowed = VIDEO_EXTENSIONS if kind == "video" else PAPER_EXTENSIONS
        if extension not in allowed:
            allowed_text = ", ".join(sorted(allowed))
            self.send_json({"ok": False, "error": f"Allowed file types: {allowed_text}"}, HTTPStatus.BAD_REQUEST)
            return

        content = file_item.file.read()
        if not content:
            self.send_json({"ok": False, "error": "Uploaded file is empty"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            subject = conn.execute("SELECT id FROM subjects WHERE id = ?", (subject_id,)).fetchone()
        if not subject:
            self.send_json({"ok": False, "error": "Selected subject does not exist"}, HTTPStatus.BAD_REQUEST)
            return

        try:
            storage_url, storage_type = store_upload(kind, filename, content)
        except Exception:
            self.send_json(
                {"ok": False, "error": "Cloud upload failed. Check Cloudinary settings or use STORAGE_MODE=auto."},
                HTTPStatus.BAD_GATEWAY,
            )
            return

        with db() as conn:
            if kind == "video":
                conn.execute(
                    """
                    INSERT INTO videos
                        (subject_id, title, description, storage_url, storage_type, file_name, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (subject_id, title, description, storage_url, storage_type, filename, now_iso()),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO papers
                        (subject_id, title, year, storage_url, storage_type, file_name, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (subject_id, title, year or "Unknown", storage_url, storage_type, filename, now_iso()),
                )

        self.send_json({"ok": True, "storage_type": storage_type, **public_payload()}, HTTPStatus.CREATED)

    def handle_delete(self, table: str, item_id: str) -> None:
        if not item_id.isdigit():
            self.send_json({"ok": False, "error": "Invalid item id"}, HTTPStatus.BAD_REQUEST)
            return

        if table not in {"subjects", "videos", "papers"}:
            self.send_json({"ok": False, "error": "Invalid delete target"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            row = conn.execute(
                f"SELECT storage_url, storage_type FROM {table} WHERE id = ?"
                if table in {"videos", "papers"}
                else f"SELECT id FROM {table} WHERE id = ?",
                (item_id,),
            ).fetchone()
            if not row:
                self.send_json({"ok": False, "error": "Item not found"}, HTTPStatus.NOT_FOUND)
                return

            if table in {"videos", "papers"} and row["storage_type"] == "local":
                self.delete_local_upload(str(row["storage_url"]))

            conn.execute(f"DELETE FROM {table} WHERE id = ?", (item_id,))

        self.send_json({"ok": True, **public_payload()})

    def delete_local_upload(self, storage_url: str) -> None:
        if not storage_url.startswith("/uploads/"):
            return
        candidate = (ROOT / storage_url.removeprefix("/")).resolve()
        try:
            candidate.relative_to(UPLOADS_DIR.resolve())
        except ValueError:
            return
        if candidate.exists() and candidate.is_file():
            candidate.unlink()

    # -----------------------------------------------------------------------
    # Admin quiz / question / notification management (new)
    # -----------------------------------------------------------------------

    def handle_admin_create_quiz(self) -> None:
        payload = self.read_json()
        subject_id = payload.get("subject_id")
        title = str(payload.get("title", "")).strip()
        passing_score = int(payload.get("passing_score", 60))

        if not subject_id or not title:
            self.send_json({"ok": False, "error": "subject_id and title are required"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            subject = conn.execute("SELECT id FROM subjects WHERE id = ?", (subject_id,)).fetchone()
            if not subject:
                self.send_json({"ok": False, "error": "Subject not found"}, HTTPStatus.NOT_FOUND)
                return
            cursor = conn.execute(
                """
                INSERT INTO quizzes (subject_id, title, passing_score, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (subject_id, title, passing_score, now_iso()),
            )
            quiz_id = cursor.lastrowid

        self.send_json({"ok": True, "quiz_id": quiz_id}, HTTPStatus.CREATED)

    def handle_admin_add_question(self) -> None:
        payload = self.read_json()
        quiz_id = payload.get("quiz_id")
        question = str(payload.get("question", "")).strip()
        option_a = str(payload.get("option_a", "")).strip()
        option_b = str(payload.get("option_b", "")).strip()
        option_c = str(payload.get("option_c", "")).strip()
        option_d = str(payload.get("option_d", "")).strip()
        correct_option = str(payload.get("correct_option", "")).strip().upper()

        if not quiz_id or not question or not all([option_a, option_b, option_c, option_d]):
            self.send_json({"ok": False, "error": "All fields are required"}, HTTPStatus.BAD_REQUEST)
            return

        if correct_option not in {"A", "B", "C", "D"}:
            self.send_json({"ok": False, "error": "correct_option must be A, B, C, or D"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            quiz = conn.execute("SELECT id FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
            if not quiz:
                self.send_json({"ok": False, "error": "Quiz not found"}, HTTPStatus.NOT_FOUND)
                return
            conn.execute(
                """
                INSERT INTO questions (quiz_id, question, option_a, option_b, option_c, option_d, correct_option)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (quiz_id, question, option_a, option_b, option_c, option_d, correct_option),
            )

        self.send_json({"ok": True}, HTTPStatus.CREATED)

    def handle_admin_delete_quiz(self, quiz_id_str: str) -> None:
        if not quiz_id_str.isdigit():
            self.send_json({"ok": False, "error": "Invalid quiz id"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            quiz = conn.execute("SELECT id FROM quizzes WHERE id = ?", (quiz_id_str,)).fetchone()
            if not quiz:
                self.send_json({"ok": False, "error": "Quiz not found"}, HTTPStatus.NOT_FOUND)
                return
            # Questions are deleted by CASCADE
            conn.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id_str,))

        self.send_json({"ok": True})

    def handle_admin_create_notification(self) -> None:
        payload = self.read_json()
        message = str(payload.get("message", "")).strip()

        if not message:
            self.send_json({"ok": False, "error": "message is required"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            conn.execute(
                "INSERT INTO notifications (message, created_at) VALUES (?, ?)",
                (message, now_iso()),
            )

        self.send_json({"ok": True}, HTTPStatus.CREATED)

    def handle_admin_analytics(self) -> None:
        with db() as conn:
            total_students = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
            total_enrollments = conn.execute("SELECT COUNT(*) FROM enrollments").fetchone()[0]
            total_completions = conn.execute("SELECT COUNT(*) FROM certificates").fetchone()[0]
            total_quiz_attempts = conn.execute("SELECT COUNT(*) FROM quiz_results").fetchone()[0]

            subjects_raw = conn.execute(
                """
                SELECT s.id, s.semester, s.name,
                       COUNT(e.id) AS enrollment_count
                FROM subjects s
                LEFT JOIN enrollments e ON e.subject_id = s.id
                GROUP BY s.id
                ORDER BY s.semester, s.name
                """
            ).fetchall()

            subjects_list = []
            for row in subjects_raw:
                subjects_list.append({
                    "id": row["id"],
                    "semester": row["semester"],
                    "name": row["name"],
                    "enrollment_count": row["enrollment_count"],
                })

        self.send_json({
            "ok": True,
            "total_students": total_students,
            "total_enrollments": total_enrollments,
            "total_completions": total_completions,
            "total_quiz_attempts": total_quiz_attempts,
            "subjects": subjects_list,
        })

    # -----------------------------------------------------------------------
    # Student auth handlers
    # -----------------------------------------------------------------------

    def handle_student_register(self) -> None:
        payload = self.read_json()
        name = str(payload.get("name", "")).strip()
        email = str(payload.get("email", "")).strip().lower()
        password = str(payload.get("password", ""))

        if not name or not email or not password:
            self.send_json({"ok": False, "error": "Name, email, and password are required"}, HTTPStatus.BAD_REQUEST)
            return

        if len(password) < 4:
            self.send_json({"ok": False, "error": "Password must be at least 4 characters"}, HTTPStatus.BAD_REQUEST)
            return

        try:
            with db() as conn:
                conn.execute(
                    """
                    INSERT INTO students (name, email, password_hash, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (name, email, hash_password(password), now_iso()),
                )
            self.send_json({"ok": True}, HTTPStatus.CREATED)
        except sqlite3.IntegrityError:
            self.send_json({"ok": False, "error": "An account with this email already exists"}, HTTPStatus.CONFLICT)

    def handle_student_login(self) -> None:
        payload = self.read_json()
        email = str(payload.get("email", "")).strip().lower()
        password = str(payload.get("password", ""))

        with db() as conn:
            student = conn.execute(
                "SELECT id, name, email, password_hash FROM students WHERE email = ?",
                (email,),
            ).fetchone()

        if not student or not verify_password(password, student["password_hash"]):
            self.send_json({"ok": False, "error": "Invalid email or password"}, HTTPStatus.UNAUTHORIZED)
            return

        token = secrets.token_urlsafe(32)
        STUDENT_SESSIONS[token] = int(student["id"])
        self.send_json(
            {
                "ok": True,
                "student": {
                    "id": student["id"],
                    "name": student["name"],
                    "email": student["email"],
                },
            },
            extra_headers={
                "Set-Cookie": f"{STUDENT_COOKIE}={token}; HttpOnly; SameSite=Lax; Path=/"
            },
        )

    def handle_student_logout(self) -> None:
        raw_cookie = self.headers.get("Cookie", "")
        cookie = SimpleCookie(raw_cookie)
        token = cookie.get(STUDENT_COOKIE)
        if token is not None:
            STUDENT_SESSIONS.pop(token.value, None)
        self.send_json(
            {"ok": True},
            extra_headers={
                "Set-Cookie": f"{STUDENT_COOKIE}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"
            },
        )

    def handle_student_me(self) -> None:
        student_id = self.current_student_id()
        if not student_id:
            self.send_json({"ok": True, "authenticated": False, "student": None})
            return

        with db() as conn:
            student = conn.execute(
                "SELECT id, name, email FROM students WHERE id = ?",
                (student_id,),
            ).fetchone()

        if not student:
            self.send_json({"ok": True, "authenticated": False, "student": None})
            return

        self.send_json({
            "ok": True,
            "authenticated": True,
            "student": {
                "id": student["id"],
                "name": student["name"],
                "email": student["email"],
            },
        })

    # -----------------------------------------------------------------------
    # Student dashboard
    # -----------------------------------------------------------------------

    def handle_student_dashboard(self) -> None:
        student_id = self.current_student_id()

        with db() as conn:
            # Enrollments with progress
            enrollments_raw = conn.execute(
                """
                SELECT e.subject_id, s.name AS subject_name, s.semester, e.enrolled_at,
                       (SELECT COUNT(*) FROM videos v WHERE v.subject_id = e.subject_id) AS total_videos,
                       (SELECT COUNT(*) FROM watch_history wh
                        JOIN videos v2 ON v2.id = wh.video_id
                        WHERE wh.student_id = ? AND v2.subject_id = e.subject_id AND wh.completed = 1
                       ) AS watched_videos
                FROM enrollments e
                JOIN subjects s ON s.id = e.subject_id
                WHERE e.student_id = ?
                ORDER BY e.enrolled_at DESC
                """,
                (student_id, student_id),
            ).fetchall()

            enrollments = []
            for row in enrollments_raw:
                total = row["total_videos"]
                watched = row["watched_videos"]
                progress = round((watched / total) * 100) if total > 0 else 0
                enrollments.append({
                    "subject_id": row["subject_id"],
                    "subject_name": row["subject_name"],
                    "semester": row["semester"],
                    "enrolled_at": row["enrolled_at"],
                    "progress": progress,
                    "total_videos": total,
                    "watched_videos": watched,
                })

            # Watch history
            watch_history_raw = conn.execute(
                """
                SELECT wh.video_id, v.title AS video_title, s.name AS subject_name,
                       wh.last_timestamp, wh.completed, v.storage_url
                FROM watch_history wh
                JOIN videos v ON v.id = wh.video_id
                JOIN subjects s ON s.id = v.subject_id
                WHERE wh.student_id = ?
                ORDER BY wh.updated_at DESC
                LIMIT 50
                """,
                (student_id,),
            ).fetchall()

            watch_history = [{
                "video_id": row["video_id"],
                "video_title": row["video_title"],
                "subject_name": row["subject_name"],
                "last_timestamp": row["last_timestamp"],
                "completed": bool(row["completed"]),
                "storage_url": row["storage_url"],
            } for row in watch_history_raw]

            # Bookmarks
            bookmarks_raw = conn.execute(
                """
                SELECT b.video_id, v.title AS video_title, s.name AS subject_name, v.storage_url
                FROM bookmarks b
                JOIN videos v ON v.id = b.video_id
                JOIN subjects s ON s.id = v.subject_id
                WHERE b.student_id = ?
                ORDER BY b.created_at DESC
                """,
                (student_id,),
            ).fetchall()

            bookmarks = [{
                "video_id": row["video_id"],
                "video_title": row["video_title"],
                "subject_name": row["subject_name"],
                "storage_url": row["storage_url"],
            } for row in bookmarks_raw]

            # Quiz results
            quiz_results_raw = conn.execute(
                """
                SELECT qr.quiz_id, q.title AS quiz_title, s.name AS subject_name,
                       qr.score, qr.total, qr.passed
                FROM quiz_results qr
                JOIN quizzes q ON q.id = qr.quiz_id
                JOIN subjects s ON s.id = q.subject_id
                WHERE qr.student_id = ?
                ORDER BY qr.attempted_at DESC
                """,
                (student_id,),
            ).fetchall()

            quiz_results = [{
                "quiz_id": row["quiz_id"],
                "quiz_title": row["quiz_title"],
                "subject_name": row["subject_name"],
                "score": row["score"],
                "total": row["total"],
                "passed": bool(row["passed"]),
            } for row in quiz_results_raw]

            # Certificates
            certificates_raw = conn.execute(
                """
                SELECT c.id, s.name AS subject_name, s.semester, c.issue_date
                FROM certificates c
                JOIN subjects s ON s.id = c.subject_id
                WHERE c.student_id = ?
                ORDER BY c.issue_date DESC
                """,
                (student_id,),
            ).fetchall()

            certificates = [{
                "id": row["id"],
                "subject_name": row["subject_name"],
                "semester": row["semester"],
                "issue_date": row["issue_date"],
            } for row in certificates_raw]

            # Notifications
            notifications_raw = conn.execute(
                """
                SELECT n.id, n.message, n.created_at,
                       CASE WHEN nr.id IS NOT NULL THEN 1 ELSE 0 END AS is_read
                FROM notifications n
                LEFT JOIN notification_reads nr ON nr.notification_id = n.id AND nr.student_id = ?
                ORDER BY n.created_at DESC
                LIMIT 50
                """,
                (student_id,),
            ).fetchall()

            notifications = [{
                "id": row["id"],
                "message": row["message"],
                "created_at": row["created_at"],
                "read": bool(row["is_read"]),
            } for row in notifications_raw]

            # Stats
            enrolled_count = len(enrollments)
            completed_count = len(certificates)
            total_watch_time_row = conn.execute(
                "SELECT COALESCE(SUM(last_timestamp), 0) AS total FROM watch_history WHERE student_id = ?",
                (student_id,),
            ).fetchone()
            total_watch_time = total_watch_time_row["total"] if total_watch_time_row else 0

            certificates_count = completed_count

            avg_quiz_row = conn.execute(
                """
                SELECT AVG(CAST(score AS REAL) / CAST(total AS REAL) * 100) AS avg_pct
                FROM quiz_results
                WHERE student_id = ? AND total > 0
                """,
                (student_id,),
            ).fetchone()
            avg_quiz_score = round(avg_quiz_row["avg_pct"]) if avg_quiz_row and avg_quiz_row["avg_pct"] is not None else 0

        self.send_json({
            "ok": True,
            "enrollments": enrollments,
            "watch_history": watch_history,
            "bookmarks": bookmarks,
            "quiz_results": quiz_results,
            "certificates": certificates,
            "notifications": notifications,
            "stats": {
                "enrolled_count": enrolled_count,
                "completed_count": completed_count,
                "total_watch_time": total_watch_time,
                "certificates_count": certificates_count,
                "avg_quiz_score": avg_quiz_score,
            },
        })

    # -----------------------------------------------------------------------
    # Enrollment
    # -----------------------------------------------------------------------

    def handle_student_enroll(self) -> None:
        student_id = self.current_student_id()
        payload = self.read_json()
        subject_id = payload.get("subject_id")

        if not subject_id:
            self.send_json({"ok": False, "error": "subject_id is required"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            subject = conn.execute("SELECT id FROM subjects WHERE id = ?", (subject_id,)).fetchone()
            if not subject:
                self.send_json({"ok": False, "error": "Subject not found"}, HTTPStatus.NOT_FOUND)
                return

            try:
                conn.execute(
                    """
                    INSERT INTO enrollments (student_id, subject_id, enrolled_at)
                    VALUES (?, ?, ?)
                    """,
                    (student_id, subject_id, now_iso()),
                )
            except sqlite3.IntegrityError:
                self.send_json({"ok": False, "error": "Already enrolled in this subject"}, HTTPStatus.CONFLICT)
                return

        self.send_json({"ok": True})

    def handle_student_unenroll(self) -> None:
        student_id = self.current_student_id()
        payload = self.read_json()
        subject_id = payload.get("subject_id")

        if not subject_id:
            self.send_json({"ok": False, "error": "subject_id is required"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            conn.execute(
                "DELETE FROM enrollments WHERE student_id = ? AND subject_id = ?",
                (student_id, subject_id),
            )

        self.send_json({"ok": True})

    # -----------------------------------------------------------------------
    # Watch progress
    # -----------------------------------------------------------------------

    def handle_student_watch_progress(self) -> None:
        student_id = self.current_student_id()
        payload = self.read_json()
        video_id = payload.get("video_id")
        timestamp = float(payload.get("timestamp", 0))
        completed = 1 if payload.get("completed") else 0

        if not video_id:
            self.send_json({"ok": False, "error": "video_id is required"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            video = conn.execute("SELECT id FROM videos WHERE id = ?", (video_id,)).fetchone()
            if not video:
                self.send_json({"ok": False, "error": "Video not found"}, HTTPStatus.NOT_FOUND)
                return

            conn.execute(
                """
                INSERT INTO watch_history (student_id, video_id, last_timestamp, completed, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(student_id, video_id) DO UPDATE SET
                    last_timestamp = excluded.last_timestamp,
                    completed = CASE
                        WHEN excluded.completed = 1 THEN 1
                        WHEN watch_history.completed = 1 THEN 1
                        ELSE excluded.completed
                    END,
                    updated_at = excluded.updated_at
                """,
                (student_id, video_id, timestamp, completed, now_iso()),
            )

        self.send_json({"ok": True})

    # -----------------------------------------------------------------------
    # Bookmarks
    # -----------------------------------------------------------------------

    def handle_student_bookmark(self) -> None:
        student_id = self.current_student_id()
        payload = self.read_json()
        video_id = payload.get("video_id")

        if not video_id:
            self.send_json({"ok": False, "error": "video_id is required"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            video = conn.execute("SELECT id FROM videos WHERE id = ?", (video_id,)).fetchone()
            if not video:
                self.send_json({"ok": False, "error": "Video not found"}, HTTPStatus.NOT_FOUND)
                return

            existing = conn.execute(
                "SELECT id FROM bookmarks WHERE student_id = ? AND video_id = ?",
                (student_id, video_id),
            ).fetchone()

            if existing:
                conn.execute("DELETE FROM bookmarks WHERE id = ?", (existing["id"],))
                bookmarked = False
            else:
                conn.execute(
                    "INSERT INTO bookmarks (student_id, video_id, created_at) VALUES (?, ?, ?)",
                    (student_id, video_id, now_iso()),
                )
                bookmarked = True

        self.send_json({"ok": True, "bookmarked": bookmarked})

    # -----------------------------------------------------------------------
    # Quizzes
    # -----------------------------------------------------------------------

    def handle_get_quiz(self, subject_id_str: str) -> None:
        if not subject_id_str.isdigit():
            self.send_json({"ok": False, "error": "Invalid subject id"}, HTTPStatus.BAD_REQUEST)
            return

        subject_id = int(subject_id_str)

        with db() as conn:
            quiz = conn.execute(
                "SELECT id, title, passing_score FROM quizzes WHERE subject_id = ? LIMIT 1",
                (subject_id,),
            ).fetchone()

            if not quiz:
                self.send_json({"ok": True, "quiz": None})
                return

            questions_raw = conn.execute(
                """
                SELECT id, question, option_a, option_b, option_c, option_d
                FROM questions
                WHERE quiz_id = ?
                ORDER BY id
                """,
                (quiz["id"],),
            ).fetchall()

            questions = [{
                "id": row["id"],
                "question": row["question"],
                "option_a": row["option_a"],
                "option_b": row["option_b"],
                "option_c": row["option_c"],
                "option_d": row["option_d"],
            } for row in questions_raw]

        self.send_json({
            "ok": True,
            "quiz": {
                "id": quiz["id"],
                "title": quiz["title"],
                "passing_score": quiz["passing_score"],
                "questions": questions,
            },
        })

    def handle_student_quiz_submit(self) -> None:
        student_id = self.current_student_id()
        payload = self.read_json()
        quiz_id = payload.get("quiz_id")
        answers = payload.get("answers", {})

        if not quiz_id:
            self.send_json({"ok": False, "error": "quiz_id is required"}, HTTPStatus.BAD_REQUEST)
            return

        if not isinstance(answers, dict):
            self.send_json({"ok": False, "error": "answers must be an object"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            quiz = conn.execute(
                "SELECT id, subject_id, passing_score FROM quizzes WHERE id = ?",
                (quiz_id,),
            ).fetchone()

            if not quiz:
                self.send_json({"ok": False, "error": "Quiz not found"}, HTTPStatus.NOT_FOUND)
                return

            questions = conn.execute(
                "SELECT id, correct_option FROM questions WHERE quiz_id = ?",
                (quiz_id,),
            ).fetchall()

            total = len(questions)
            score = 0
            correct_answers: dict[str, str] = {}

            for q in questions:
                qid_str = str(q["id"])
                correct = q["correct_option"].upper()
                correct_answers[qid_str] = correct
                student_answer = str(answers.get(qid_str, "")).strip().upper()
                if student_answer == correct:
                    score += 1

            percentage = round((score / total) * 100) if total > 0 else 0
            passed = 1 if percentage >= quiz["passing_score"] else 0

            conn.execute(
                """
                INSERT INTO quiz_results (student_id, quiz_id, score, total, passed, attempted_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (student_id, quiz_id, score, total, passed, now_iso()),
            )

            # Auto-generate certificate if passed and all videos in subject completed
            if passed:
                subject_id = quiz["subject_id"]
                total_videos = conn.execute(
                    "SELECT COUNT(*) FROM videos WHERE subject_id = ?",
                    (subject_id,),
                ).fetchone()[0]

                if total_videos > 0:
                    completed_videos = conn.execute(
                        """
                        SELECT COUNT(*) FROM watch_history wh
                        JOIN videos v ON v.id = wh.video_id
                        WHERE wh.student_id = ? AND v.subject_id = ? AND wh.completed = 1
                        """,
                        (student_id, subject_id),
                    ).fetchone()[0]

                    if completed_videos >= total_videos:
                        try:
                            conn.execute(
                                """
                                INSERT INTO certificates (student_id, subject_id, issue_date)
                                VALUES (?, ?, ?)
                                """,
                                (student_id, subject_id, now_iso()),
                            )
                        except sqlite3.IntegrityError:
                            pass  # Certificate already exists
                elif total_videos == 0:
                    # No videos in subject, grant cert on quiz pass alone
                    try:
                        conn.execute(
                            """
                            INSERT INTO certificates (student_id, subject_id, issue_date)
                            VALUES (?, ?, ?)
                            """,
                            (student_id, subject_id, now_iso()),
                        )
                    except sqlite3.IntegrityError:
                        pass

        self.send_json({
            "ok": True,
            "score": score,
            "total": total,
            "passed": bool(passed),
            "percentage": percentage,
            "correct_answers": correct_answers,
        })

    # -----------------------------------------------------------------------
    # Certificates
    # -----------------------------------------------------------------------

    def handle_student_certificates(self) -> None:
        student_id = self.current_student_id()

        with db() as conn:
            certs = conn.execute(
                """
                SELECT c.id, s.name AS subject_name, s.semester, c.issue_date
                FROM certificates c
                JOIN subjects s ON s.id = c.subject_id
                WHERE c.student_id = ?
                ORDER BY c.issue_date DESC
                """,
                (student_id,),
            ).fetchall()

            certificates = [{
                "id": row["id"],
                "subject_name": row["subject_name"],
                "semester": row["semester"],
                "issue_date": row["issue_date"],
            } for row in certs]

        self.send_json({"ok": True, "certificates": certificates})

    def handle_certificate_page(self, cert_id_str: str) -> None:
        if not cert_id_str.isdigit():
            self.send_json({"ok": False, "error": "Invalid certificate id"}, HTTPStatus.BAD_REQUEST)
            return

        cert_id = int(cert_id_str)

        with db() as conn:
            cert = conn.execute(
                """
                SELECT c.id, c.issue_date,
                       st.name AS student_name,
                       s.name AS subject_name, s.semester
                FROM certificates c
                JOIN students st ON st.id = c.student_id
                JOIN subjects s ON s.id = c.subject_id
                WHERE c.id = ?
                """,
                (cert_id,),
            ).fetchone()

        if not cert:
            self.send_json({"ok": False, "error": "Certificate not found"}, HTTPStatus.NOT_FOUND)
            return

        html = CERTIFICATE_HTML_TEMPLATE.format(
            student_name=cert["student_name"],
            subject_name=cert["subject_name"],
            semester=cert["semester"],
            issue_date=cert["issue_date"],
            cert_id=cert["id"],
        )
        self.send_html(html)

    # -----------------------------------------------------------------------
    # Notifications
    # -----------------------------------------------------------------------

    def handle_student_notification_read(self) -> None:
        student_id = self.current_student_id()
        payload = self.read_json()
        notification_id = payload.get("notification_id")

        if not notification_id:
            self.send_json({"ok": False, "error": "notification_id is required"}, HTTPStatus.BAD_REQUEST)
            return

        with db() as conn:
            notification = conn.execute(
                "SELECT id FROM notifications WHERE id = ?",
                (notification_id,),
            ).fetchone()

            if not notification:
                self.send_json({"ok": False, "error": "Notification not found"}, HTTPStatus.NOT_FOUND)
                return

            try:
                conn.execute(
                    """
                    INSERT INTO notification_reads (student_id, notification_id)
                    VALUES (?, ?)
                    """,
                    (student_id, notification_id),
                )
            except sqlite3.IntegrityError:
                pass  # Already marked as read

        self.send_json({"ok": True})


def form_value(form: FormData | Any, key: str) -> str:
    if key not in form:
        return ""
    item = form[key]
    if item is None:
        return ""
    if isinstance(item, list):
        item = item[0]
    value = getattr(item, "value", "")
    if isinstance(value, bytes):
        return value.decode("utf-8", "ignore").strip()
    return str(value).strip()


def run() -> None:
    load_env()
    init_db()

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), EduStreamHandler)

    safe_print(f"EduStream is running at http://{host}:{port}")
    safe_print(f"Admin login: {DEFAULT_ADMIN_USERNAME} / {DEFAULT_ADMIN_PASSWORD}")
    safe_print("Storage mode:", os.environ.get("STORAGE_MODE", "auto"))

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
