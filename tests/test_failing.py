"""Failures meet in Failing, right before Answering."""
import json
import unittest
from unittest import mock

from tests.world import World, main  # First: it makes the source folder importable.

from machine import gate
from machine.state import Outcome, State


class FailingTests(World):
    def test_failures_meet_right_before_the_answer(self):
        own_way = {State.Failing: State.Answering, State.Answering: State.Done}  # Or it would go round in circles.
        for (state, outcome), following in gate.NEXT.items():
            if outcome is Outcome.Failed:
                self.assertIs(following, own_way.get(state, State.Failing), state)
        self.assertEqual({following for (state, _), following in gate.NEXT.items() if state is State.Failing},
                         {State.Answering})

    def test_no_failure_can_go_round_in_circles(self):
        """Every state is made to fail, over and over: each run must still end."""
        def broken(job, ports):
            raise OSError("broken")

        table = main.pipelines.PIPELINES
        ports = main.build_ports(self.root)
        with mock.patch.dict(table, {name: broken for name in table if name is not State.Failing}):
            for first in table:
                job, state, steps = main.Job(argv=()), first, 0
                while state not in (State.Waiting, State.Done):
                    job, state = main.pipelines.run(state, job, ports)
                    steps += 1
                    self.assertLess(steps, 10, first)

    def test_one_parent_and_no_chain(self):
        """add-account and sign-in are brothers under Receiving, and so are a new draft and a saved one."""
        after = {state: {b for (a, _), b in gate.NEXT.items() if a is state} for state in State}
        for one, other in ((State.Connecting, State.SigningIn), (State.Drafting, State.Uploading)):
            self.assertLessEqual({one, other}, after[State.Receiving])
            self.assertFalse(other in after[one] or one in after[other])

    def test_the_answer_and_the_log_name_the_state(self):
        code, answer = self.run_mail("read", "1", "--account", "nobody")
        self.assertEqual((code, answer["failed_at"]), (1, "Receiving"))
        rows = [json.loads(details) for name, _, details in self.events() if name == "mail.state.failed"]
        self.assertEqual(rows, [{"state": "Receiving"}])

    def test_an_answer_still_comes_when_failing_itself_breaks(self):
        with mock.patch.dict(main.pipelines.PIPELINES, {State.Failing: mock.Mock(side_effect=OSError)}):
            code, answer = self.run_mail("read", "1", "--account", "nobody")
        self.assertEqual(code, 1)
        self.assertIn("not set up", answer["error"])


if __name__ == "__main__":
    unittest.main()
