"""Takes the account that just signed in."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"binding": job.bindings[0]}
