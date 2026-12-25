"""Takes what Uploading knows about its try."""
import time

from machine.job import Job


def pre(job: Job) -> dict:
    upload = job.draft["upload"]
    return {"binding": job.bindings[0], "remote_draft_id": job.draft.get("remote_draft_id", ""),
            "message_id": job.draft.get("message_id", ""), "upload": upload,
            "ended": upload["error"], "age": time.time() - upload["started_at"]}
