"""Takes the draft that was claimed."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"draft_id": job.draft["id"]}
