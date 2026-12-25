"""Takes the result or the error."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"result": job.result, "error": job.error, "run_id": job.run_id}
