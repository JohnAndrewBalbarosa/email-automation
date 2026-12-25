"""An account alias is safe to use in file names and commands."""
import re


def check_alias(alias: str) -> str:
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", alias):
        raise ValueError("Account alias must be 1-64 lowercase letters, digits, _ or -.")
    return alias
