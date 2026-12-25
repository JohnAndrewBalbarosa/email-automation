"""Where a pinned command line tool is installed."""
import os


def find_tool(root: str, name: str) -> str:
    return os.path.join(root, ".tools", "bin", name + (".exe" if os.name == "nt" else ""))
