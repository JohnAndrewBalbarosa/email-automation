"""Receiving ties the account to its provider before anything else runs."""
import json
import unittest

from tests.world import World

EMPTY = {"when": [], "stdout": "[]"}


class BindingTests(World):
    def backend_of_last_call(self) -> str:
        call = self.calls()[-1]
        return call[call.index("--backend") + 1]

    def test_the_settings_pick_the_provider(self):
        self.rules(EMPTY)
        for account, backend in (("second", "gmail"), ("school", "imap"), ("work", "msgraph")):
            with self.subTest(account):
                code, answer = self.run_mail("inbox", "--account", account)
                self.assertEqual((code, self.backend_of_last_call()), (0, backend))
                self.assertEqual(answer["account"], account)

    def test_unknown_account_stops_before_any_call(self):
        code, answer = self.run_mail("inbox", "--account", "nobody")
        self.assertEqual(code, 1)
        self.assertIn("not set up", answer["error"])
        self.assertEqual(self.calls(), [])

    def test_wrong_provider_for_a_known_account_is_refused(self):
        code, answer = self.run_mail("inbox", "--account", "second", "--provider", "outlook")
        self.assertEqual(code, 1)
        self.assertIn("set up as gmail", answer["error"])
        self.assertEqual(self.calls(), [])

    def test_provider_can_be_given_for_an_account_without_settings(self):
        self.configure({})
        self.rules(EMPTY)
        self.assertEqual(self.run_mail("inbox", "--account", "new", "--provider", "google")[1]["provider"], "gmail")
        self.assertEqual(self.run_mail("inbox", "--account", "outlook")[1]["provider"], "outlook")

    def test_all_accounts_and_one_failure_does_not_hide_the_others(self):
        self.rules({"when": ["school"], "exit": 1, "stderr": "login expired for me@example.com"}, EMPTY)
        code, answer = self.run_mail("inbox", "--account", "all")
        rows = {row["account"]: row for row in answer["accounts"]}
        self.assertEqual((code, set(rows)), (0, set(self.ACCOUNTS)))
        self.assertIn("login expired", rows["school"]["error"])
        self.assertNotIn("example.com", json.dumps(answer))

    def test_one_mail_is_read_from_one_account_only(self):
        code, answer = self.run_mail("read", "7", "--account", "all")
        self.assertEqual(code, 1)
        self.assertIn("one account", answer["error"])

    def test_bad_words_still_get_a_json_answer(self):
        for words in ((), ("fly",), ("inbox",), ("inbox", "--account", "../x"), ("inbox", "--account", "gmail", "--no")):
            with self.subTest(words):
                code, answer = self.run_mail(*words)
                self.assertEqual((code, answer["sent"]), (1, False))
                self.assertTrue(answer["error"] and answer["correlation_id"])


if __name__ == "__main__":
    unittest.main()
