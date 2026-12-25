"""Adds the state that failed to what was already done, like a saved draft."""

NOT_KNOWN = ("It is not known if it was sent. The draft is locked: use the same command in 5 minutes, and the sent mail "
             "is checked first. It will not be sent twice.")


def build_failure(failed: dict) -> dict:
    result = {**failed["result"], "failed_at": failed["failed_at"]}
    if result.get("sent", False) is None:
        result["send_advice"] = NOT_KNOWN
    return result
