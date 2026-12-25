"""Takes only the words of the command."""
from machine.job import Job


def pre(job: Job) -> tuple[str, ...]:
    return job.argv
