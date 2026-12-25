"""Takes what Ortie asks for."""
from machine.job import Job


def pre(job: Job) -> dict:
    return {"operation": job.request["operation"], "account": job.bindings[0].account,
            "kind": "client" if job.request["client"] else "token"}
