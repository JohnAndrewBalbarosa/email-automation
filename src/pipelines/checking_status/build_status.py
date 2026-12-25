"""Makes the status answer."""


def build_status(state: dict) -> dict:
    rows = [{"account": name, "provider": binding.provider, "configuration_ready": name in state["tokens"],
             "authorization": state["tokens"].get(name, "not_configured"),
             "live_verified": False}  # Nothing was asked from the mailbox.
            for name, binding in state["bindings"].items()]
    return {"installed": state["installed"], "accounts": rows, "configuration_errors": state["accounts"]["errors"],
            "credential_backend": state["credential_store"], "providers": state["providers"], "sent": False}
