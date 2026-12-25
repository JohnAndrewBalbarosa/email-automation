"""Send it, look it up first, or nothing left to do."""
import time

STILL_BUSY = 300  # Seconds. A call may take 120, so an older one was cut off.


def pick_next(queue: dict) -> dict:
    row, status = queue["row"], queue["row"]["status"]
    if queue["tried"]:
        step = "Empty"
    elif status in ("draft", "queued"):
        step = "Next"
    elif status == "unknown" or status == "sending" and time.time() - row["send"]["started_at"] > STILL_BUSY:
        step = "NeedsCheck"
    elif status == "sending":
        raise ValueError("Another run is sending this draft right now.")
    else:
        raise ValueError(f"This draft is already {status}.")
    return {"step": step, "row": row}
