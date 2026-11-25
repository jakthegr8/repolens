#!/usr/bin/env bash
# Puts the pinned gitleaks release in a folder, after checking its SHA-256 against the values pinned below.
# The checksums are kept here, rather than trusted from a file downloaded from the same release.
# Usage: scripts/fetch-gitleaks.sh <version> <folder>
set -euo pipefail

PINNED_VERSION="8.30.1"
version="${1:?version}"
dest="${2:?folder}"

if [[ "$version" != "$PINNED_VERSION" ]]; then
  echo "asked for gitleaks $version, but checksums are pinned for $PINNED_VERSION; update both together" >&2
  exit 1
fi
installed="$("$dest/gitleaks" version 2>/dev/null || true)"
if [[ "${installed#v}" == "$version" ]]; then  # release builds print 8.30.1, the image prints v8.30.1
  exit 0
fi

case "$(uname -s)_$(uname -m)" in
  Darwin_arm64) platform=darwin_arm64 sha=b40ab0ae55c505963e365f271a8d3846efbc170aa17f2607f13df610a9aeb6a5 ;;
  Darwin_x86_64) platform=darwin_x64 sha=dfe101a4db2255fc85120ac7f3d25e4342c3c20cf749f2c20a18081af1952709 ;;
  Linux_x86_64) platform=linux_x64 sha=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb ;;
  Linux_aarch64) platform=linux_arm64 sha=e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080 ;;
  *) echo "no pinned gitleaks build for $(uname -s) $(uname -m)" >&2; exit 1 ;;
esac

scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
curl -fsSL -o "$scratch/gitleaks.tar.gz" \
  "https://github.com/gitleaks/gitleaks/releases/download/v${version}/gitleaks_${version}_${platform}.tar.gz"
echo "$sha  $scratch/gitleaks.tar.gz" | shasum -a 256 -c - >/dev/null
tar -xzf "$scratch/gitleaks.tar.gz" -C "$scratch" gitleaks
mkdir -p "$dest"
install -m 0755 "$scratch/gitleaks" "$dest/gitleaks"
echo "gitleaks v$version installed in $dest"
