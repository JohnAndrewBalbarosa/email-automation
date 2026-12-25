"""What every credential store agrees on: the name of an entry and the shape of its content."""
import hashlib
import json
from pathlib import Path

MAX_BYTES = 65536
CHUNK_MARKER = "codex_mail_chunked"


class CredentialStore:
    name = ""
    most = MAX_BYTES

    def read(self, target: str) -> bytes:
        """Raises FileNotFoundError when there is no such entry."""
        raise NotImplementedError

    def write(self, target: str, payload: bytes) -> None:
        raise NotImplementedError

    def delete(self, target: str) -> None:
        """Deleting what is not there is fine."""
        raise NotImplementedError

    @staticmethod
    def target(root: Path, account: str, kind: str = "token") -> str:
        """Same name as before the redesign, so nobody has to sign in again."""
        identity = hashlib.sha256(str(root.resolve()).lower().encode()).hexdigest()[:16]
        return f"CodexMail:{identity}:{account}:{kind}"

    @staticmethod
    def check_payload(payload: bytes) -> None:
        if not payload or len(payload) > MAX_BYTES:
            raise ValueError(f"Credential payload must contain 1 to {MAX_BYTES} bytes.")
        document = json.loads(payload)
        if not isinstance(document, dict):
            raise TypeError("Credential payload must be a JSON object.")
        if CHUNK_MARKER in document:
            raise ValueError("Credential payload uses a reserved key.")
