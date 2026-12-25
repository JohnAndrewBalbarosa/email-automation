"""The mail is still exactly the one that was checked and approved."""
import hashlib
import secrets


def check_content(draft: dict) -> dict:
    if not secrets.compare_digest(hashlib.sha256(draft["eml"]).hexdigest(), draft["eml_sha256"]):
        raise ValueError("Draft content changed; create a new draft.")
    return draft
