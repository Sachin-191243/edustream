from __future__ import annotations

import http.client
import json
import os
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable
PORT = 8765
BASE = f"127.0.0.1:{PORT}"


def request(method: str, path: str, body: bytes | None = None, headers: dict[str, str] | None = None) -> tuple[int, dict, dict]:
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    conn.request(method, path, body=body, headers=headers or {})
    response = conn.getresponse()
    raw = response.read()
    parsed = json.loads(raw.decode("utf-8") or "{}") if raw else {}
    response_headers = {key.lower(): value for key, value in response.getheaders()}
    conn.close()
    return response.status, parsed, response_headers


def wait_for_server() -> None:
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            status, _, _ = request("GET", "/api/content")
            if status == 200:
                return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError("Server did not start.")


def multipart(fields: dict[str, str], file_path: Path) -> tuple[bytes, str]:
    boundary = "----EduStreamSmokeTest"
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.extend(
            [
                f"--{boundary}\r\n".encode("ascii"),
                f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode("ascii"),
                value.encode("utf-8"),
                b"\r\n",
            ]
        )

    chunks.extend(
        [
            f"--{boundary}\r\n".encode("ascii"),
            (
                f'Content-Disposition: form-data; name="file"; '
                f'filename="{file_path.name}"\r\n'
            ).encode("ascii"),
            b"Content-Type: application/octet-stream\r\n\r\n",
            file_path.read_bytes(),
            b"\r\n",
            f"--{boundary}--\r\n".encode("ascii"),
        ]
    )
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def main() -> int:
    env = os.environ.copy()
    env["PORT"] = str(PORT)
    env["STORAGE_MODE"] = "local"

    server = subprocess.Popen(
        [PYTHON, "app.py"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        wait_for_server()

        status, content, _ = request("GET", "/api/content")
        assert status == 200 and content.get("subjects"), "Expected seeded subjects"
        subject_id = str(content["subjects"][0]["id"])

        login_body = json.dumps({"username": "admin", "password": "admin123"}).encode("utf-8")
        status, login, headers = request(
            "POST",
            "/api/admin/login",
            login_body,
            {"Content-Type": "application/json", "Content-Length": str(len(login_body))},
        )
        assert status == 200 and login.get("ok"), "Admin login failed"
        cookie = headers["set-cookie"].split(";", 1)[0]

        paper_path = ROOT / "data" / "sample-paper.pdf"
        video_path = ROOT / "data" / "sample-video.mp4"
        paper_path.write_bytes(b"%PDF-1.4\n% EduStream smoke test\n")
        video_path.write_bytes(b"\x00\x00\x00\x18ftypmp42 EduStream smoke test")

        paper_body, paper_type = multipart(
            {"subject_id": subject_id, "title": "Smoke Paper", "year": "2026"},
            paper_path,
        )
        status, paper, _ = request(
            "POST",
            "/api/admin/papers",
            paper_body,
            {
                "Content-Type": paper_type,
                "Content-Length": str(len(paper_body)),
                "Cookie": cookie,
            },
        )
        assert status == 201 and paper.get("ok"), paper

        video_body, video_type = multipart(
            {"subject_id": subject_id, "title": "Smoke Video", "description": "API test"},
            video_path,
        )
        status, video, _ = request(
            "POST",
            "/api/admin/videos",
            video_body,
            {
                "Content-Type": video_type,
                "Content-Length": str(len(video_body)),
                "Cookie": cookie,
            },
        )
        assert status == 201 and video.get("ok"), video

        uploaded_subject = video["subjects"][0]
        paper_id = uploaded_subject["papers"][0]["id"]
        video_id = uploaded_subject["videos"][0]["id"]

        request("DELETE", f"/api/admin/papers/{paper_id}", headers={"Cookie": cookie})
        request("DELETE", f"/api/admin/videos/{video_id}", headers={"Cookie": cookie})
        paper_path.unlink(missing_ok=True)
        video_path.unlink(missing_ok=True)

        print("Smoke test passed: public content, admin login, paper upload, video upload, delete.")
        return 0
    finally:
        server.terminate()
        server.wait(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
