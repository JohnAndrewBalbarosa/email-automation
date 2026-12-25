"""Takes the draft id, the token and the rules."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"draft_id": job.draft["id"], "confirm": job.request["confirm"], "binding": job.bindings[0]}
