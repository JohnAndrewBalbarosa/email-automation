"""Nothing private or dangerous goes into a mail."""
from pathlib import Path


def check_files(files: dict) -> dict:
    policy, body = files["policy"], files["body"]
    if not body["regular"] or not _inside(body["path"], [files["project"]]):
        raise ValueError("Body file must be a regular project-local file.")
    if _inside(body["path"], files["private"]):
        raise ValueError("Body file cannot come from tool or authentication directories.")
    if body["too_big"]:
        raise ValueError("Body file exceeds the configured size limit.")
    for one in files["attachments"]:
        name = one["name"].lower()
        if not one["regular"]:
            raise ValueError("Attachment must be a regular non-symlink file.")
        if not _inside(one["path"], files["allowed"]):
            raise ValueError("Attachment is outside the allowed roots.")
        if Path(name).suffix in {extension.lower() for extension in policy["blocked_extensions"]}:
            raise ValueError("Attachment extension is blocked by policy.")
        if any(part.lower() in name for part in policy["blocked_name_fragments"]):
            raise ValueError("Attachment filename matches a sensitive-name policy.")
        if one["too_big"]:
            raise ValueError("Attachment exceeds the configured size limit; use a Drive/OneDrive link.")
    return {"body": body["content"], "attachments": [(one["name"], one["content"]) for one in files["attachments"]]}


def _inside(path: str, folders: list[str]) -> bool:
    return any(Path(folder) == Path(path) or Path(folder) in Path(path).parents for folder in folders)
