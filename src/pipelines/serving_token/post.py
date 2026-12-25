"""Hands the secret to Ortie or saves it. This answer is raw, so only a failure goes on to Answering."""
from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, found: dict, write: WritePort) -> tuple[Job, Outcome]:
    operation, failed = found["operation"], found["failed"]
    try:
        if operation == "write" and not failed:
            write.credentials.write(found["account"], found["kind"], found["payload"])
        elif operation == "delete":
            write.credentials.delete(found["account"], found["kind"])
        elif not failed:
            write.screen.pass_on(found["payload"])
    except (OSError, ValueError, TypeError) as error:
        failed = type(error).__name__
    write_log(write, job.run_id, "mail.token.served", "failure" if failed else "success", operation=operation,
              error=failed)
    if failed:
        raise RuntimeError(f"Credential operation failed ({failed}); no secret values were logged.")
    return job, Outcome.Served
