"""The user said yes to exactly this draft."""
import hashlib
import secrets


def check_token(draft: dict) -> bool:
    given = hashlib.sha256(draft["confirm"].encode()).hexdigest()
    return secrets.compare_digest(given, draft["token_hash"])
