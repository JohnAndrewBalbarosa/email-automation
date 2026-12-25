"""Takes tokens, secrets and addresses out of a text before it is logged or shown as an error."""
import re

SECRET = re.compile(
    r"(?i)(bearer\s+[a-z0-9._~+/=-]+|access[_ -]?token\s*[:=]\s*\S+|"
    r"refresh[_ -]?token\s*[:=]\s*\S+|client[_ -]?secret\s*[:=]\s*\S+)")
ADDRESS = re.compile(r"(?i)(?<![\w.+-])[\w.+-]+@[\w.-]+\.[a-z]{2,}(?![\w.-])")


def redact_text(text: str) -> str:
    return ADDRESS.sub("[REDACTED_EMAIL]", SECRET.sub("[REDACTED_SECRET]", text))
