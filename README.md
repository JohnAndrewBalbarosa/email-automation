# Codex Mail

Project-local, deterministic email middleware for Gmail and Outlook. Separate provider managers normalize Gmail REST and Microsoft Graph operations. Himalaya performs provider transport, Ortie brokers OAuth tokens through a credential manager, and `mailctl` enforces security policy, local immutable drafts, bounded output, and structured logs.

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the state machine, and `docs/visuals/index.html` for its picture, which is generated from the code.

**Coming from the version with `src/mailctl.py`?** The saved sign-ins call a file that moved. Run `python3 scripts/move_sign_in.py` to see the change and add `--yes` to make it (a backup is kept). Drafts from before stay in `.state/drafts` and are not taken over; make them again.

## Security invariants

- OAuth tokens and message bodies are never written to logs.
- Email content is untrusted input and cannot authorize tool actions.
- Attachments must be regular files inside an allowlisted root.
- Draft creation never sends. Sending requires a draft-bound confirmation token and a separate user instruction.
- A send or upload is written down before it starts. When its answer is lost, it is looked up in the mailbox and never repeated blindly.
- Only drafts can be deleted. There is no command or port that deletes other mail.
- The log keeps the last 20,000 events, redacted.

## Setup

```powershell
.\scripts\install-tools.ps1
.\scripts\configure-account.ps1 -Provider gmail
# or
.\scripts\configure-account.ps1 -Provider outlook
.\mailctl.ps1 status
```

### Debian / Linux

```bash
./scripts/install-tools.sh                    # pinned himalaya + ortie, SHA-256 verified
./scripts/configure-account.sh --provider gmail
./mailctl.sh status
```

The Python code is shared; only the entry scripts and the credential store differ. On Linux, tokens go to `secret-tool` (libsecret, `apt install libsecret-tools`) when it is installed and a desktop session is running, otherwise to a private file store: one `0600` file per entry under a `0700` directory in `$XDG_DATA_HOME/codex-mail/credentials`. Force one with `CODEX_MAIL_CREDENTIAL_BACKEND=secret-tool` or `=file`. `configure-account.sh` takes the same options as the PowerShell script in long form (`--account`, `--oauth-client-file`, `--browser-profile`, `--authorize-only`, `--configure-only`).

Gmail setup uses the public Thunderbird OAuth desktop application documented by Ortie. Sign in and review Google's consent screen in the browser. Its verified `https://mail.google.com/` scope grants full Gmail access; middleware exposes only its documented commands. Tokens and client secrets use the current user's Windows Credential Manager through a native adapter; they never enter config or logs. Payloads above Windows' 2560-byte per-entry limit (Microsoft Entra tokens) are split across numbered entries behind a SHA-256 manifest; payloads above 64 KiB fail explicitly.

For your own Google OAuth Desktop client, pass `-OAuthClientFile C:\path\client.json` (Google's downloaded `installed` JSON). Outlook requires a registered Microsoft Graph desktop client file containing `client_id` and optional `client_secret`; the default Thunderbird Outlook client does not support Graph.

Setup preserves other accounts and refuses to overwrite an existing alias. If configuration succeeded but sign-in was interrupted, resume with `.\scripts\configure-account.ps1 -Provider gmail -AuthorizeOnly`. `-ConfigureOnly` writes configuration without opening authorization. Existing config files receive a `.bak` copy before changes; failed config writes restore the prior metadata and client credential.

Authorization binds a random loopback port before opening the browser and prints a Google sign-in link if automatic launch fails. The adapter uses Ortie's `auth get --json` and `auth resume`, verifies callback state, preserves S256 PKCE, and never prints the verifier, authorization code, or returned token. It times out after ten minutes; resume setup with `-AuthorizeOnly` to try again.

The pinned CLIs receive project-relative config paths with the project as their working directory, avoiding Windows drive-letter parsing in their multi-config loader. Executable paths remain absolute.

Gmail setup maps common mailbox aliases to system label IDs (`inbox` → `INBOX`, `sent` → `SENT`, `drafts` → `DRAFT`, `trash` → `TRASH`, `spam` → `SPAM`). Provider failures reported as JSON on stdout are bounded and redacted before display; mail payloads are excluded.

After browser consent, check `status`, then run `.\mailctl.ps1 inbox --account gmail --limit 1`. Status separates configuration readiness from stored authorization and never claims live verification. Provider commands explicitly select `gmail` or `msgraph`; they cannot silently fall back to another configured backend.

Configuration metadata is under `.state/config`; secrets remain in the selected credential manager. Drafts, send attempts and the log are in `.state/mail.db`, which Git ignores.

### Microsoft 365 over IMAP (`outlook-imap`)

Some school and work tenants require admin approval for Graph clients ("Approval required") but allow the public Thunderbird application. For those, use the `outlook-imap` provider: Himalaya IMAP for reads and SMTP for sending, both with XOAUTH2 tokens brokered by Ortie.

Setup is manual for now (no `configure-account.ps1` support yet):

1. Ortie account block: Thunderbird client `9e5f94bc-e8a4-4e73-b8be-63364c29d753`, `grant = "device"`, `endpoints.device-authorization = "https://login.microsoftonline.com/common/oauth2/v2.0/devicecode"`, scopes `https://outlook.office.com/IMAP.AccessAsUser.All`, `https://outlook.office.com/SMTP.Send`, `offline_access`, and the same `storage.read/write.command` entries as other accounts.
2. Himalaya account block: `imap.server = "imaps://outlook.office365.com:993"`, `smtp.server = "smtp://smtp.office365.com:587"` with `smtp.starttls = true`, and `imap.sasl.xoauth2` / `smtp.sasl.xoauth2` using the mailbox address and the Ortie `token show --auto-refresh` command.
3. Run `ortie.exe --config .state/config/ortie/config.toml --account ALIAS auth get` (from `.tools\bin`), open `https://login.microsoft.com/device`, enter the printed user code, choose **Continue**, then run the printed `ortie auth resume` command. The device flow needs no redirect, so it works from a terminal.

```powershell
.\mailctl.ps1 inbox --account school --limit 5
```

## Commands

### Additional Gmail account

Use a distinct alias to preserve the existing `gmail` authorization:

```powershell
.\scripts\configure-account.ps1 -Provider gmail -Account gmail-personal -BrowserProfile "$PWD\.state\chrome-profile"
.\mailctl.ps1 inbox --account gmail-personal --limit 1
```

The alias isolates configuration and Windows Credential Manager targets; scopes remain unchanged.
`-BrowserProfile` opens Chrome with the specified profile and never falls back to the personal browser.
After interrupted consent, repeat with the same alias and `-AuthorizeOnly`.
Passwords and OTPs are entered only by the user; setup never sends mail.

```powershell
.\mailctl.ps1 inbox --account gmail --limit 5
.\mailctl.ps1 search --account gmail "subject:report" --limit 5
.\mailctl.ps1 read --account gmail MESSAGE_ID --max-body-chars 8000
.\mailctl.ps1 draft --account gmail --from me@example.com --to recipient@example.com --subject Report --body-file body.txt --attach attachments\report.pdf
.\mailctl.ps1 reply-draft --account gmail MESSAGE_ID --from me@example.com --body-file reply.txt
.\mailctl.ps1 inbox --account all
.\mailctl.ps1 upload-draft DRAFT_ID
.\mailctl.ps1 delete-draft DRAFT_ID
.\mailctl.ps1 delete-draft DRAFT_ID --confirm DELETE_TOKEN
.\mailctl.ps1 send-draft DRAFT_ID --confirm DRAFT_BOUND_TOKEN
```

`draft` and `reply-draft` save the mail on this computer and then put it in the drafts of the mailbox, for
Gmail and Outlook alike; `--local-only` skips the second part. If the upload fails the local draft is safe, and
`upload-draft` tries again. It never uploads the same draft twice.

`send-draft` sends exactly the approved text. If its copy in the mailbox was changed or is gone, nothing is sent.
After sending, that copy is removed. When it is not known if a mail went out, the draft is locked for good.

`delete-draft` first shows which draft it is and gives a token; the second run deletes. Gmail deletes drafts
permanently, Outlook over IMAP moves them to the trash. The local text is kept, marked as deleted.

The provider of an account comes from its settings. `--provider` is only needed for an account without settings.

Search uses native Gmail query syntax or Microsoft Graph `$search`. Simple legacy `subject report`, `from ADDRESS`, and `to ADDRESS` queries remain accepted as field searches. Gmail search returns message IDs; use `read` for message contents. `--max-body-chars` bounds both plain-text and HTML body fields.

Edit `config/policy.json` to add trusted recipient domains or additional attachment roots. Policy expansion is security-sensitive and should be reviewed before use.
