"""Takes the draft the user named, and if this run already had its turn with it."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"draft_id": job.request["draft_id"], "binding": job.bindings[0], "tried": job.draft.get("tried", False)}
