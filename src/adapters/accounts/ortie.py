"""Ortie, the sign-in tool. It gets the token; we only open the page and hand it the answer."""
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

from adapters.accounts.browser import Waiter, open_page
from machine.job import Binding
from ports.errors import CallFailed
from shared.nodes.find_tool import find_tool

CONFIG = ".state/config/ortie/config.toml"
KNOWN_ERRORS = {"access_denied", "consent_required", "interaction_required", "invalid_client", "invalid_grant",
                "invalid_request", "invalid_scope", "login_required", "server_error", "temporarily_unavailable",
                "unauthorized_client", "unsupported_response_type"}


class Ortie:
    def __init__(self, root: Path, program: Path, hosts: dict[str, str]) -> None:
        self.root, self.program, self.hosts = root, program, hosts
        self.executable = Path(find_tool(str(root), "ortie"))

    def installed(self) -> bool:
        return self.executable.exists()

    def commands(self, account: str) -> dict[str, list[str]]:
        """What the settings files call to get a token or a secret, so none is written in them."""
        ours = [sys.executable, str(self.program), "token"]
        return {"read": [*ours, "read", "--account", account], "write": [*ours, "write", "--account", account],
                "client_secret": [*ours, "client-secret", "--account", account, "--client"],
                "token": [str(self.executable), "--config", CONFIG, "--account", account, "token", "show",
                          "--auto-refresh"]}

    def sign_in(self, binding: Binding, profile: str | None) -> None:
        with Waiter() as waiter:
            grant = self._grant(binding.account)
            link = self._link(grant, self.hosts[binding.provider], waiter.address)
            waiter.server.state = grant["state"]
            print(f"Sign in on this page. No mail is sent.\n{link}", file=sys.stderr, flush=True)
            open_page(link, profile)
            answer = waiter.wait()
            query = parse_qs(urlsplit(answer).query)
            if "error" in query:
                raise CallFailed("The sign-in was declined. " + self._codes(answer.replace("+", " ")))
            self._run(binding.account, ["auth", "resume", waiter.address.rstrip("/") + answer, "--state",
                                        grant["state"], "--pkce", grant["pkce_code_verifier"], "--redirect-uri",
                                        waiter.address])

    def _grant(self, account: str) -> dict:
        try:
            grant = json.loads(self._run(account, ["auth", "get"]))
        except ValueError as error:
            raise CallFailed("Ortie returned an invalid authorization handoff.") from error
        names = ("authorization_uri", "state", "pkce_code_verifier")
        if not isinstance(grant, dict) or not all(isinstance(grant.get(name), str) and grant[name] for name in names):
            raise CallFailed("Ortie authorization handoff is missing state or PKCE.")
        return grant

    @staticmethod
    def _link(grant: dict, host: str, address: str) -> str:
        """The page must be the real one of the vendor, and protected with our state and PKCE."""
        parsed = urlsplit(grant["authorization_uri"])
        if parsed.scheme != "https" or parsed.hostname != host or parsed.username or parsed.password:
            raise ValueError("Authorization endpoint does not match the selected provider.")
        query = parse_qs(parsed.query, keep_blank_values=True)
        if query.get("state") != [grant["state"]] or query.get("code_challenge_method") != ["S256"]:
            raise ValueError("Authorization link does not contain the expected state and PKCE method.")
        query["redirect_uri"] = [address]
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, urlencode(query, doseq=True), ""))

    def _run(self, account: str, args: list[str]) -> str:
        done = subprocess.run([str(self.executable), "--config", CONFIG, "--account", account, "--log-level", "error",
                               "--json", *args], cwd=self.root, text=True, capture_output=True, timeout=120, check=False)
        if done.returncode:  # The output may hold a token, so only known error names are passed on.
            raise CallFailed(f"Ortie stopped (exit {done.returncode}). {self._codes(done.stdout + ' ' + done.stderr)}")
        return done.stdout

    @staticmethod
    def _codes(text: str) -> str:
        found = re.findall(r"\bAADSTS\d{5,6}\b", text)
        found += [word for word in re.findall(r"\b[a-z_]{5,40}\b", text) if word in KNOWN_ERRORS]
        return ", ".join(list(dict.fromkeys(found))[:5])
