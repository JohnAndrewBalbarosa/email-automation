"""Takes the draft id and the token, if there is one."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"draft_id": job.request["draft_id"], "confirm": job.request["confirm"], "binding": job.bindings[0]}
