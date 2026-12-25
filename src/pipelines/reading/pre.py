"""Takes the request and the bound accounts."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"request": job.request, "bindings": job.bindings}
