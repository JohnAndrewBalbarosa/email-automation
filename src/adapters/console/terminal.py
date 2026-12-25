"""The screen. One JSON object per command."""
import json
import sys


class Terminal:
    def pass_on(self, payload: bytes) -> None:
        """Raw bytes for the program that called us, like Ortie asking for its token."""
        sys.stdout.buffer.write(payload)
        sys.stdout.buffer.flush()

    def warn(self, text: str) -> None:
        print(text, file=sys.stderr, flush=True)

    def show(self, value: dict) -> None:
        # Mail text is any language; the Windows console default cannot encode it.
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print(json.dumps(value, separators=(",", ":"), ensure_ascii=False), flush=True)
