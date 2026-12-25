"""Takes the request, the account and the rules."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"request": job.request, "binding": job.bindings[0], "policy": job.policy}
