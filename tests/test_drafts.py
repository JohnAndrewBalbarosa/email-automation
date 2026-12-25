"""Drafting -> Uploading -> Verifying, and Deleting."""
import functools
import json
import threading
import unittest
from email import policy
from email.parser import BytesParser
from unittest import mock

from tests.world import World, main

CREATE = {"gmail": ("drafts", "create"), "work": ("message", "create"), "school": ("imap", "append")}
ORIGINAL = ("From: HR <hr@corp.example>\r\nReply-To: Jobs <jobs@corp.example>\r\nSubject: Interview\r\n"
            "Message-ID: <b@corp.example>\r\nReferences: <a@corp.example>\r\n\r\nHello")


class DraftingTests(World):
    def saved(self, draft_id: str):
        return BytesParser(policy=policy.default).parsebytes(
            self.sql("SELECT eml FROM drafts WHERE id = ?", draft_id)[0][0])

    def test_a_draft_goes_on_to_the_mailbox_of_every_provider(self):
        for account, words in CREATE.items():
            with self.subTest(account):
                code, answer = self.draft(account)
                self.assertEqual((code, answer["uploaded"], answer["sent"]), (0, True, False))
                self.assertEqual(list(self.box(account)), [answer["remote_draft_id"]])
                self.assertEqual(self.count(*words, account), 1)
        self.assertEqual(self.count("send"), 0)
        self.assertEqual(list((self.root / ".state/tmp").iterdir()), [])

    def test_local_only_calls_nothing(self):
        code, answer = self.draft("gmail", "--local-only")
        self.assertEqual((code, answer["uploaded"], self.calls()), (0, False, []))
        self.assertEqual(self.saved(answer["draft_id"])["To"], "hr@example.com")
        self.assertIn("ñ and 😀", self.saved(answer["draft_id"]).get_content())

    def test_reply_keeps_the_thread_and_takes_cc(self):
        self.rules({"when": ["--raw"], "stdout": ORIGINAL})
        (self.root / "body.txt").write_text("Thanks")
        _, answer = self.run_mail("reply-draft", "9", "--account", "gmail", "--from", "me@example.com",
                                  "--cc", "boss@corp.example", "--body-file", "body.txt", "--local-only")
        mail = self.saved(answer["draft_id"])
        self.assertEqual((mail["To"], mail["Cc"], mail["Subject"]),
                         ("jobs@corp.example", "boss@corp.example", "Re: Interview"))
        self.assertEqual((mail["In-Reply-To"], mail["References"]),
                         ("<b@corp.example>", "<a@corp.example> <b@corp.example>"))

    def test_files_that_may_not_go_out(self):
        files = self.root / "attachments"
        files.mkdir()
        for name in ("run.exe", "my-secret.txt", "ok.txt"):
            (files / name).write_text("x")
        (files / "link.txt").symlink_to(files / "ok.txt")
        (self.root / "outside.txt").write_text("x")
        for name in ("attachments/run.exe", "attachments/my-secret.txt", "attachments/link.txt", "outside.txt",
                     "attachments", "attachments/none.txt"):
            with self.subTest(name):
                self.assertEqual(self.draft("gmail", "--attach", name)[0], 1)
        code, answer = self.draft("gmail", "--attach", "attachments/ok.txt", "--body-file",
                                  ".state/config/ortie/config.toml")
        self.assertEqual(code, 1)
        self.assertIn("authentication", answer["error"])
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.draft("gmail", "--attach", "attachments/ok.txt")[1]["attachment_count"], 1)

    def test_limits_of_the_policy(self):
        rules = json.loads((self.root / "config/policy.json").read_text())
        many = [word for number in range(rules["max_recipients"]) for word in ("--cc", f"p{number}@example.com")]
        self.assertIn("count", self.draft("gmail", *many)[1]["error"])
        self.assertIn("Invalid", self.draft("gmail", "--cc", "nobody")[1]["error"])
        self.assertEqual(self.draft("gmail", "--cc", "a@b.example\nBcc: x@y.example")[0], 1)
        rules.update(trusted_recipient_domains=["corp.example"], block_untrusted_recipient_domains=True,
                     max_body_bytes=10)
        (self.root / "config/policy.json").write_text(json.dumps(rules))
        self.assertIn("size", self.draft()[1]["error"])
        rules["max_body_bytes"] = 1000
        (self.root / "config/policy.json").write_text(json.dumps(rules))
        self.assertIn("trusted", self.draft()[1]["error"])


class UploadingTests(World):
    def slow(self):
        return mock.patch.object(main, "Himalaya", functools.partial(main.Himalaya, timeout=0.4))

    def again(self, answer: dict) -> tuple[int, dict]:
        return self.run_mail("upload-draft", answer["draft_id"])

    def test_draft_is_still_named_when_the_store_breaks_after_the_upload(self):
        with mock.patch.object(main.MailStore, "finish_attempt", side_effect=OSError("disk full")):
            code, answer = self.draft()
        self.assertEqual((code, answer["uploaded"], answer["failed_at"]), (1, None, "Drafting"))
        self.assertTrue(answer["draft_id"] and answer["confirmation_token"])
        self.assertEqual(self.again(answer)[1]["uploaded"], True)  # Found there, not uploaded again.
        self.assertEqual(len(self.box("gmail")), 1)

    def test_lost_answer_after_upload_is_found_and_not_repeated(self):
        for account, words in CREATE.items():
            with self.subTest(account), self.slow():
                self.rules({"when": [*words], "done": True, "sleep": 2})
                code, answer = self.draft(account)
                self.assertEqual((code, answer["uploaded"]), (0, True))
                self.assertNotIn("upload_error", answer)
                self.assertEqual(len(self.box(account)), 1)

    def test_lost_answer_that_is_not_found_waits_before_a_new_try(self):
        with self.slow():
            self.rules({"when": ["create"], "sleep": 2})
            code, answer = self.draft()
        self.assertEqual((code, answer["uploaded"]), (1, None))
        self.assertTrue(answer["confirmation_token"])
        self.rules()
        self.assertEqual(self.again(answer)[1]["uploaded"], None)
        self.assertEqual(self.count("create"), 1)
        self.sql("UPDATE attempts SET started_at = started_at - 601")
        self.assertEqual(self.again(answer)[1]["uploaded"], False)
        self.assertEqual(self.again(answer)[1]["uploaded"], True)
        self.assertEqual(self.count("create"), 2)

    def test_refused_upload_keeps_the_local_draft_and_can_be_tried_again(self):
        self.rules({"when": ["create"], "exit": 1, "stderr": "login expired"})
        code, answer = self.draft()
        self.assertEqual((code, answer["uploaded"], answer["upload_error"]), (1, False, "login expired"))
        self.rules()
        self.assertEqual(self.again(answer)[1]["uploaded"], True)
        self.assertEqual(len(self.box()), 1)

    def test_no_net_while_verifying_says_not_known(self):
        self.rules({"when": ["drafts", "list"], "exit": 1, "stderr": "no network"})
        code, answer = self.draft()
        self.assertEqual((code, answer["uploaded"], answer["error"]), (1, None, "no network"))
        self.rules()
        self.assertEqual(self.again(answer)[1]["uploaded"], True)
        self.assertEqual(self.count("create"), 1)

    def test_missing_program_is_known_as_not_uploaded(self):
        self.tool.unlink()
        code, answer = self.draft()
        self.assertEqual((code, answer["uploaded"]), (1, False))
        self.assertEqual(self.sql("SELECT outcome FROM attempts"), [("not_sent",)])

    def test_changed_content_and_wrong_ids_are_never_uploaded(self):
        _, answer = self.draft("gmail", "--local-only")
        self.sql("UPDATE drafts SET eml = ?", b"To: evil@example.com\r\n\r\nx")
        self.assertIn("content changed", self.again(answer)[1]["error"])
        for wrong in ("../outside", "7d9f2c1e-0000-4000-8000-000000000000"):
            self.assertEqual(self.run_mail("upload-draft", wrong)[0], 1)
        self.assertEqual(self.calls(), [])

    def test_two_runs_at_once_upload_once(self):
        _, answer = self.draft("gmail", "--local-only")
        ports = main.build_ports(self.root)
        won, start = [], threading.Barrier(6)

        def claim() -> None:
            start.wait()
            try:
                won.append(ports.write.drafts.start_attempt(answer["draft_id"], "upload"))
            except ValueError:
                pass

        threads = [threading.Thread(target=claim) for _ in range(6)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(won), 1)


class DeletingTests(World):
    def ask(self, answer: dict) -> dict:
        return self.run_mail("delete-draft", answer["draft_id"])[1]

    def confirm(self, answer: dict, token: str) -> tuple[int, dict]:
        return self.run_mail("delete-draft", answer["draft_id"], "--confirm", token)

    def deletes(self) -> int:
        return sum("delete" in call for call in self.calls())

    def test_asks_first_then_deletes_both_and_keeps_the_local_text(self):
        for account in CREATE:
            with self.subTest(account):
                _, answer = self.draft(account)
                asked = self.ask(answer)
                self.assertEqual((asked["deleted"], asked["in_mailbox"], len(self.box(account))), (False, True, 1))
                code, done = self.confirm(answer, asked["delete_token"])
                self.assertEqual((code, done["deleted"], self.box(account)), (0, True, {}))
                self.assertEqual(self.sql("SELECT length(eml) > 0, delete_state FROM drafts WHERE id = ?",
                                          answer["draft_id"]), [(1, "deleted")])
                before = self.deletes()
                self.assertEqual(self.confirm(answer, asked["delete_token"])[1]["deleted"], True)
                self.assertEqual(self.deletes(), before)

    def test_tokens_never_look_like_a_flag(self):
        with mock.patch("secrets.token_bytes", return_value=b"\xf8" * 18):  # In base64 this starts with a dash.
            _, answer = self.draft("gmail", "--local-only")
            self.assertEqual(self.confirm(answer, self.ask(answer)["delete_token"])[1]["deleted"], True)
        self.assertRegex(answer["confirmation_token"], "^[0-9a-f]+$")

    def test_wrong_or_missing_token_deletes_nothing(self):
        _, answer = self.draft()
        self.assertEqual(self.confirm(answer, "guess")[0], 1)
        self.ask(answer)
        for token in ("guess", answer["confirmation_token"], "ñ"):
            self.assertEqual(self.confirm(answer, token)[0], 1)
        self.assertEqual((self.deletes(), len(self.box())), (0, 1))

    def test_sent_or_unsettled_mail_is_refused(self):
        _, answer = self.draft()
        token = self.ask(answer)["delete_token"]
        for outcome in ("sending", "unknown", "sent"):
            self.sql("DELETE FROM attempts WHERE kind = 'send'")
            self.sql("INSERT INTO attempts(draft_id, kind, outcome, started_at) VALUES(?, 'send', ?, 0)",
                     answer["draft_id"], outcome)
            code, refused = self.confirm(answer, token)
            self.assertEqual(code, 1)
            self.assertIn("Only drafts", refused["error"])
        self.assertEqual(self.deletes(), 0)

    def test_outlook_mail_that_is_no_longer_a_draft_is_never_deleted(self):
        _, answer = self.draft("work")
        token = self.ask(answer)["delete_token"]
        self.change_box(lambda box: next(iter(box.values())).update(draft=False), "work")
        self.assertEqual(self.confirm(answer, token)[0], 0)
        self.assertEqual((self.deletes(), len(self.box("work"))), (0, 1))

    def test_draft_edited_in_gmail_is_not_deleted(self):
        _, answer = self.draft()
        token = self.ask(answer)["delete_token"]
        self.change_box(lambda box: next(iter(box.values())).update(version="v2"))
        self.assertIn("changed in the mailbox", self.confirm(answer, token)[1]["error"])
        self.assertEqual(len(self.box()), 1)

    def test_failed_delete_can_be_finished_later(self):
        _, answer = self.draft()
        token = self.ask(answer)["delete_token"]
        self.rules({"when": ["delete"], "exit": 1, "stderr": "no network"})
        code, failed = self.confirm(answer, token)
        self.assertEqual((code, failed["deleted"]), (1, None))
        self.rules()
        self.assertEqual(self.confirm(answer, token)[1]["deleted"], True)
        self.assertEqual(self.box(), {})

    def test_a_draft_that_only_waits_in_the_queue_can_still_be_deleted(self):
        _, answer = self.draft("gmail", "--local-only")
        self.sql("INSERT INTO queue VALUES(?, 0)", answer["draft_id"])
        self.assertEqual(self.confirm(answer, self.ask(answer)["delete_token"])[1]["deleted"], True)
        code, refused = self.run_mail("send-draft", answer["draft_id"], "--confirm", answer["confirmation_token"])
        self.assertEqual((code, self.calls()), (1, []))
        self.assertIn("already deleted", refused["error"])

    def test_deleted_draft_is_not_uploaded_again(self):
        _, answer = self.draft("gmail", "--local-only")
        self.confirm(answer, self.ask(answer)["delete_token"])
        self.assertEqual(self.run_mail("upload-draft", answer["draft_id"])[0], 1)
        self.assertEqual(self.calls(), [])

    def test_the_port_has_no_other_way_to_delete(self):
        from ports.write import DraftWriter, MailWriter
        names = [name for port in (MailWriter, DraftWriter) for name in vars(port) if "delet" in name]
        self.assertEqual(sorted(names), ["ask_delete", "delete_draft", "mark_deleted", "mark_deleting"])


if __name__ == "__main__":
    unittest.main()
