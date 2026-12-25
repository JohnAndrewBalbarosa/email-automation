"""Connecting -> SigningIn -> Identifying, and the token door for Ortie."""
import contextlib
import io
import json
import subprocess
import sys
import threading
import tomllib
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

from tests.world import HERE, World, main  # First: it makes the source folder importable.

from adapters.accounts import browser
from adapters.accounts.ortie import Ortie
from adapters.credentials import windows

ORTIE = """#!{python}
import json, pathlib, subprocess, sys, tomllib
from urllib.parse import urlencode
here, args = pathlib.Path(__file__).parent, sys.argv[1:]
plan = json.loads((here / "ortie.json").read_text())
if plan.get("fail"):
    print(plan["fail"]); sys.exit(1)
if args[-1] == "get":
    query = urlencode({"state": "our-state", "code_challenge_method": "S256", "redirect_uri": "http://localhost"})
    print(json.dumps({"authorization_uri": "https://" + plan["host"] + "/auth?" + query, "state": "our-state",
                      "pkce_code_verifier": "private-verifier"}))
else:
    config = tomllib.loads(pathlib.Path(".state/config/ortie/config.toml").read_text())
    command = config["accounts"][args[args.index("--account") + 1]]["storage"]["write"]["command"]
    sys.exit(subprocess.run(command, input=json.dumps({"access_token": "private-token"}).encode()).returncode)
"""


class AccountTests(World):
    ACCOUNTS: dict[str, str] = {}

    def setUp(self) -> None:
        super().setUp()
        for path in (self.root / ".state/config").glob("*/config.toml"):
            path.unlink()
        tool = self.root / ".tools/bin/ortie"
        tool.write_text(ORTIE.replace("{python}", sys.executable))
        tool.chmod(0o755)
        self.ortie(host="accounts.google.com")
        self.mailbox("me@example.com")
        self.answer = {"code": "private-code"}
        patch = mock.patch.object(browser.webbrowser, "open", side_effect=self.visit)
        self.opened = patch.start()
        self.addCleanup(patch.stop)
        self.said = io.StringIO()

    def ortie(self, **plan) -> None:
        (self.root / ".tools/bin/ortie.json").write_text(json.dumps(plan))

    def mailbox(self, address: str) -> None:
        self.rules({"when": ["profile", "get"], "stdout": json.dumps({"email": address, "mail": address})})

    def visit(self, link: str) -> bool:
        address = parse_qs(urlsplit(link).query)["redirect_uri"][0]
        page = address + "?" + urlencode({"state": "our-state", **self.answer})

        def visitor() -> None:
            with contextlib.suppress(OSError):
                urlopen(page, timeout=5).close()

        threading.Thread(target=visitor, daemon=True).start()
        return True

    def run_mail(self, *argv: str) -> tuple[int, dict]:
        with contextlib.redirect_stderr(self.said):
            return super().run_mail(*argv)

    def add(self, account: str = "new", *more: str) -> tuple[int, dict]:
        return self.run_mail("add-account", "--account", account, "--provider", "gmail", *more)

    def settings(self, tool: str) -> dict:
        return tomllib.loads((self.root / f".state/config/{tool}/config.toml").read_text())["accounts"]

    def token_state(self, account: str) -> str:
        return main.Credentials(self.root).token_state(account)

    def test_new_account_from_nothing_to_ready(self):
        code, answer = self.add()
        self.assertEqual((code, answer["authorized"]), (0, True), answer)
        self.assertEqual(self.token_state("new"), "stored")
        row = self.run_mail("status")[1]["accounts"][0]
        self.assertEqual((row["account"], row["provider"], row["authorization"]), ("new", "gmail", "stored"))
        everything = self.said.getvalue() + json.dumps(answer) + json.dumps(self.events())
        for secret in ("private-token", "private-verifier", "private-code", "me@example.com"):
            self.assertNotIn(secret, everything)

    def test_settings_hold_commands_and_no_secret(self):
        self.add("new", "--configure-only")
        self.opened.assert_not_called()
        self.assertNotIn("client_secret", (self.root / ".state/config/ortie/config.toml").read_text())
        ortie, himalaya = self.settings("ortie")["new"], self.settings("himalaya")["new"]
        self.assertEqual(ortie["storage"]["read"]["command"][2:], ["token", "read", "--account", "new"])
        self.assertEqual((ortie["pkce"], ortie["extras"]["access_type"]), ("s256", "offline"))
        self.assertEqual(himalaya["mailbox"]["alias"]["drafts"], "DRAFT")
        self.assertIn("--auto-refresh", himalaya["gmail"]["auth"]["token"]["command"])

    def test_same_mailbox_twice_is_refused_and_its_token_is_gone(self):
        self.add("one")
        code, answer = self.add("two")
        self.assertEqual((code, answer["authorized"]), (1, False))
        self.assertIn("'one'", answer["error"])
        self.assertEqual((self.token_state("one"), self.token_state("two")), ("stored", "missing"))

    def test_signing_in_with_another_mailbox_is_refused(self):
        self.add("one")
        self.mailbox("other@example.com")
        code, answer = self.run_mail("sign-in", "--account", "one")
        self.assertEqual(code, 1)
        self.assertIn("another mailbox", answer["error"])

    def test_new_account_stays_set_up_when_the_sign_in_breaks(self):
        with mock.patch.object(main.Ortie, "sign_in", side_effect=OSError("no browser")):
            code, answer = self.add()
        self.assertEqual((code, answer["configured"], answer["authorized"], answer["failed_at"]), (1, True, False, "Connecting"))
        self.assertIn("no browser", answer["error"])
        code, answer = self.run_mail("sign-in", "--account", "new")  # The brother takes it from here.
        self.assertEqual((code, answer["authorized"]), (0, True), answer)

    def test_existing_account_keeps_everything(self):
        self.add("one", "--configure-only")
        before = (self.settings("ortie"), main.Credentials(self.root).secret("one", "client"))
        self.assertIn("already exists", self.add("one", "--configure-only")[1]["error"])
        self.assertEqual(before, (self.settings("ortie"), main.Credentials(self.root).secret("one", "client")))
        self.add("two", "--configure-only")
        self.assertEqual(set(self.settings("himalaya")), {"one", "two"})
        self.assertEqual(len(list((self.root / ".state/config/ortie").glob("*.bak"))), 1)

    def test_failed_save_takes_back_everything(self):
        real, calls = main.TomlConfig._replace, []

        def second_fails(path, text):
            calls.append(path)
            if len(calls) == 2:
                raise OSError("disk full")
            real(path, text)

        with mock.patch.object(main.TomlConfig, "_replace", staticmethod(second_fails)):
            self.assertEqual(self.add()[0], 1)
        self.assertEqual(list((self.root / ".state/config").glob("*/config.toml")), [])
        with self.assertRaises(FileNotFoundError):
            main.Credentials(self.root).secret("new", "client")

    def test_broken_settings_are_not_written_over(self):
        path = self.root / ".state/config/ortie/config.toml"
        path.write_text("broken = ")
        self.assertEqual(self.add()[0], 1)
        self.assertEqual(path.read_text(), "broken = ")

    def test_outlook_needs_a_client_file(self):
        words = ("add-account", "--account", "work", "--provider", "outlook", "--configure-only")
        self.assertIn("client file", self.run_mail(*words)[1]["error"])
        (self.root / "client.json").write_text('{"installed":{"client_id":"id","client_secret":"private-client"}}')
        self.assertEqual(self.run_mail(*words, "--oauth-client-file", "client.json")[0], 0)
        self.assertIn("msgraph", self.settings("himalaya")["work"])
        self.assertNotIn("private-client", (self.root / ".state/config/ortie/config.toml").read_text())

    def test_wrong_page_is_never_opened(self):
        self.ortie(host="evil.example")
        self.assertIn("does not match", self.add()[1]["error"])
        self.opened.assert_not_called()

    def test_declined_or_failed_sign_in_shows_only_known_codes(self):
        self.answer = {"error": "access_denied", "error_description": "AADSTS65001 private words"}
        _, answer = self.add()
        self.assertIn("access_denied, AADSTS65001", ", ".join(sorted(answer["error"].split(". ")[1].split(", "),
                                                                    reverse=True)))
        self.assertNotIn("private", json.dumps(answer))
        self.ortie(fail='invalid_grant {"access_token":"private-token"}')
        _, answer = self.run_mail("sign-in", "--account", "new")
        self.assertIn("invalid_grant", answer["error"])
        self.assertNotIn("private", json.dumps(answer))

    def test_callback_takes_only_our_state_and_one_answer(self):
        self.assertTrue(browser.fits("/?state=ours&code=x", "ours"))
        for path in ("/?state=wrong&code=x", "/?state=ours", "/favicon.ico", "/?state=ours&code=x&code=y",
                     "/?state=ours&code=x&error=denied", "/?state=ours&code=", "/?state=%E2%98%83&code=x",
                     "https://evil.example/?state=ours&code=x", "/?state=&code=x"):
            with self.subTest(path):
                self.assertFalse(browser.fits(path, "ours"))
        self.assertFalse(browser.fits("/?state=&code=x", ""))

    def test_chosen_profile_never_falls_back_to_the_personal_browser(self):
        with mock.patch.object(browser, "_chrome", return_value=None):
            self.assertIn("Chrome", self.add("new", "--browser-profile", "x")[1]["error"])
        self.opened.assert_not_called()

    def test_nobody_answers(self):
        with browser.Waiter(seconds=0) as waiter, self.assertRaises(TimeoutError):
            waiter.wait()

    def test_token_door_as_ortie_uses_it(self):
        def door(*words: str, given: bytes = b"") -> subprocess.CompletedProcess:
            command = Ortie(self.root, HERE / "src/main.py", {}).commands("one")["read"][:3]
            return subprocess.run([command[0], "-B", *command[1:], *words, "--account", "one"], input=given,
                                  capture_output=True, timeout=20)

        self.configure({"one": "gmail"})
        token = json.dumps({"access_token": "x" * 9000}).encode()
        self.assertEqual(door("read").returncode, 1)
        self.assertEqual(door("write", given=token).returncode, 0)
        self.assertEqual(door("read").stdout, token)
        for bad in (b"", b"[]", b"private no json", b'{"a":"' + b"x" * 70000 + b'"}'):
            refused = door("write", given=bad)
            self.assertEqual((refused.returncode, refused.stdout), (1, b""))
            self.assertNotIn(b"private", refused.stderr)
            self.assertIn(b"no secret values were logged", refused.stderr)
        self.assertIn({"state": "ServingToken"}, [json.loads(row[2]) for row in self.events()])
        self.assertEqual(door("read").stdout, token)
        door("write", "--client", given=b'{"client_secret":"s"}')
        self.assertEqual(door("client-secret", "--client").stdout, b"s")
        self.assertEqual((door("delete").returncode, door("delete").returncode), (0, 0))
        self.assertEqual(door("read").stdout, b"")
        self.assertNotIn("xxxx", json.dumps(self.events()))


class WindowsTests(unittest.TestCase):
    """The Windows calls themselves need Windows; this checks how long tokens are split."""

    def setUp(self) -> None:
        self.store = windows.Windows.__new__(windows.Windows)
        self.entries: dict[str, bytes] = {}

        def entry(target: str) -> bytes:
            if target not in self.entries:
                raise FileNotFoundError
            return self.entries[target]

        self.store._entry, self.store._store = entry, self.entries.__setitem__
        self.store._remove = lambda target: self.entries.pop(target, None)

    def test_long_then_short_then_gone(self):
        long, short = json.dumps({"access_token": "é" * 6000}).encode(), b'{"access_token":"x"}'
        self.store.write("t", long)
        self.assertEqual(self.store.read("t"), long)
        self.assertTrue(all(len(entry) <= windows.MOST_PER_ENTRY for entry in self.entries.values()))
        self.entries["t:part1"] = b"broken"
        with self.assertRaises(ValueError):
            self.store.read("t")
        self.store.write("t", short)
        self.assertEqual(self.entries, {"t": short})
        self.store.write("t", long)
        self.store.delete("t")
        self.assertEqual(self.entries, {})


if __name__ == "__main__":
    unittest.main()
