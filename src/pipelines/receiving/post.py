"""Puts the request, the rules and the bound accounts in the Job."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, picked: dict, write: WritePort) -> tuple[Job, Outcome]:
    write_log(write, job.run_id, "mail.command.started", command=picked["request"]["command"],
              providers=[binding.provider for binding in picked["bindings"]])
    job = replace(job, request=picked["request"], policy=picked["policy"], bindings=picked["bindings"])
    return job, Outcome[picked["route"]]
