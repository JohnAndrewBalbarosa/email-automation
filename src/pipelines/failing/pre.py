"""Takes which state failed and what was already done before that."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"failed_at": job.failed_at, "result": job.result}
