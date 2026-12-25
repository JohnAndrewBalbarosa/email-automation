"""Asks each bound account for the mail. Nothing changes in the mailbox."""
from ports.read import ReadFailed, ReadPort

MOST = 25


def fetch_mail(asked: dict, read: ReadPort) -> dict:
    request, bindings = asked["request"], asked["bindings"]
    if len(bindings) == 1:
        return {"request": request, "answers": [_ask(request, bindings[0], read)]}
    answers = []
    for binding in bindings:  # One account that fails must not hide the others.
        try:
            answers.append(_ask(request, binding, read))
        except ReadFailed as error:
            answers.append({"account": binding.account, "provider": binding.provider, "error": str(error)})
    return {"request": request, "answers": answers}


def _ask(request: dict, binding, read: ReadPort) -> dict:
    mailbox, limit = request["mailbox"], min(max(request.get("limit", 1), 1), MOST)
    if request["command"] == "inbox":
        operation, data = "messages.list", read.mail.list_messages(binding, mailbox, limit)
    elif request["command"] == "search":
        operation, data = "messages.search", read.mail.search_messages(binding, mailbox, request["query"], limit)
    else:
        operation, data = "messages.read", read.mail.read_message(binding, mailbox, request["message_id"])
    return {"provider": binding.provider, "account": binding.account, "operation": operation, "data": data}
