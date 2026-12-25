"""Saves the attachments."""
from dataclasses import replace

from machine.job import Job
from machine.state import Outcome
from ports.write import WritePort
from shared.effects.write_log import write_log


def post(job: Job, folder: str, write: WritePort) -> tuple[Job, Outcome]:
    binding, request = job.bindings[0], job.request
    write.files.make_folder(folder)
    data = write.mail.download_attachments(binding, request["mailbox"], request["message_id"],
                                           request["attachment_id"], folder)
    write_log(write, job.run_id, "mail.attachments.downloaded", provider=binding.provider,
              count=len(request["attachment_id"]))
    result = {"provider": binding.provider, "account": binding.account, "operation": "attachments.download",
              "data": data}
    return replace(job, result=result), Outcome.Downloaded
