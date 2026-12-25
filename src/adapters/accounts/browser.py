"""The browser side of a sign-in: opens the page and waits for the answer on this computer."""
import os
import secrets
import shutil
import subprocess
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

PAGE = b"Sign-in received. Codex Mail is finishing the connection; you can close this tab."


class Waiter:
    """Listens on this computer only, on a free port."""

    def __init__(self, seconds: float = 600) -> None:
        self.server = HTTPServer(("127.0.0.1", 0), Callback)
        self.server.timeout, self.server.answer, self.server.state = 1, None, ""
        self.seconds = seconds
        self.address = f"http://localhost:{self.server.server_port}/"

    def __enter__(self) -> "Waiter":
        return self

    def __exit__(self, *_) -> None:
        self.server.server_close()

    def wait(self) -> str:
        end = time.monotonic() + self.seconds
        while self.server.answer is None:
            if time.monotonic() >= end:
                raise TimeoutError("The sign-in timed out; use sign-in to try again.")
            self.server.handle_request()
        return self.server.answer


class Callback(BaseHTTPRequestHandler):
    def setup(self) -> None:
        self.request.settimeout(5)
        super().setup()

    def do_GET(self) -> None:
        if not fits(self.path, self.server.state):
            self.send_error(400, "Invalid authorization callback")
            return
        self.server.answer = self.path
        self.send_response(200)
        for name, value in (("Content-Type", "text/plain; charset=utf-8"), ("Content-Length", str(len(PAGE))),
                            ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer")):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(PAGE)

    def log_message(self, format: str, *args) -> None:
        """Silent: the path holds the authorization code."""


def fits(path: str, state: str) -> bool:
    """Exactly our state, and exactly one code or one error."""
    parsed = urlsplit(path)
    query = parse_qs(parsed.query, keep_blank_values=True)
    states, code, error = (query.get(name, []) for name in ("state", "code", "error"))
    return bool(not parsed.scheme and not parsed.netloc and parsed.path == "/" and state and len(states) == 1
                and secrets.compare_digest(states[0].encode(), state.encode())
                and len(code) + len(error) == 1 and (code + error)[0])


def open_page(link: str, profile: str | None) -> bool:
    if profile is None:
        return webbrowser.open(link)
    chrome = _chrome()
    if not chrome:
        raise OSError("Chrome unavailable; no fallback to the personal browser.")
    subprocess.Popen([chrome, f"--user-data-dir={Path(profile).resolve()}", "--new-tab", link],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def _chrome() -> str | None:
    if os.name != "nt":
        names = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
        return next((found for name in names if (found := shutil.which(name))), None)
    folders = [os.environ.get(name) for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    paths = [Path(folder) / "Google/Chrome/Application/chrome.exe" for folder in folders if folder]
    return next((str(path) for path in paths if path.is_file()), None)
