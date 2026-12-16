#!/usr/bin/env bash
set -euo pipefail

script=$(realpath "$(dirname "$0")/test-pull-packager-candidate.sh")
scope_script=$(realpath "$(dirname "$0")/receiver-package-scope.sh")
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

cat > "$scratch/receiver.txtar" <<'EOF'
-- sources.txt --
https://github.com/example/project
-- gentoo-packages.txt --
app-misc/pull-packager-bin arran4/pull-packager
app-misc/rdpm-bin arran4/rdpm
-- other.txt --
ignored
EOF
expected=$(printf '%s\n' app-misc/pull-packager-bin app-misc/rdpm-bin)
[[ "$(bash "$scope_script" "$scratch/receiver.txtar")" == "$expected" ]]
printf '%s\n' '-- gentoo-packages.txt --' 'app-misc/rdpm-bin arran4/rdpm' 'app-misc/rdpm-bin arran4/other' > "$scratch/duplicate.txtar"
if bash "$scope_script" "$scratch/duplicate.txtar" >/dev/null; then exit 1; fi
printf '%s\n' '-- sources.txt --' 'https://github.com/example/project' > "$scratch/missing.txtar"
if bash "$scope_script" "$scratch/missing.txtar" >/dev/null; then exit 1; fi
printf '%s\n' '-- gentoo-packages.txt --' '../bad arran4/rdpm' > "$scratch/invalid.txtar"
if bash "$scope_script" "$scratch/invalid.txtar" >/dev/null; then exit 1; fi
