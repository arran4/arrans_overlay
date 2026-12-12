#!/usr/bin/env bash
set -euo pipefail

script=$(realpath "$(dirname "$0")/test-pull-packager-candidate.sh")
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
git init -q "$scratch/overlay"
cd "$scratch/overlay"
candidate="$scratch/candidate"
allowed=app-misc/pull-packager-bin
mkdir -p "$candidate/$allowed" "$candidate/app-misc/unverified-bin"
printf '%s\n' 'EAPI=8' > "$candidate/$allowed/pull-packager-bin-1.0.ebuild"
printf '%s\n' 'EAPI=8' > "$candidate/app-misc/unverified-bin/unverified-bin-1.0.ebuild"
if bash "$script" "$candidate" "$allowed" > "$scratch/output" 2>&1; then
  echo 'Unexpected verification of an out-of-scope candidate' >&2
  exit 1
fi
grep -F 'File outside the receiver allowlist: app-misc/unverified-bin/unverified-bin-1.0.ebuild' "$scratch/output"
test -z "$(git status --porcelain)"
