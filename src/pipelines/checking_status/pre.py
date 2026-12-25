"""Status needs nothing from the request."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {}
