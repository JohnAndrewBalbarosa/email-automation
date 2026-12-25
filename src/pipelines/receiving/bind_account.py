"""Ties every account in the request to its provider. After this no state asks which vendor it is."""
from ports.read import ReadPort

MANY = ("inbox", "search")


def bind_account(request: dict, read: ReadPort) -> dict:
    if "draft_id" in request:  # A saved draft already belongs to an account.
        draft = read.drafts.draft(request["draft_id"])
        known = read.accounts.backends().get(draft["account"], ())
        return {"request": request, "bindings": (read.mail.bind(draft["account"], draft["provider"], known),)}
    wanted = request.get("account")
    if not wanted:
        return {"request": request, "bindings": ()}
    known = read.accounts.backends()
    if request["command"] == "sign-in" and wanted[0] not in known:
        raise ValueError(f"Account '{wanted[0]}' is not set up; use add-account.")
    names = tuple(known) if "all" in wanted else tuple(dict.fromkeys(wanted))
    if not names:
        raise ValueError("No account is set up yet.")
    if len(names) > 1 and request["command"] not in MANY:
        raise ValueError(f"'{request['command']}' works on one account at a time.")
    bindings = tuple(read.mail.bind(name, request.get("provider"), known.get(name, ())) for name in names)
    return {"request": request, "bindings": bindings}
