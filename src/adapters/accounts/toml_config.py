"""The account settings of Himalaya and Ortie. No secrets are in these files."""
import tomllib
import uuid
from pathlib import Path


class TomlConfig:
    def __init__(self, root: Path) -> None:
        self.folder = root / ".state" / "config"

    def _accounts(self, tool: str) -> dict:
        path = self.folder / tool / "config.toml"
        if not path.exists():
            return {}
        accounts = tomllib.loads(path.read_text(encoding="utf-8-sig")).get("accounts", {})
        if not isinstance(accounts, dict):
            raise ValueError(f"The accounts in the {tool} config are not a table.")
        return {name: value for name, value in accounts.items() if isinstance(value, dict)}

    def backends(self) -> dict[str, tuple[str, ...]]:
        return {name: tuple(value) for name, value in self._accounts("himalaya").items()}

    def add(self, account: str, parts: dict[str, str]) -> None:
        """Adds the account to both files, with a backup. When one fails, both go back to what they were."""
        old, new = {}, {}
        for tool, part in parts.items():
            if account in self._accounts(tool):
                raise ValueError("Account already exists; use sign-in to connect it again.")
            path = self.folder / tool / "config.toml"
            old[path] = path.read_text(encoding="utf-8-sig") if path.exists() else None
            new[path] = f"{(old[path] or '').rstrip()}\n\n{part}".lstrip()
            tomllib.loads(new[path])
        try:
            for path, text in new.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                if old[path] is not None:
                    path.with_name(f"config.{uuid.uuid4().hex}.bak").write_text(old[path], encoding="utf-8")
                self._replace(path, text)
        except OSError:
            for path, text in old.items():
                if text is None:
                    path.unlink(missing_ok=True)
                else:
                    self._replace(path, text)
            raise

    @staticmethod
    def _replace(path: Path, text: str) -> None:
        temporary = path.with_name(f".config-{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(text, encoding="utf-8")
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)

    def state(self) -> dict:
        """What is set up. A broken file is named, its content is not shown."""
        found: dict = {"backends": {}, "signed_up": (), "errors": []}
        try:
            found["backends"] = self.backends()
        except (OSError, ValueError):
            found["errors"].append("himalaya_config_invalid")
        try:
            found["signed_up"] = tuple(name for name, value in self._accounts("ortie").items()
                                       if value.get("client-id") and value.get("storage"))
        except (OSError, ValueError):
            found["errors"].append("ortie_config_invalid")
        return found
