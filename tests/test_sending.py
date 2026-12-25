"""Queueing -> Claiming -> Sending -> Reconciling. The one rule above all: never the same mail twice."""
import functools
import json
import threading
import unittest
from unittest import mock

from tests.world import World, main  # First: it makes the source folder importable.

from machine.job import Binding

FAIL = {"when": ["message", "send"], "exit": 1, "stderr": "refused"}
LOST = {"when": ["message", "send"], "sleep": 2}


class SendingTests(World):
    def send(self, answer: dict, token: str | None = None) -> tuple[int, dict]:
        return self.run_mail("send-draft", answer["draft_id"], "--confirm", token or answer["confirmation_token"])

    def sends(self) -> int:
        return self.count("message", "send")

    def slow(self):
        return mock.patch.object(main, "Himalaya", functools.partial(main.Himalaya, timeout=0.4))

    def status(self) -> list[str]:
        return [row[0] for row in self.sql("SELECT status FROM draft_status")]

    def test_every_provider_sends_once_and_cleans_its_draft(self):
        for account, backend in (("gmail", "gmail"), ("work", "msgraph"), ("school", "smtp")):
            with self.subTest(account):
                _, answer = self.draft(account)
                code, done = self.send(answer)
                self.assertEqual((code, done["sent"]), (0, True))
                self.assertEqual([mail["draft"] for mail in self.box(account).values()], [False])
                self.assertEqual(self.count("send", account, backend), 1)
                code, again = self.send(answer)
                self.assertEqual((code, self.count("send", account)), (1, 1))
                self.assertIn("already sent", again["error"])

    def test_exactly_the_approved_mail_goes_out(self):
        _, answer = self.draft("gmail", "--local-only")
        self.assertEqual(self.send(answer)[0], 0)
        sent = next(iter(self.box().values()))["given"].encode()
        self.assertEqual(sent, self.sql("SELECT eml FROM drafts")[0][0])

    def test_wrong_token_or_changed_text_sends_nothing(self):
        _, answer = self.draft("gmail", "--local-only")
        self.assertIn("does not match", self.send(answer, "guess")[1]["error"])
        self.assertEqual(self.status(), ["draft"])
        self.sql("UPDATE drafts SET eml = ?", b"To: evil@example.com\r\n\r\nx")
        self.assertIn("content changed", self.send(answer)[1]["error"])
        self.assertEqual(self.sends(), 0)

    def test_lost_answer_but_it_was_sent(self):
        for account in ("gmail", "work", "school"):
            with self.subTest(account), self.slow():
                self.rules({**LOST, "done": True})
                _, answer = self.draft(account)
                self.assertEqual(self.send(answer)[1]["sent"], True)
                self.send(answer)
                self.assertEqual(self.count("send", account), 1)

    def test_lost_answer_and_not_found_stays_locked_forever(self):
        _, answer = self.draft("gmail", "--local-only")
        self.rules(LOST)
        with self.slow():
            code, locked = self.send(answer)
        self.assertEqual((code, locked["sent"], self.status()), (1, None, ["unknown"]))
        self.rules()
        self.sql("UPDATE attempts SET started_at = 0")
        self.assertEqual(self.send(answer)[1]["sent"], None)
        self.assertEqual(self.sends(), 1)

    def test_locked_mail_that_shows_up_later_is_settled_without_sending(self):
        _, answer = self.draft("gmail", "--local-only")
        self.rules({**LOST, "done": True}, {"when": ["SENT"], "exit": 1, "stderr": "no network"})
        with self.slow():
            code, open_end = self.send(answer)
        self.assertEqual((code, open_end["sent"], self.status()), (1, None, ["unknown"]))
        self.rules()
        self.assertEqual(self.send(answer)[1]["sent"], True)
        self.assertEqual((self.sends(), self.status()), (1, ["sent"]))

    def test_refused_send_goes_back_to_draft_and_can_be_tried_again(self):
        _, answer = self.draft()
        self.rules(FAIL)
        code, refused = self.send(answer)
        self.assertEqual((code, refused["sent"], refused["send_error"]), (1, False, "refused"))
        self.assertEqual(self.status(), ["draft"])
        self.rules()
        self.assertEqual(self.send(answer)[1]["sent"], True)

    def test_error_after_it_was_sent_is_seen_in_the_sent_mail(self):
        _, answer = self.draft()
        self.rules({**FAIL, "done": True})
        self.assertEqual(self.send(answer)[1]["sent"], True)
        self.assertEqual(self.status(), ["sent"])

    def test_other_sent_mail_is_not_taken_for_this_one(self):
        for number, change in enumerate((("Test", "Other"), ("hr@", "other@"), ("Magandang", "Pangit"))):
            _, answer = self.draft("gmail", "--local-only")
            self.rules({**FAIL, "done": True}, {"when": ["SENT"], "exit": 1, "stderr": "no network"})
            self.send(answer)
            last = lambda box: [key for key in box if key.startswith("sent")][-1]
            self.change_box(lambda box: box[last(box)].update(eml=box[last(box)]["eml"].replace(*change)))
            self.rules()
            with self.subTest(change):
                self.assertIsNot(self.send(answer)[1]["sent"], True)
                self.assertNotIn("sent", self.status()[number:])

    def test_the_same_mail_from_before_is_not_taken_for_this_one(self):
        self.send(self.draft("gmail", "--local-only")[1])
        self.change_box(lambda box: [mail.update(at=mail["at"] - 3600) for mail in box.values()])
        _, answer = self.draft("gmail", "--local-only")
        self.rules(FAIL)
        self.assertEqual(self.send(answer)[1]["sent"], False)

    def test_missing_program_is_not_sent_and_not_locked(self):
        _, answer = self.draft("gmail", "--local-only")
        self.tool.unlink()
        self.assertEqual(self.send(answer)[1]["sent"], False)
        self.assertEqual(self.status(), ["draft"])

    def test_crash_in_the_middle(self):
        _, answer = self.draft("gmail", "--local-only")
        with mock.patch("adapters.providers.himalaya.Himalaya.run", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            self.send(answer)
        self.assertEqual(self.status(), ["sending"])
        self.assertIn("right now", self.send(answer)[1]["error"])
        self.sql("UPDATE attempts SET started_at = started_at - 400")
        self.assertEqual(self.send(answer)[1]["sent"], None)
        self.assertEqual((self.sends(), self.status()), (0, ["unknown"]))

    def test_mail_is_sent_but_the_store_breaks_right_after(self):
        _, answer = self.draft("gmail", "--local-only")
        real = main.MailStore.finish_attempt
        calls = []

        def breaks_once(self, *given):
            calls.append(1)
            if len(calls) == 1:
                raise OSError("disk full")
            return real(self, *given)

        with mock.patch.object(main.MailStore, "finish_attempt", breaks_once):
            code, stopped = self.send(answer)
        self.assertEqual((code, stopped["sent"], stopped["failed_at"]), (1, None, "Sending"))
        self.assertIn("will not be sent twice", stopped["send_advice"])
        self.assertIn("right now", self.send(answer)[1]["error"])
        self.sql("UPDATE attempts SET started_at = started_at - 400")
        self.assertEqual(self.send(answer)[1]["sent"], True)  # Found in the sent mail, not sent again.
        self.assertEqual((self.sends(), self.status()), (1, ["sent"]))

    def test_copy_changed_or_gone_in_the_mailbox_stops_the_send(self):
        for account in ("gmail", "work"):
            with self.subTest(account):
                _, answer = self.draft(account)
                self.change_box(lambda box: next(iter(box.values())).update(version="v2"), account)
                self.assertIn("changed in the mailbox", self.send(answer)[1]["error"])
                self.change_box(lambda box: box.clear(), account)
                self.assertIn("no longer in the drafts", self.send(answer)[1]["error"])
        self.assertEqual(self.sends(), 0)

    def test_no_net_before_the_send_sends_nothing(self):
        _, answer = self.draft()
        self.rules({"when": ["drafts", "list"], "exit": 1, "stderr": "no network"})
        code, stopped = self.send(answer)
        self.assertEqual((code, stopped["sent"], self.sends()), (1, False, 0))
        self.rules()
        self.assertEqual(self.send(answer)[1]["sent"], True)

    def test_copy_that_cannot_be_removed_does_not_undo_the_send(self):
        _, answer = self.draft()
        self.rules({"when": ["drafts", "delete"], "exit": 1, "stderr": "no network"})
        code, done = self.send(answer)
        self.assertEqual((code, done["sent"], done["copy_left_in_drafts"]), (0, True, "no network"))

    def test_rate_limit_is_per_account_and_the_draft_waits(self):
        rules = json.loads((self.root / "config/policy.json").read_text())
        rules["max_sends_per_10_minutes"] = 2
        (self.root / "config/policy.json").write_text(json.dumps(rules))
        answers = [self.draft("gmail", "--local-only")[1] for _ in range(3)]
        other = self.draft("second", "--local-only")[1]
        self.assertEqual([self.send(answer)[1]["sent"] for answer in answers], [True, True, False])
        self.assertEqual(self.send(other)[1]["sent"], True)
        self.assertEqual(self.status().count("queued"), 1)
        self.sql("UPDATE attempts SET started_at = started_at - 601")
        self.assertEqual(self.send(answers[2])[1]["sent"], True)

    def test_the_store_checks_again_in_the_last_step(self):
        """Another run can change the draft between the first look and the write."""
        _, answer = self.draft("gmail", "--local-only")
        drafts = main.build_ports(self.root).write.drafts
        with self.assertRaisesRegex(ValueError, "not sent"):  # Never queued.
            drafts.claim_send(answer["draft_id"], 5, 600)
        self.send(answer)
        with self.assertRaisesRegex(ValueError, "not deleted"):
            drafts.mark_deleting(answer["draft_id"])
        self.assertEqual(self.status(), ["sent"])

    def test_outlook_looks_again_right_before_it_deletes(self):
        _, answer = self.draft("work")
        self.change_box(lambda box: next(iter(box.values())).update(draft=False), "work")
        main.build_ports(self.root).write.mail.delete_draft(Binding("work", "outlook"), answer["remote_draft_id"])
        self.assertEqual((len(self.box("work")), self.count("delete")), (1, 0))

    def test_eight_runs_at_once_send_once(self):
        _, answer = self.draft("gmail", "--local-only")
        ports = main.build_ports(self.root)
        ports.write.drafts.join_queue(answer["draft_id"])
        won, start = [], threading.Barrier(8)

        def claim() -> None:
            start.wait()
            try:
                won.append(ports.write.drafts.claim_send(answer["draft_id"], 5, 600))
            except ValueError:
                pass

        threads = [threading.Thread(target=claim) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(won), 1)


if __name__ == "__main__":
    unittest.main()
