#!/usr/bin/env bash
set -euo pipefail

. /etc/os-release
if [[ "${ID:-}" != ubuntu || "${VERSION_ID:-}" != 22.04 ]]; then
  echo "Native packages must be built on Ubuntu 22.04." >&2
  exit 1
fi

arch="$(dpkg --print-architecture)"
case "$arch" in
  amd64) archive=ubuntu; archive_host=archive.ubuntu.com ;;
  # ubuntu-ports is its own host, not a path under the amd64 archive.
  arm64) archive=ubuntu-ports; archive_host=ports.ubuntu.com ;;
  *) echo "Unsupported Ubuntu architecture." >&2; exit 1 ;;
esac

# Keep both operations on fresh indexes from the same authenticated archive.
# A package is served by exactly one pocket, and apt fetches it from the host
# whose index named it. On 2026-12-09 security.ubuntu.com still listed dbus and
# libdbus-1-3 1.12.20-2ubuntu4.3 as unreplaced after its pool had withdrawn the
# files (404 on every runner), while archive.ubuntu.com still served them, so
# a job that started on the security host died at exit 100. Try the full
# pocket set first, then the archive-only set, re-resolving metadata each time.
pocket_sets=(
  "jammy jammy-updates jammy-security jammy-backports"
  "jammy jammy-updates jammy-backports"
)

for index in "${!pocket_sets[@]}"; do
  apt_dir="$(mktemp -d)"
  chmod 755 "$apt_dir"
  mkdir -p "$apt_dir/lists/partial" "$apt_dir/cache/archives/partial"
  : > "$apt_dir/sources.list"
  for pocket in ${pocket_sets[$index]}; do
    echo "deb [arch=$arch signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] http://$archive_host/$archive/ $pocket main restricted universe multiverse" >> "$apt_dir/sources.list"
  done

  apt_options=(
    -o "Dir::Etc::sourcelist=$apt_dir/sources.list"
    -o "Dir::Etc::sourceparts=-"
    -o "Dir::State::lists=$apt_dir/lists"
    -o "Dir::Cache=$apt_dir/cache"
    -o "Acquire::Languages=none"
    -o "Acquire::Retries=3"
    -o "Acquire::http::Timeout=60"
    -o "Acquire::https::Timeout=60"
    -o "APT::Update::Error-Mode=any"
  )

  if apt-get "${apt_options[@]}" update \
    && DEBIAN_FRONTEND=noninteractive apt-get "${apt_options[@]}" install -y "$@"; then
    rm -rf "$apt_dir"
    exit 0
  fi
  echo "apt install failed from pocket set $((index + 1)); retrying with the next set" >&2
  rm -rf "$apt_dir"
done

echo "Could not install native build dependencies from any Ubuntu archive set." >&2
exit 1
