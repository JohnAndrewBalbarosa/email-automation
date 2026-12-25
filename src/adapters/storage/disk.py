"""Project files: the policy and the folders mail may be saved to."""
import json
from pathlib import Path


class Disk:
    def __init__(self, root: Path) -> None:
        self.root = root

    def policy(self) -> dict:
        return json.loads((self.root / "config" / "policy.json").read_text(encoding="utf-8"))

    def resolve(self, path: str) -> str:
        """Absolute path with links and .. resolved; relative means inside the project."""
        return str((self.root / path).resolve())

    def load(self, path: str, most: int) -> dict:
        """A file the user named. Only the start is read when it is over the limit."""
        named = self.root / path
        real = named.resolve(strict=True)
        content = b""
        if real.is_file():
            with real.open("rb") as handle:
                content = handle.read(most + 1)
        return {"path": str(real), "name": real.name, "regular": real.is_file() and not named.is_symlink(),
                "too_big": len(content) > most, "content": content}

    def make_folder(self, folder: str) -> None:
        Path(folder).mkdir(parents=True, exist_ok=True)
