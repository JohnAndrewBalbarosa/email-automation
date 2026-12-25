"""Reading, Downloading and CheckingStatus."""
import json
import unittest

from tests.world import World, main


class LookingTests(World):
    def last(self) -> list[str]:
        return self.calls()[-1]

    def test_gmail_search_uses_its_own_api_and_labels(self):
        self.rules({"when": ["gmail", "messages"], "stdout": '{"messages":[]}'})
        self.run_mail("search", "--account", "gmail", "--mailbox", "Spam", "subject hello world")
        call = self.last()
        self.assertEqual(call[call.index("--label") + 1], "SPAM")
        self.assertEqual(call[call.index("--query") + 1], "subject:hello world")
        self.assertIn("--include-spam-trash", call)

    def test_outlook_search_uses_graph_and_keeps_native_syntax(self):
        self.rules({"when": ["msgraph", "message"], "stdout": "[]"})
        self.run_mail("search", "--account", "work", "hasAttachments:true")
        call = self.last()
        self.assertEqual(call[call.index("--search") + 1], "hasAttachments:true")

    def test_limit_stays_between_1_and_25(self):
        self.rules({"when": [], "stdout": "[]"})
        for given, used in (("999", "25"), ("0", "1"), ("7", "7")):
            self.run_mail("inbox", "--account", "gmail", "--limit", given)
            self.assertEqual(self.last()[self.last().index("--page-size") + 1], used)

    def test_long_body_is_cut_and_other_text_is_not(self):
        mail = {"subject": "s" * 900, "parts": [{"body": "é" * 900}]}
        self.rules({"when": ["read"], "stdout": json.dumps(mail)})
        _, answer = self.run_mail("read", "1", "--account", "gmail", "--max-body-chars", "300")
        self.assertEqual(answer["data"]["parts"][0]["body"], "é" * 300 + "...[TRUNCATED]")
        self.assertEqual(len(answer["data"]["subject"]), 900)

    def test_provider_failure_is_reported_and_redacted(self):
        self.rules({"when": [], "exit": 1, "stderr": "denied access_token=abc123 for me@example.com"})
        code, answer = self.run_mail("inbox", "--account", "gmail")
        self.assertEqual(code, 1)
        self.assertIn("denied", answer["error"])
        for secret in ("abc123", "me@example.com"):
            self.assertNotIn(secret, json.dumps(answer) + json.dumps(self.events()))

    def test_the_log_redacts_by_itself(self):
        from shared.effects.write_log import write_log
        write_log(main.build_ports(self.root).write, "run", "test", error="Bearer abc.def to me@example.com")
        self.assertEqual(json.loads(self.events()[-1][2]), {"error": "[REDACTED_SECRET] to [REDACTED_EMAIL]"})

    def test_unexplained_failure_never_shows_mail(self):
        self.rules({"when": [], "exit": 1, "stdout": '{"body":"private words"}'})
        self.assertNotIn("private", json.dumps(self.run_mail("read", "1", "--account", "gmail")[1]))

    def test_answer_that_is_not_json_is_a_failure(self):
        self.rules({"when": [], "stdout": "oops"})
        self.assertEqual(self.run_mail("inbox", "--account", "gmail")[0], 1)

    def test_missing_mail_program(self):
        self.tool.unlink()
        self.assertIn("not installed", self.run_mail("inbox", "--account", "gmail")[1]["error"])

    def test_attachments_go_only_to_allowed_folders(self):
        self.rules({"when": ["download"], "stdout": "saved"})
        (self.root / "attachments").mkdir()
        (self.root / "attachments/out").symlink_to(self.root.parent)
        for folder in ("/tmp", "attachments/../config", "attachments/out"):
            code, answer = self.run_mail("download-attachment", "1", "2", "--account", "gmail",
                                         "--destination", folder)
            self.assertEqual(code, 1)
            self.assertIn("outside", answer["error"])
        self.assertEqual(self.calls(), [])
        code, answer = self.run_mail("download-attachment", "1", "2", "3", "--account", "gmail",
                                     "--destination", "attachments/new")
        self.assertEqual((code, answer["data"]), (0, {"result": "saved"}))
        self.assertTrue((self.root / "attachments/new").is_dir())
        self.assertEqual(self.last()[-3:], ["1", "2", "3"])

    def test_status_opens_no_mailbox_and_shows_no_secret(self):
        from adapters.credentials.private_file import PrivateFile
        store = PrivateFile()
        store.folder.mkdir(parents=True)
        import hashlib
        path = store.folder / (hashlib.sha256(store.target(self.root, "gmail").encode()).hexdigest() + ".json")
        path.write_text('{"access_token":"very-secret"}')
        path.chmod(0o600)
        code, status = self.run_mail("status")
        rows = {row["account"]: row["authorization"] for row in status["accounts"]}
        self.assertEqual((code, rows["gmail"], rows["school"]), (0, "stored", "missing"))
        self.assertEqual(status["installed"], {"himalaya": True, "ortie": False})
        self.assertNotIn("very-secret", json.dumps(status) + json.dumps(self.events()))
        self.assertEqual(self.calls(), [])
        path.chmod(0o644)
        rows = {row["account"]: row["authorization"] for row in self.run_mail("status")[1]["accounts"]}
        self.assertEqual(rows["gmail"], "unavailable")

    def test_broken_settings_are_named_but_not_shown(self):
        (self.root / ".state/config/ortie/config.toml").write_text('secret = "sensitive')
        _, status = self.run_mail("status")
        self.assertEqual(status["configuration_errors"], ["ortie_config_invalid"])
        self.assertNotIn("sensitive", json.dumps(status))

    def test_broken_log_does_not_stop_the_command(self):
        (self.root / ".state/mail.db").write_text("this is not a database, just text " * 40)
        self.assertEqual(self.run_mail("status")[0], 0)

    def test_every_run_is_logged_from_start_to_end(self):
        self.run_mail("status")
        self.assertEqual([row[0] for row in self.events()],
                         ["mail.command.started", "mail.status.checked", "mail.command.completed"])


if __name__ == "__main__":
    unittest.main()
