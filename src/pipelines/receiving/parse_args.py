"""Turns the words of the command into one request."""
import argparse
import uuid

from shared.nodes.check_alias import check_alias


class Parser(argparse.ArgumentParser):
    def error(self, message: str):
        raise ValueError(message)  # The answer must stay JSON, so no usage text and no exit here.


def parse_args(argv: tuple[str, ...]) -> dict:
    account = Parser(add_help=False)
    account.add_argument("--account", action="append", required=True, type=check_alias,
                         help="alias of the account; repeat it for more, or 'all'")
    account.add_argument("--provider", help="only for an account that is not set up yet")

    parser = Parser(prog="mailctl", description="Mail with rules: read, draft, and send only after a yes.")
    commands = parser.add_subparsers(dest="command", required=True, parser_class=Parser)
    commands.add_parser("status", help="what is installed and signed in")

    inbox = commands.add_parser("inbox", parents=[account], help="newest mail")
    search = commands.add_parser("search", parents=[account], help="find mail")
    search.add_argument("query")
    for many in (inbox, search):
        many.add_argument("--mailbox", default="inbox")
        many.add_argument("--limit", type=int, default=5)

    read = commands.add_parser("read", parents=[account], help="one mail")
    read.add_argument("message_id")
    read.add_argument("--mailbox", default="inbox")
    read.add_argument("--max-body-chars", type=int, default=8000)

    download = commands.add_parser("download-attachment", parents=[account], help="save attachments")
    download.add_argument("message_id")
    download.add_argument("attachment_id", nargs="+")
    download.add_argument("--mailbox", default="inbox")
    download.add_argument("--destination", default="attachments")

    new = commands.add_parser("draft", parents=[account], help="write a new mail; nothing is sent")
    new.add_argument("--to", action="append", required=True)
    new.add_argument("--subject", required=True)
    reply = commands.add_parser("reply-draft", parents=[account], help="answer a mail; nothing is sent")
    reply.add_argument("message_id")
    reply.add_argument("--mailbox", default="inbox")
    reply.add_argument("--subject")
    for draft in (new, reply):
        draft.add_argument("--from", dest="from_address", required=True)
        draft.add_argument("--cc", action="append", default=[])
        draft.add_argument("--body-file", required=True)
        draft.add_argument("--attach", action="append", default=[])
        draft.add_argument("--local-only", action="store_true", help="do not put it in the drafts of the mailbox")

    upload = commands.add_parser("upload-draft", help="put a local draft in the drafts of its mailbox")
    delete = commands.add_parser("delete-draft", help="delete a draft; other mail cannot be deleted")
    send = commands.add_parser("send-draft", help="send this one draft, after a yes")
    for one in (upload, delete, send):
        one.add_argument("draft_id", type=lambda text: str(uuid.UUID(text)))
    delete.add_argument("--confirm", help="the token of the first, asking run")
    send.add_argument("--confirm", required=True, help="the confirmation_token of the draft")

    add = commands.add_parser("add-account", help="set up a new account and sign in")
    add.add_argument("--account", action="append", required=True, type=check_alias)
    add.add_argument("--provider", required=True)
    add.add_argument("--oauth-client-file", help="needed for Outlook; Gmail has a public one")
    add.add_argument("--configure-only", action="store_true", help="sign in later")
    again = commands.add_parser("sign-in", help="connect an account again")
    again.add_argument("--account", action="append", required=True, type=check_alias)
    for browser in (add, again):
        browser.add_argument("--browser-profile", help="open this Chrome profile, never the personal one")

    token = commands.add_parser("token", help="for Ortie only: its door to the credential store")
    token.add_argument("operation", choices=("read", "write", "delete", "client-secret"))
    token.add_argument("--account", action="append", required=True, type=check_alias)
    token.add_argument("--client", action="store_true")
    return vars(parser.parse_args(argv))
