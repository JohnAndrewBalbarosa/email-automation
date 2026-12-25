"""Writes down how an attempt ended."""
from ports.write import WritePort


def save_outcome(write: WritePort, attempt: int, outcome: str, error: str = "", remote: dict | None = None) -> None:
    write.drafts.finish_attempt(attempt, outcome, error, remote or {})
