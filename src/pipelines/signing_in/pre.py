"""Takes the browser profile the user wants."""
from machine.job import Job


def pre(job: Job) -> str | None:
    return job.request["browser_profile"]
