"""Cuts long mail text, so one mail cannot fill the whole answer."""

TEXT = {"body", "content", "html", "text", "html_body", "text_body"}


def trim_body(fetched: dict) -> list[dict]:
    longest = min(max(fetched["request"].get("max_body_chars", 8000), 256), 20000)
    return _trim(fetched["answers"], "", longest)


def _trim(value, key: str, longest: int):
    if isinstance(value, dict):
        return {name: _trim(inner, name.lower(), longest) for name, inner in value.items()}
    if isinstance(value, list):
        return [_trim(inner, key, longest) for inner in value]
    if isinstance(value, str) and key in TEXT and len(value) > longest:
        return value[:longest] + "...[TRUNCATED]"
    return value
