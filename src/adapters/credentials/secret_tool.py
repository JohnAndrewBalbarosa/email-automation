"""The desktop keyring, over secret-tool. Secrets only travel through pipes."""
import shutil
import subprocess

from adapters.credentials.base import CredentialStore

ATTRIBUTE = "codex-mail-target"


class SecretTool(CredentialStore):
    name = "linux-secret-tool"

    def __init__(self) -> None:
        self.executable = shutil.which("secret-tool")
        if not self.executable:
            raise OSError("secret-tool is not installed (Debian: libsecret-tools).")

    def read(self, target: str) -> bytes:
        done = self._run(["lookup", ATTRIBUTE, target])
        if done.returncode or not done.stdout:
            raise FileNotFoundError("Credential not found.")
        return done.stdout

    def write(self, target: str, payload: bytes) -> None:
        if self._run(["store", "--label", f"Codex Mail {target}", ATTRIBUTE, target], payload).returncode:
            raise OSError("secret-tool could not store the credential.")

    def delete(self, target: str) -> None:
        if self._run(["clear", ATTRIBUTE, target]).returncode:
            raise OSError("secret-tool could not delete the credential.")

    def _run(self, args: list[str], payload: bytes | None = None) -> subprocess.CompletedProcess:
        return subprocess.run([self.executable, *args], input=payload, capture_output=True, timeout=30, check=False)
