#!/usr/bin/env bash
set -euo pipefail

# The independent verifier runs only inside the disposable stage3.
if [[ "${2:-}" == --verify-native-cache ]]; then
  overlay=$(realpath "${1:?overlay directory required}")
  atom=${3:?exact package atom required}
  [[ "$atom" =~ ^=([A-Za-z0-9][A-Za-z0-9_.+-]*)/([A-Za-z0-9][A-Za-z0-9_.+-]*)$ ]]
  category=${BASH_REMATCH[1]}
  pf=${BASH_REMATCH[2]}
  shopt -s nullglob
  recipes=("$overlay/$category"/*/"$pf.ebuild")
  [[ ${#recipes[@]} == 1 && -f "${recipes[0]}" && ! -L "${recipes[0]}" ]]
  package=${recipes[0]%/*}
  package=${package##*/}
  [[ "$pf" == "$package-"* ]]
  expected="$overlay/metadata/md5-cache/$category/$pf"
  [[ -f "$expected" && ! -L "$expected" ]]
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  chmod 0755 "$tmp"
  repo="$tmp/repo"
  mkdir -p "$repo/metadata" "$repo/$category/$package"
  cp -- "$overlay/metadata/layout.conf" "$repo/metadata/"
  cp -a -- "$overlay/profiles" "$repo/profiles"
  if [[ -d "$overlay/eclass" ]]; then cp -a -- "$overlay/eclass" "$repo/eclass"; fi
  cp -- "${recipes[0]}" "$repo/$category/$package/"
  name=$(cat "$repo/profiles/repo_name")
  [[ "$name" == arrans-overlay ]]
  # Only this exact PVR exists in the scratch repository. egencache's
  # package filter is CP, not CPV; no other revisions can be generated.
  master_root=$(realpath "${4:-/var/db/repos}")
  [[ "$master_root" != *$'\n'* && "$master_root" != *$'\r'* ]]
  for master in gentoo guru hyproverlay; do
    [[ "$(cat "$master_root/$master/profiles/repo_name")" == "$master" ]]
  done
  repos=$(printf '%s\n' \
    '[DEFAULT]' 'main-repo = gentoo' \
    '[gentoo]' "location = $master_root/gentoo" 'auto-sync = no' \
    '[guru]' "location = $master_root/guru" 'auto-sync = no' \
    '[hyproverlay]' "location = $master_root/hyproverlay" 'auto-sync = no' \
    "[$name]" "location = $repo" 'masters = gentoo guru hyproverlay' 'auto-sync = no')
  portage_config=()
  if [[ -n "${PORTAGE_CONFIGROOT:-}" ]]; then portage_config=(--config-root "$PORTAGE_CONFIGROOT"); fi
  egencache "${portage_config[@]}" --repositories-configuration "$repos" --repo "$name" --update "$category/$package"
  cmp -- "$expected" "$repo/metadata/md5-cache/$category/$pf"
  exit 0
fi

[[ ! -L "${1:?candidate directory required}" ]]
candidate=$(realpath "$1")
mode=${2:-verify}
require_cache=${3:-false}
[[ "$mode" == verify || "$mode" == --apply-only ]]
[[ "$require_cache" == true || "$require_cache" == false ]]
overlay=$(git rev-parse --show-toplevel)
[[ -d "$candidate" && "$candidate" != "$overlay" ]]
unexpected=$(find "$candidate" ! -type f ! -type d -print -quit)
[[ -z "$unexpected" ]] || { echo "Candidate contains a nonregular path: $unexpected" >&2; exit 1; }
cd "$overlay"
if [[ "$require_cache" == true ]]; then
  awk '/^[[:space:]]*cache-formats[[:space:]]*=/ {
    sub(/^[^=]*=/,""); for (i=1;i<=NF;i++) if ($i=="md5-dict") found=1; exit
  } END { exit !found }' metadata/layout.conf
fi

# Validate all changed paths before copying any files into this read-only job's checkout.
reject() { echo "Disallowed Gentoo candidate change: $1" >&2; exit 1; }
files=$(mktemp)
trap 'rm -f "$files"' EXIT
find "$candidate" -type f -print0 > "$files"
declare -A packages
declare -A package_updates
updates=()
check_ancestors() {
  local check=$1
  while [[ "$check" != . ]]; do
    [[ ! -L "$check" ]] || reject "$1"
    check=$(dirname -- "$check")
  done
}
# Cache evidence must refer to an exact staged recipe and its package Manifest,
# even when repairing the cache of an unchanged recipe.
cache_recipe() {
  local category=$1 pf=$2 path package
  local -a recipes
  shopt -s nullglob
  recipes=("$candidate/$category"/*/"$pf.ebuild")
  (( ${#recipes[@]} == 1 )) || reject "metadata/md5-cache/$category/$pf (no unique staged ebuild)"
  [[ -f "${recipes[0]}" ]] || reject "$pf"
  path=${recipes[0]#"$candidate/"}
  package=${path%/*}
  [[ "$package" =~ ^[A-Za-z0-9][A-Za-z0-9_.+-]*/[A-Za-z0-9][A-Za-z0-9_.+-]*$ && "$pf" == "${package##*/}-"* ]] || reject "$path"
  [[ -f "$candidate/$package/Manifest" ]] || reject "$package/Manifest"
  check_ancestors "$path"
  printf '%s\n' "${recipes[0]}"
}
while IFS= read -r -d '' file; do
  rel=${file#"$candidate/"}
  if [[ "$rel" =~ ^metadata/md5-cache/([A-Za-z0-9][A-Za-z0-9_.+-]*)/([A-Za-z0-9][A-Za-z0-9_.+-]*)$ ]]; then
    [[ "$require_cache" == true ]] || reject "$rel (native cache mode not requested)"
    category=${BASH_REMATCH[1]}
    pf=${BASH_REMATCH[2]}
    recipe=$(cache_recipe "$category" "$pf")
    package=${recipe%/*}
    package=${package#"$candidate/"}
    check_ancestors "$rel"
    [[ ! -d "$rel" ]] || reject "$rel"
    read -r checksum _ < <(md5sum -- "$recipe")
    [[ "$(grep -c '^_md5_=' "$file")" == 1 ]] || reject "$rel"
    grep -Fxq "_md5_=$checksum" "$file" || reject "$rel"
    [[ "$(grep -c '^DEFINED_PHASES=' "$file")" == 1 ]] || reject "$rel"
    grep -q '^DEFINED_PHASES=.' "$file" || reject "$rel"
    if [[ -f "$rel" ]] && cmp -s -- "$file" "$rel"; then continue; fi
    packages["$package"]=1
    updates+=("$rel")
    continue
  fi
  [[ "$rel" != metadata/* ]] || reject "$rel"
  [[ "$rel" =~ ^([A-Za-z0-9][A-Za-z0-9_.+-]*)/([A-Za-z0-9][A-Za-z0-9_.+-]*)/(.+)$ ]] || reject "$rel"
  package="${BASH_REMATCH[1]}/${BASH_REMATCH[2]}"
  name=${BASH_REMATCH[2]}
  filename=${BASH_REMATCH[3]}
  check_ancestors "$rel"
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
      if [[ "$require_cache" == true ]]; then
        [[ -f "$candidate/metadata/md5-cache/${package%%/*}/${filename%.ebuild}" ]] || reject "$rel (missing cache)"
      fi
      ;;
  esac
  [[ ! -d "$rel" ]] || reject "$rel"
  packages["$package"]=1
  package_updates["$package"]=1
  updates+=("$rel")
done < "$files"

if (( ${#updates[@]} == 0 )); then exit 0; fi
mapfile -t dirs < <(printf '%s\n' "${!packages[@]}" | sort)
for package in "${!package_updates[@]}"; do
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
