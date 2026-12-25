"""Decides: ask first, delete, already gone, or refuse."""
import hashlib
import secrets


def check_deletable(draft: dict) -> dict:
    return {**draft, **dict(zip(("step", "reason"), _decide(draft)))}


def _decide(draft: dict) -> tuple[str, str]:
    status, remote = draft["status"], draft["remote"]
    if status == "deleted":
        return "gone", ""
    if status not in ("draft", "queued", "deleting"):
        return "refuse", f"This mail is {status}. Only drafts can be deleted."
    if draft["upload"].get("outcome") in ("sending", "unknown"):
        return "refuse", "Its upload is not settled yet. Use upload-draft first, so no copy is left behind."
    if remote["found"] and draft["remote_version"] and remote["version"] != draft["remote_version"]:
        return "refuse", "It was changed in the mailbox and the local copy does not have that change. " \
                         "Delete it there by hand if you are sure."
    if not draft["confirm"]:
        return "ask", ""
    given = hashlib.sha256(draft["confirm"].encode()).hexdigest()
    if not secrets.compare_digest(given, draft["delete_token_hash"]):
        return "refuse", "The delete token does not match this draft."
    return "delete", ""
