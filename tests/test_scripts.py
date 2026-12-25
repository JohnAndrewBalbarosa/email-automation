"""The scripts around the program."""
import re
import subprocess
import sys
import unittest

from tests.world import HERE, World


class ScriptTests(World):
    def test_saved_sign_ins_move_to_the_new_file(self):
        path = self.root / ".state/config/ortie/config.toml"
        line = 'storage.read.command = ["py", "C:\\\\x\\\\src\\\\credential_store.py", "read", "--account", "one"]\n'
        path.write_text("[accounts.one]\n" + line)

        def move(*more: str) -> int:
            return subprocess.run([sys.executable, str(HERE / "scripts/move_sign_in.py"), "--root", str(self.root),
                                   *more], capture_output=True, check=False).returncode

        self.assertEqual(move(), 0)
        self.assertIn("credential_store.py", path.read_text())
        self.assertEqual(move("--yes"), 0)
        self.assertIn('src\\\\main.py", "token", "read", "--account", "one"]', path.read_text())
        self.assertIn(line, path.with_name("config.before-main.bak").read_text())

    def test_installer_versions_are_pinned(self):
        for name in ("install-tools.sh", "install-tools.ps1"):
            text = (HERE / "scripts" / name).read_text()
            self.assertRegex(text, r"v?\d+\.\d+\.\d+")
            self.assertTrue(re.search(r"\b[0-9a-f]{64}\b", text), name)

    def test_launcher_and_setup_script_reach_the_program(self):
        done = subprocess.run([str(HERE / "mailctl.sh"), "fly"], capture_output=True, text=True, check=False)
        self.assertIn("invalid choice", done.stdout)
        self.assertEqual(subprocess.run(["bash", "-n", str(HERE / "scripts/configure-account.sh")]).returncode, 0)


if __name__ == "__main__":
    unittest.main()
