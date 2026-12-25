"""One JSON answer for every command. After a failure it keeps what was already done, like a saved draft."""
from shared.nodes.redact_text import redact_text


def build_reply(done: dict) -> dict:
    if done["error"]:
        return {"sent": False, **done["result"], "error": redact_text(done["error"]),
                "correlation_id": done["run_id"]}
    return done["result"]
