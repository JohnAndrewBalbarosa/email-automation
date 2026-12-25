"""Points saved sign-ins to src/main.py. They called src/credential_store.py, which is gone.

Shows what would change; --yes changes it and keeps a backup. No token is read or changed.
"""
import argparse
import tomllib
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    given = parser.parse_args()
    path = given.root / ".state/config/ortie/config.toml"
    if not path.exists():
        print("There are no saved sign-ins.")
        return 0
    old = path.read_text(encoding="utf-8-sig")
    # Inside a command list: "…/src/credential_store.py", "read" -> "…/src/main.py", "token", "read"
    new = old.replace('credential_store.py",', 'main.py", "token",')
    if new == old:
        print("Nothing to change.")
        return 0
    before, after = tomllib.loads(old)["accounts"], tomllib.loads(new)["accounts"]
    if set(before) != set(after) or "credential_store.py" in new:
        print("The file does not look as expected, so nothing was changed.")
        return 1
    print(f"{old.count('credential_store.py')} commands of {len(after)} accounts point to the old file.")
    if not given.yes:
        print("Nothing was changed yet. Run again with --yes.")
        return 0
    backup = path.with_name("config.before-main.bak")
    if backup.exists():
        print(f"{backup.name} already exists, so nothing was changed.")
        return 1
    backup.write_text(old, encoding="utf-8")
    temporary = path.with_name(".config-move.tmp")
    temporary.write_text(new, encoding="utf-8")
    temporary.replace(path)
    print(f"Changed. The old one is {backup.name}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
