#!/usr/bin/env bash
# Debian/Linux entry point (same as mailctl.ps1 on Windows).
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$project_root/src/main.py" "$@"
