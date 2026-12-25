"""A whole project in a temporary folder, with a fake mail program. No test can reach a real mailbox."""
import contextlib
import io
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "src"))
import main  # noqa: E402

FAKE = """#!{python}
import json, pathlib, re, sys, time
here = pathlib.Path(__file__).parent
args = sys.argv[1:]
with open(here / "calls.jsonl", "a") as log:
    log.write(json.dumps(args) + "\\n")
box_path = here / "box.json"
box = json.loads(box_path.read_text()) if box_path.exists() else {}
account = args[args.index("--account") + 1]
mine = box.setdefault(account, {})


def mailbox():
    words = [word for word in args if not word.startswith("-")]
    text = " ".join(args)
    if "drafts create" in text or "message create" in text or "imap append" in text:
        eml = open(args[args.index("--") + 1], newline="").read()
        new = str(100 + len(mine))
        mine[new] = {"mid": re.search(r"(?im)^Message-ID:\\s*(\\S+)", eml)[1], "version": "v1", "draft": True, "eml": eml}
        return json.dumps({"message": "Gmail draft `%s` successfully created" % new}) if "gmail" in words else "{}"
    if "message send" in text:
        eml = open(args[args.index("--") + 1], newline="").read()
        given, mid = eml, re.search(r"(?im)^Message-ID:\\s*(\\S+)", eml)[1]
        if "gmail" in words:  # The real Gmail does this too.
            eml = re.sub(r"(?im)^Date:.*$", "Date: Thu, 01 Jan 2026 00:00:00 -0600", eml.replace(mid, "<new@mail.gmail.com>"))
            mid = "<new@mail.gmail.com>"
        mine["sent%d" % len(mine)] = {"mid": mid, "version": "v1", "draft": False, "eml": eml, "uid": 900 + len(mine),
                                      "at": time.time(), "given": given}
        return ""
    drafts = {key: value for key, value in mine.items() if value["draft"]}
    sent = {key: value for key, value in mine.items() if not value["draft"]}
    if "SENT" in words:
        return json.dumps({"ids": [{"id": key} for key in reversed(sent)], "next_page": None})
    if "messages get" in text:
        return json.dumps({"id": words[-1], "internal-date": str(int(mine[words[-1]]["at"] * 1000))})
    if "message read" in text and "--raw" in args and words[-1] in sent:
        return mine[words[-1]]["eml"]
    if "message get" in text:
        return json.dumps({"subject": "s", "body": mine[words[-1]]["version"]})
    if "Sent Items" in words:
        drafts = {str(value["uid"]): value for value in sent.values()}
    if "drafts list" in text:
        query = args[args.index("--query") + 1] if "--query" in args else ""
        found = [{"id": key, "message": {"id": value["version"]}} for key, value in drafts.items()
                 if not query or query == "rfc822msgid:" + value["mid"].strip("<>")]
        return json.dumps({"drafts": found, "next_page": None})
    if "message list" in text:
        return json.dumps({"messages": [{"id": key, "isDraft": value["draft"], "internetMessageId": value["mid"]}
                                        for key, value in mine.items()], "next_page": None})
    if "imap search" in text:
        return json.dumps({"ids": [{"id": int(key)} for key in drafts], "uid_mode": True})
    if "imap fetch" in text:
        return json.dumps({"messages": [{"uid": int(key), "size": 1, "envelope": {"message_id": value["mid"].strip("<>")}}
                                        for key, value in drafts.items()]})
    if "drafts delete" in text or "message delete" in text:
        del mine[args[-1]]
        return ""


for rule in json.loads((here / "rules.json").read_text()):
    if all(word in args for word in rule["when"]):
        if rule.get("done"):  # It happened, but the answer gets lost.
            mailbox()
            box_path.write_text(json.dumps(box))
        time.sleep(rule.get("sleep", 0))
        sys.stderr.write(rule.get("stderr", ""))
        sys.stdout.write(rule.get("stdout", ""))
        sys.exit(rule.get("exit", 0))
answer = mailbox()
if answer is None:
    sys.stderr.write("fake mail program: no rule for this command")
    sys.exit(9)
box_path.write_text(json.dumps(box))
sys.stdout.write(answer)
"""


class World(unittest.TestCase):
    ACCOUNTS = {"gmail": "gmail", "second": "gmail", "school": "imap", "work": "msgraph"}

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        (self.root / "config").mkdir()
        (self.root / "config/policy.json").write_text((HERE / "config/policy.json").read_text())
        (self.root / ".tools/bin").mkdir(parents=True)
        self.tool = self.root / ".tools/bin/himalaya"
        self.tool.write_text(FAKE.replace("{python}", sys.executable))
        self.tool.chmod(0o755)
        self.rules()
        self.configure(self.ACCOUNTS)
        environment = {"MAILCTL_ROOT": str(self.root), "XDG_DATA_HOME": str(self.root / "data"),
                       "CODEX_MAIL_CREDENTIAL_BACKEND": "file"}
        patch = mock.patch.dict(os.environ, environment)
        patch.start()
        self.addCleanup(patch.stop)

    def configure(self, accounts: dict[str, str]) -> None:
        for tool in ("himalaya", "ortie"):
            path = self.root / f".state/config/{tool}/config.toml"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(
                f'[accounts.{name}]\n{backend}.user-id = "me"\n' if tool == "himalaya" else
                f'[accounts.{name}]\nclient-id = "x"\nstorage.read.command = ["true"]\n'
                for name, backend in accounts.items()))

    def rules(self, *rules: dict) -> None:
        (self.tool.parent / "rules.json").write_text(json.dumps(rules))

    def calls(self) -> list[list[str]]:
        path = self.tool.parent / "calls.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def box(self, account: str = "gmail") -> dict:
        path = self.tool.parent / "box.json"
        return json.loads(path.read_text()).get(account, {}) if path.exists() else {}

    def change_box(self, change, account: str = "gmail") -> None:
        path = self.tool.parent / "box.json"
        box = json.loads(path.read_text())
        change(box[account])
        path.write_text(json.dumps(box))

    def count(self, *words: str) -> int:
        return sum(all(word in call for word in words) for call in self.calls())

    def sql(self, statement: str, *values) -> list[tuple]:
        with contextlib.closing(sqlite3.connect(self.root / ".state/mail.db")) as base, base:
            return base.execute(statement, values).fetchall()

    def draft(self, account: str = "gmail", *more: str) -> tuple[int, dict]:
        (self.root / "body.txt").write_text("Magandang araw, ñ and 😀.\n", encoding="utf-8")
        return self.run_mail("draft", "--account", account, "--from", "me@example.com", "--to", "hr@example.com",
                             "--subject", "Test", "--body-file", "body.txt", *more)

    def run_mail(self, *argv: str) -> tuple[int, dict]:
        screen = io.StringIO()
        with contextlib.redirect_stdout(screen):
            code = main.main(list(argv))
        return code, json.loads(screen.getvalue())

    def events(self) -> list[tuple]:
        with contextlib.closing(sqlite3.connect(self.root / ".state/mail.db")) as base:
            return base.execute("SELECT name, outcome, details FROM events ORDER BY id").fetchall()
