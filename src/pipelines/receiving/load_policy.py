"""Reads the rules every later state works under."""
from ports.read import ReadPort


def load_policy(argv: tuple[str, ...], read: ReadPort) -> dict:
    return read.settings.policy()
