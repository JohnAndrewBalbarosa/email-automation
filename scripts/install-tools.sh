#!/usr/bin/env bash
# Debian/Linux version of install-tools.ps1: download pinned himalaya and ortie
# release archives, verify SHA-256, and install the binaries under .tools/bin.
set -euo pipefail

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
bin_dir="$project_root/.tools/bin"
download_dir="$project_root/.tools/downloads"

case "$(uname -m)" in
  x86_64|amd64) arch="x86_64" ;;
  aarch64|arm64) arch="aarch64" ;;
  *) echo "Unsupported CPU architecture: $(uname -m)" >&2; exit 1 ;;
esac

# name version sha256(x86_64) sha256(aarch64)  -- digests from the GitHub release assets
tools=(
  "himalaya 2.1.0 683a2ab8e1534f01e6bda3a69e204d564c31fbfbe20511fc7bc60b67f2e85884 c41adab4bc220ba816cdbf865a5df8dc3b358b39ec58b4be0ed2f64e46b1d182"
  "ortie 2.2.0 526972ac0b98eac66c943058de350c668d594e0898c8c6bb2d1b0348fafcdb52 667586c32ec3d087a40418014f286f0b8912001d32deef94edf668a634d898c6"
)

for cmd in curl tar sha256sum; do
  command -v "$cmd" >/dev/null || { echo "Missing required command: $cmd" >&2; exit 1; }
done

mkdir -p "$bin_dir" "$download_dir"
installed_json=""

for entry in "${tools[@]}"; do
  read -r name version sha_x86 sha_arm <<<"$entry"
  expected="$sha_x86"; [ "$arch" = "aarch64" ] && expected="$sha_arm"
  url="https://github.com/pimalaya/$name/releases/download/v$version/$name.$arch-linux.tgz"
  archive="$download_dir/$name-$version-$arch-linux.tgz"
  extract_dir="$download_dir/$name-$version-$arch"

  [ -f "$archive" ] || curl -fsSL --proto '=https' -o "$archive" "$url"

  actual="$(sha256sum "$archive" | cut -d' ' -f1)"
  if [ "$actual" != "$expected" ]; then
    rm -f "$archive"
    echo "SHA-256 mismatch for $name $version." >&2
    exit 1
  fi

  rm -rf "$extract_dir"; mkdir -p "$extract_dir"
  tar -xzf "$archive" -C "$extract_dir"
  binary="$(find "$extract_dir" -type f -name "$name" | head -n 1)"
  [ -n "$binary" ] || { echo "$name was not present in the verified archive." >&2; exit 1; }
  install -m 0755 "$binary" "$bin_dir/$name"

  digest="$(sha256sum "$bin_dir/$name" | cut -d' ' -f1)"
  installed_json+="${installed_json:+,}{\"name\":\"$name\",\"version\":\"$version\",\"path\":\"$bin_dir/$name\",\"sha256\":\"$digest\"}"
done

echo "{\"event\":\"mail.tools.install.completed\",\"outcome\":\"success\",\"tools\":[${installed_json}]}"
