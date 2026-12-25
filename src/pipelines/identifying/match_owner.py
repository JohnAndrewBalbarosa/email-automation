"""One mailbox, one alias. The address itself is not kept, only its hash."""
import hashlib


def match_owner(found: dict) -> dict:
    account, address = found["binding"].account, found["address"].strip().lower()
    if not address:
        return {"owner": "", "problem": ""}
    owner = hashlib.sha256(address.encode()).hexdigest()
    before = found["owners"].get(account)
    twin = next((alias for alias, other in found["owners"].items() if other == owner and alias != account), None)
    problem = ""
    if twin:
        problem = f"This is the same mailbox as '{twin}'. Sign in again with the right one."
    elif before and before != owner:
        problem = "This is another mailbox than before. Sign in again with the right one."
    return {"owner": owner, "problem": problem}
