"""Takes the new alias, its provider and the client file."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"binding": job.bindings[0], "client_file": job.request["oauth_client_file"]}
