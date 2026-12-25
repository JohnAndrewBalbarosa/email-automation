"""Writes one event. Every text in it is redacted first."""
from datetime import UTC, datetime

from ports.write import WritePort
from shared.nodes.redact_text import redact_text


def write_log(write: WritePort, run_id: str, name: str, outcome: str = "success", **details) -> None:
    write.log.emit({
        "run_id": run_id, "name": name, "outcome": outcome,
        "severity": "info" if outcome == "success" else "error",
        "details": {key: redact_text(value) if isinstance(value, str) else value for key, value in details.items()},
        "at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    })
