#!/usr/bin/env bash
set -euo pipefail

candidate=$(realpath "${1:?candidate directory required}")
shift
overlay=$(git rev-parse --show-toplevel)
[[ -d "$candidate" && "$candidate" != "$overlay" ]]
[[ -z "$(find "$candidate" -type l -print -quit)" ]]
scratch=$(mktemp -d)
master=
trap 'if [[ -n "$master" ]]; then docker rm -v "$master" >/dev/null; fi; rm -rf "$scratch"' EXIT

for package in "$@"; do
  [[ "$package" =~ ^[a-z0-9-]+/[a-z0-9-]+$ ]]
done
find "$candidate" -type f -print0 > "$scratch/candidate-files"
while IFS= read -r -d '' file; do
  permitted=false
  for package in "$@"; do
    if [[ "$file" == "$candidate/$package/"* ]]; then
      permitted=true
      break
    fi
  done
  if [[ "$permitted" != true ]]; then
    printf 'File outside the receiver allowlist: %s\n' "${file#"$candidate/"}" >&2
    exit 1
  fi
done < "$scratch/candidate-files"

# Check the intended packages only. The checkout belongs to the read-only
# verification job, which may install the staged files into this checkout.
for package in "$@"; do
  if [[ ! -d "$candidate/$package" ]]; then continue; fi
  name=${package##*/}
  ebuilds=()
  for ebuild in "$candidate/$package/$name-"*.ebuild; do
    [[ -f "$ebuild" ]]
    if [[ ! -e "$overlay/$package/${ebuild##*/}" ]]; then
      ebuilds+=("$ebuild")
    fi
  done
  if [[ "${#ebuilds[@]}" == 0 ]]; then
    # A manifest-only update still needs native verification.
    ebuilds=("$candidate/$package/$name-"*.ebuild)
  fi
  for ebuild in "${ebuilds[@]}"; do
    filename=${ebuild##*/}
    printf '=%s/%s::arrans-overlay\n' "${package%/*}" "${filename%.ebuild}" >> "$scratch/atoms"
  done
  printf '%s ~amd64\n' "$package" >> "$scratch/keywords"
  mkdir -p "$overlay/$package"
  cp -a "$candidate/$package/." "$overlay/$package/"
done
test -s "$scratch/atoms"

clone_master() {
  local name=$1 url=$2 sha=$3
  git init -q "$scratch/$name"
  git -C "$scratch/$name" fetch -q --depth 1 "$url" "$sha"
  git -C "$scratch/$name" checkout -q --detach FETCH_HEAD
}
clone_master guru https://github.com/gentoo-mirror/guru.git c8e33d15c11f14526a143033e6e2c4a5655ff876
clone_master hyproverlay https://codeberg.org/hyproverlay/hyproverlay.git 8ee5f528b5448363adf3c517c83da6a6c91245df
portage=gentoo/portage@sha256:ba123797c5c0f8b5c3de0af4cddbaf5878e9d277161dbdb45e740c7d449f7058
stage=gentoo/stage3@sha256:b49a69efcf22e141a2cc5e6a08fe75d651463d8ecec0ec055c2da4b97056ec89
master=$(docker create -v /var/db/repos/gentoo "$portage" /bin/true)
docker run --rm -i --volumes-from "${master}:ro" \
  --mount "type=bind,src=$overlay,dst=/var/db/repos/arrans-overlay,readonly" \
  --mount "type=bind,src=$scratch/guru,dst=/var/db/repos/guru,readonly" \
  --mount "type=bind,src=$scratch/hyproverlay,dst=/var/db/repos/hyproverlay,readonly" \
  --mount "type=bind,src=$scratch/atoms,dst=/tmp/receiver-atoms,readonly" \
  --mount "type=bind,src=$scratch/keywords,dst=/tmp/receiver-keywords,readonly" \
  "$stage" bash -eu <<'PORTAGE'
mkdir -p /etc/portage/repos.conf
for repository in gentoo guru hyproverlay arrans-overlay; do
  printf '[%s]\nlocation = /var/db/repos/%s\nauto-sync = no\n' "$repository" "$repository" > "/etc/portage/repos.conf/$repository.conf"
done
cp /tmp/receiver-keywords /etc/portage/package.accept_keywords/pull-packager
while read -r atom; do
  emerge --color=n --ask=n --oneshot --getbinpkg "$atom"
  case "$atom" in
    =app-text/header-bin-*)
      test -x /usr/bin/header
      version=${atom#=app-text/}
      for doc in LICENSE README.md; do
        test -n "$(find "/usr/share/doc/${version%%::*}" -name "$doc*" -print -quit)"
      done
      ;;
    =app-misc/rntocase-bin-*)
      test -x /usr/bin/rntocase
      for command in rnacronym rnreverse rntocamel rntodarwin rntodelimited rntokebab rntolower \
        rntolowerleading rntopascal rntosnake rntotitle rntoupper rntoupperleading rntrim; do
        "/usr/bin/$command" --help >/dev/null
      done
      test -n "$(find /usr/share/man/man1 -name 'rntocase-acronym.1*' -print -quit)"
      ;;
  esac
done < /tmp/receiver-atoms
if grep -q '^=app-misc/pull-packager-bin-' /tmp/receiver-atoms; then
  /usr/bin/pull-packager help
  command -v gh
fi
if grep -q '^=app-misc/mvcommon-bin-' /tmp/receiver-atoms; then
  test -x /usr/bin/mvcommon
fi
PORTAGE
