#!/usr/bin/env bash
set -euo pipefail

[[ ! -L "${1:?candidate directory required}" ]]
candidate=$(realpath "$1")
mode=${2:-verify}
[[ "$mode" == verify || "$mode" == --apply-only ]]
overlay=$(git rev-parse --show-toplevel)
[[ -d "$candidate" && "$candidate" != "$overlay" ]]
unexpected=$(find "$candidate" ! -type f ! -type d -print -quit)
[[ -z "$unexpected" ]] || { echo "Candidate contains a nonregular path: $unexpected" >&2; exit 1; }
cd "$overlay"

# Validate all changed paths before copying any files into this read-only job's checkout.
reject() { echo "Disallowed Gentoo candidate change: $1" >&2; exit 1; }
files=$(mktemp)
trap 'rm -f "$files"' EXIT
find "$candidate" -type f -print0 > "$files"
declare -A packages
updates=()
while IFS= read -r -d '' file; do
  rel=${file#"$candidate/"}
  [[ "$rel" =~ ^([A-Za-z0-9][A-Za-z0-9_.+-]*)/([A-Za-z0-9][A-Za-z0-9_.+-]*)/(.+)$ ]] || reject "$rel"
  package="${BASH_REMATCH[1]}/${BASH_REMATCH[2]}"
  name=${BASH_REMATCH[2]}
  filename=${BASH_REMATCH[3]}
  check=$rel
  while [[ "$check" != . ]]; do
    [[ ! -L "$check" ]] || reject "$rel"
    check=$(dirname -- "$check")
  done
  if [[ -f "$rel" ]] && cmp -s -- "$file" "$rel"; then continue; fi
  case "$filename" in
    Manifest) ;;
    metadata.xml)
      if [[ -e "$package" ]]; then
        policy="metadata/pull-packager/$package"
        [[ -f "$rel" && -f "$policy/before.xml" && -f "$policy/after.xml" ]] || reject "$rel"
        cmp -s -- "$rel" "$policy/before.xml" || reject "$rel"
        cmp -s -- "$file" "$policy/after.xml" || reject "$rel"
      fi
      ;;
    *)
      [[ ! -e "$rel" && "$filename" == "$name-"*.ebuild && "$filename" =~ ^[A-Za-z0-9_.+-]+\.ebuild$ ]] || reject "$rel"
      ;;
  esac
  [[ ! -d "$rel" ]] || reject "$rel"
  packages["$package"]=1
  updates+=("$rel")
done < "$files"

if (( ${#updates[@]} == 0 )); then exit 0; fi
mapfile -t dirs < <(printf '%s\n' "${!packages[@]}" | sort)
for package in "${dirs[@]}"; do
  [[ -f "$candidate/$package/Manifest" ]] || reject "$package/Manifest"
  compgen -G "$candidate/$package/${package##*/}-*.ebuild" >/dev/null || reject "$package (missing ebuild)"
done
for rel in "${updates[@]}"; do
  mkdir -p -- "$(dirname -- "$rel")"
  cp -- "$candidate/$rel" "$rel"
  git add -- "$rel"
done

if [[ "$mode" == verify ]]; then
  # The receiver already verifies release-index hashes and new distfiles.
  # Independently verify complete staged package manifests and G2 metadata.
  g2 manifest verify --check entries "${dirs[@]}"
  g2 lint package --fail-severity error --disable-rule Md5CacheMissing,UnstableOnly . "${dirs[@]}"
fi
