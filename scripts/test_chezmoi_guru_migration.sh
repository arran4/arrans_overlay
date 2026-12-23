#!/bin/bash
# Test only in a disposable Gentoo stage3 with a shared Gentoo tree.
set -euo pipefail
# Removing the generator input and workflow together prevents regeneration.
overlay=/var/db/repos/arrans-overlay
test ! -e "$overlay/.github/workflows/app-admin-chezmoi-bin-update.yaml"
test ! -e "$overlay/app-admin/chezmoi-bin"
grep -Fxq $'\tapp-admin/chezmoi' "$overlay/app-admin/arrans-soe/arrans-soe-1.0-r4.ebuild"
if grep -Fq chezmoi-bin "$overlay/app-admin/arrans-soe/arrans-soe-1.0-r4.ebuild"; then
  echo "Retired binary dependency remains in SOE" >&2
  exit 1
fi
if grep -Fxq 'EbuildName chezmoi-bin.ebuild' "$overlay/current.config"; then
  echo 'Chezmoi binary generator entry would recreate the retired updater' >&2
  exit 1
fi
mkdir -p /etc/portage/repos.conf /etc/portage/package.accept_keywords
printf '%s\n' '[gentoo]' 'location = /var/db/repos/gentoo' 'auto-sync = no' > /etc/portage/repos.conf/gentoo.conf
printf '%s\n' '[guru]' 'location = /var/db/repos/guru' 'sync-type = git' 'sync-uri = https://github.com/gentoo-mirror/guru.git' > /etc/portage/repos.conf/guru.conf
printf '%s\n' '[arrans-overlay]' 'location = /var/db/repos/chezmoi-legacy' 'masters = gentoo guru' 'auto-sync = no' > /etc/portage/repos.conf/arrans-overlay.conf
printf '%s\n' 'ACCEPT_LICENSE="*"' 'CONFIG_PROTECT_MASK="${CONFIG_PROTECT_MASK} /etc/portage/package.accept_keywords /etc/portage/package.use /etc/portage/package.unmask"' >> /etc/portage/make.conf
printf '%s\n' 'app-admin/chezmoi::guru ~amd64' 'app-admin/chezmoi-bin::arrans-overlay ~amd64' > /etc/portage/package.accept_keywords/chezmoi
emerge --usepkg --getbinpkg -v dev-vcs/git dev-util/pkgcheck
emerge --sync guru
git -C /var/db/repos/guru rev-parse HEAD
portageq best_visible / app-admin/chezmoi::guru
portageq best_visible / app-admin/chezmoi-bin::arrans-overlay
pkgcheck scan --exit error /var/db/repos/guru/app-admin/chezmoi
emerge --usepkg --getbinpkg --usepkg-exclude app-admin/chezmoi-bin --autounmask=y --autounmask-write=y --autounmask-continue=y -v app-admin/chezmoi-bin::arrans-overlay
/opt/bin/chezmoi --version
# Simulate syncing the overlay after retirement, keeping the installed package.
printf '%s\n' '[arrans-overlay]' 'location = /var/db/repos/arrans-overlay' 'masters = gentoo guru' 'auto-sync = no' > /etc/portage/repos.conf/arrans-overlay.conf
if [[ -n "$(portageq best_visible / app-admin/chezmoi-bin::arrans-overlay)" ]]; then
  echo "Retired package is still available after switching repositories" >&2
  exit 1
fi
portageq has_version / app-admin/chezmoi-bin::arrans-overlay
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/home" "$tmp/source" "$tmp/config"
touch "$tmp/config/chezmoi.toml"
export HOME="$tmp/home"
common=(--source "$tmp/source" --destination "$HOME" --config "$tmp/config/chezmoi.toml")
printf '%s\n' 'migration fixture' > "$HOME/.migration-fixture"
/opt/bin/chezmoi "${common[@]}" add "$HOME/.migration-fixture"
test "$(cat "$tmp/source/dot_migration-fixture")" = 'migration fixture'
emerge --usepkg --getbinpkg --usepkg-exclude app-admin/chezmoi --autounmask=y --autounmask-write=y --autounmask-continue=y -v app-admin/chezmoi::guru
/usr/bin/chezmoi --version
test -x /opt/bin/chezmoi
test -x /usr/bin/chezmoi
# Source package can read and restore a fixture captured with the binary.
rm "$HOME/.migration-fixture"
/usr/bin/chezmoi "${common[@]}" status
# The fixture was intentionally deleted; confirm its restoration noninteractively.
/usr/bin/chezmoi "${common[@]}" apply --force
test "$(cat "$HOME/.migration-fixture")" = 'migration fixture'
# Demonstrate distinct installed atoms and an explicit package-removal preview.
portageq has_version / app-admin/chezmoi::guru
portageq has_version / app-admin/chezmoi-bin::arrans-overlay
emerge --deselect app-admin/chezmoi-bin
preview=$(emerge --pretend --depclean app-admin/chezmoi-bin)
printf '%s\n' "$preview"
grep -Fq 'app-admin/chezmoi-bin' <<< "$preview"
if grep -Eq '^[[:space:]]*app-admin/chezmoi([[:space:]]|$)' <<< "$preview"; then
  echo 'Source package would also be removed' >&2
  exit 1
fi
portageq has_version / app-admin/chezmoi::guru
