"""Picks the credential store of this computer. Only ServingToken gets a token out of it."""
import json
import os
import shutil
import sys
from pathlib import Path

from adapters.credentials.private_file import PrivateFile
from adapters.credentials.secret_tool import SecretTool
from adapters.credentials.windows import Windows

CHOICES = {"file": PrivateFile, "secret-tool": SecretTool}


class Credentials:
    def __init__(self, root: Path) -> None:
        self.root = root

    @staticmethod
    def _open():
        if os.name == "nt":
            return Windows()
        choice = os.environ.get("CODEX_MAIL_CREDENTIAL_BACKEND", "").strip().lower()
        if choice and choice not in CHOICES:
            raise ValueError("CODEX_MAIL_CREDENTIAL_BACKEND must be 'secret-tool' or 'file'.")
        keyring = shutil.which("secret-tool") and os.environ.get("DBUS_SESSION_BUS_ADDRESS")
        return CHOICES[choice or ("secret-tool" if keyring else "file")]()

    def store_name(self) -> str:
        try:
            return self._open().name
        except (OSError, ValueError):
            return "unavailable"

    def secret(self, account: str, kind: str) -> bytes:
        store = self._open()
        return store.read(store.target(self.root, account, kind))

    def incoming(self) -> bytes:
        """What the calling program pipes in. One byte too many is enough to refuse it."""
        return sys.stdin.buffer.read(self._open().most + 1)

    def write(self, account: str, kind: str, payload: bytes) -> None:
        store = self._open()
        store.check_payload(payload)
        store.write(store.target(self.root, account, kind), payload)

    def delete(self, account: str, kind: str) -> None:
        store = self._open()
        store.delete(store.target(self.root, account, kind))

    def token_state(self, account: str) -> str:
        try:
            store = self._open()
            token = json.loads(store.read(store.target(self.root, account)))
            return "stored" if token.get("access_token") else "invalid"
        except FileNotFoundError:
            return "missing"
        except OSError:
            return "unavailable"
        except (ValueError, AttributeError):
            return "invalid"
