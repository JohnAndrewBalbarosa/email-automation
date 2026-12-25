"""Which kind of work the command is."""

ROUTES = {"status": "Status", "inbox": "Read", "search": "Read", "read": "Read", "download-attachment": "Download",
          "draft": "Draft", "reply-draft": "Draft", "upload-draft": "Upload", "delete-draft": "Delete", "send-draft": "Send",
          "add-account": "Account", "sign-in": "SignIn", "token": "Token"}


def pick_route(bound: dict, policy: dict) -> dict:
    return {**bound, "policy": policy, "route": ROUTES[bound["request"]["command"]]}
