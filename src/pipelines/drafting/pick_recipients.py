"""Who gets it, and the subject and thread it belongs to."""
from email.utils import getaddresses


def pick_recipients(asked: dict) -> dict:
    request, original = asked["request"], asked["original"]
    picked = {"to": request.get("to", []), "cc": request["cc"], "from": request["from_address"],
              "subject": request["subject"], "thread": {}, "policy": asked["policy"]}
    if original:
        source = original["Reply-To"] or original["From"]
        picked["to"] = [address for _, address in getaddresses([source]) if address]
        if picked["subject"] is None:
            old = original["Subject"]
            picked["subject"] = old if old.lower().startswith("re:") else f"Re: {old}"
        seen = f"{original['References']} {original['Message-ID']}".split()
        picked["thread"] = {"In-Reply-To": original["Message-ID"], "References": " ".join(dict.fromkeys(seen))}
    return picked
