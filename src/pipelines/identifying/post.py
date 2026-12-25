"""Keeps whose mailbox it is. A token of the wrong mailbox is thrown away, so nothing goes out from it."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, matched: dict, write: WritePort) -> tuple[Job, Outcome]:
    binding = job.bindings[0]
    if matched["problem"]:
        write.credentials.delete(binding.account, "token")
        write_log(write, job.run_id, "mail.account.wrong_owner", "blocked", provider=binding.provider)
        return replace(job, result={**job.result, "authorized": False, "error": matched["problem"]},
                       exit_code=1), Outcome.WrongOwner
    if matched["owner"]:
        write.drafts.save_owner(binding, matched["owner"])
    write_log(write, job.run_id, "mail.account.identified", provider=binding.provider)
    return replace(job, result={**job.result, "authorized": True}), Outcome.Identified
