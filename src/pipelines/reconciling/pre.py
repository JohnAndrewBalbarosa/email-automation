"""Takes the send whose end is not known."""
from machine.job import Job


def pre(job: Job) -> dict:
    send = job.draft["send"]
    return {"binding": job.bindings[0], "draft_id": job.draft["id"], "send": send, "ended": send["error"] or "lost", "age": 0}
