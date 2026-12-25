"""One file per credential that only the user can read."""
import hashlib
import os
import tempfile
from pathlib import Path

from adapters.credentials.base import CredentialStore


class PrivateFile(CredentialStore):
    name = "linux-file"

    def __init__(self) -> None:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
        self.folder = base / "codex-mail" / "credentials"

    def _path(self, target: str) -> Path:
        return self.folder / (hashlib.sha256(target.encode()).hexdigest() + ".json")

    def read(self, target: str) -> bytes:
        path = self._path(target)
        if not path.is_file():
            raise FileNotFoundError("Credential not found.")
        if path.stat().st_mode & 0o077:
            raise PermissionError("Credential file is readable by other users; refusing to use it.")
        return path.read_bytes()

    def write(self, target: str, payload: bytes) -> None:
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(self.folder, 0o700)
        handle, temporary = tempfile.mkstemp(dir=self.folder, prefix=".tmp-")  # 0600
        try:
            with os.fdopen(handle, "wb") as file:
                file.write(payload)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self._path(target))
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def delete(self, target: str) -> None:
        self._path(target).unlink(missing_ok=True)
