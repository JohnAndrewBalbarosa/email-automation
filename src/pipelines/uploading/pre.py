"""Takes the draft the user named."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"draft_id": job.request["draft_id"], "policy": job.policy}
