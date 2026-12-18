#!/usr/bin/env bash
set -euo pipefail

ebuild="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/sys-fs/boot-automount/boot-automount-1.ebuild"
tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT
mkdir -p "${tmp}/etc"

inherit() { :; }
systemd_dounit() { :; }
elog() { :; }
die() { printf '%s\n' "$*" >&2; return 1; }
export EROOT="${tmp}/"
export FILESDIR="${tmp}/files"
export WORKDIR="${tmp}/work"
# shellcheck source=/dev/null
source "${ebuild}"

if (pkg_pretend) >/dev/null 2>&1; then
	echo 'pkg_pretend accepted missing fstab' >&2
	exit 1
fi

printf 'UUID=other /other ext4 defaults 0 2\n' > "${tmp}/etc/fstab"
if (pkg_pretend) >/dev/null 2>&1; then
	echo 'pkg_pretend accepted unrelated entry' >&2
	exit 1
fi

printf '# UUID=ignored /boot vfat defaults 0 2\n' > "${tmp}/etc/fstab"
if (pkg_preinst) >/dev/null 2>&1; then
	echo 'pkg_preinst accepted only a commented entry' >&2
	exit 1
fi

printf 'UUID=present /boot vfat defaults 0 2\n' > "${tmp}/etc/fstab"
pkg_pretend
pkg_preinst

printf 'UUID=present /boot/ vfat defaults 0 2\n' > "${tmp}/etc/fstab"
pkg_pretend
pkg_preinst

printf 'UUID=present /boot/// vfat defaults 0 2\n' > "${tmp}/etc/fstab"
pkg_pretend
pkg_preinst

for invalid in \
	'UUID=sub /boot/efi/ vfat defaults 0 2' \
	'UUID=prefix /boot2/ vfat defaults 0 2' \
	'UUID=root / ext4 defaults 0 1' \
	'UUID=root2 // ext4 defaults 0 1' \
	'UUID=incomplete /boot vfat'; do
	printf '%s\n' "${invalid}" > "${tmp}/etc/fstab"
	if (pkg_pretend) >/dev/null 2>&1 || (pkg_preinst) >/dev/null 2>&1; then
		echo "guard unexpectedly accepted: ${invalid}" >&2
		exit 1
	fi
done

printf 'UUID=present /boot vfat defaults 0 2\n' > "${tmp}/etc/fstab"
pkg_pretend
pkg_preinst
grep -qxF 'UUID=present /boot vfat defaults 0 2' "${tmp}/etc/fstab"
echo 'boot-automount: fstab preflight OK'
