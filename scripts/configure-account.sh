#!/usr/bin/env bash
# Sets up a mail account, or signs in again with --authorize-only.
# Usage: scripts/configure-account.sh --provider gmail|outlook [--account ALIAS]
#        [--oauth-client-file FILE] [--browser-profile DIR] [--authorize-only | --configure-only]
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
for tool in ortie himalaya; do
  [ -x "$project_root/.tools/bin/$tool" ] || { echo "Run scripts/install-tools.sh first." >&2; exit 1; }
done

command=add-account provider="" account="" rest=()
while [ $# -gt 0 ]; do
  case "$1" in
    --provider) provider="${2:?--provider needs a value}"; shift 2 ;;
    --account) account="${2:?--account needs a value}"; shift 2 ;;
    --authorize-only) command=sign-in; shift ;;
    *) rest+=("$1"); shift ;;
  esac
done
case "$provider" in
  gmail|outlook) ;;
  *) echo "--provider must be gmail or outlook." >&2; exit 2 ;;
esac
[ "$command" = sign-in ] || rest+=(--provider "$provider")
exec "$project_root/mailctl.sh" "$command" --account "${account:-$provider}" "${rest[@]}"
