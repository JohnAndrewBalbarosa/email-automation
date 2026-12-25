"""The mail program every provider goes through. It runs one command and says what is known after."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

from ports.errors import CallFailed, CallTimeout, NotStarted
from shared.nodes.find_tool import find_tool
from shared.nodes.redact_text import redact_text


class Himalaya:
    def __init__(self, root: Path, timeout: float = 120) -> None:
        self.root = root
        self.executable = Path(find_tool(str(root), "himalaya"))
        self.timeout = timeout

    def installed(self) -> bool:
        return self.executable.exists()

    def run_with_mail(self, args: list[str], eml: bytes) -> str:
        """The mail goes over a private file that is gone right after."""
        try:
            folder = self.root / ".state" / "tmp"
            folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            handle = tempfile.NamedTemporaryFile(dir=folder, suffix=".eml", delete=False)  # 0600
        except OSError as error:
            raise NotStarted(f"The mail could not be prepared ({type(error).__name__}).") from error
        path = Path(handle.name)
        try:
            with handle:
                handle.write(eml)
            return self.run([*args, "--", str(path)])
        except OSError as error:
            raise NotStarted(f"The mail could not be prepared ({type(error).__name__}).") from error
        finally:
            path.unlink(missing_ok=True)

    def run(self, args: list[str]) -> str:
        if not self.installed():
            raise NotStarted("Himalaya is not installed; run the install-tools script in scripts/.")
        command = [str(self.executable), "--config", ".state/config/himalaya/config.toml",
                   "--log-level", "error", *args]
        try:
            # Himalaya writes UTF-8; the Windows default code page fails on emoji and CJK.
            done = subprocess.run(command, cwd=self.root, env=self._environment(), text=True, encoding="utf-8",
                                  errors="replace", capture_output=True, timeout=self.timeout, check=False)
        except subprocess.TimeoutExpired as error:
            raise CallTimeout(f"Himalaya did not finish within {self.timeout} seconds.") from error
        except OSError as error:
            raise NotStarted(f"Himalaya could not be started ({type(error).__name__}).") from error
        if done.returncode:
            raise CallFailed(self._message(done) or f"Himalaya exited with {done.returncode}.")
        return done.stdout

    def _environment(self) -> dict[str, str]:
        return {**os.environ, "XDG_CONFIG_HOME": str(self.root / ".state" / "config"),
                "ORTIE_CONFIG": ".state/config/ortie/config.toml"}

    @staticmethod
    def _message(done: subprocess.CompletedProcess) -> str:
        """The error text only. Other output may hold mail, so it is never passed on."""
        if done.stderr.strip():
            return redact_text(done.stderr)[-512:]
        try:
            payload = json.loads(done.stdout)
        except ValueError:
            return ""
        error = payload.get("error") if isinstance(payload, dict) else None
        return redact_text(error)[-512:] if isinstance(error, str) else ""
