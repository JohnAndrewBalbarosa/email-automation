"""Takes the message, the folder and the folders that are allowed."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"folder": job.request["destination"], "allowed": job.policy["allowed_attachment_roots"]}
