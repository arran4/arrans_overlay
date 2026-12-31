#!/bin/bash
# SPDX-License-Identifier: GPL-2.0-only
set -euo pipefail
files=$(realpath -e "$1")
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/bin" "$tmp/boot/loader/entries" "$tmp/boot/token/1.2.3"

REAL_STAT=$(command -v stat)
export REAL_STAT

# Guard against accidental regressions back to mountpoint(1).
cat > "$tmp/bin/mountpoint" <<'MOCK'
#!/bin/bash
echo "test-hooks.sh: unexpected call to mountpoint $*" >&2
exit 99
MOCK
chmod +x "$tmp/bin/mountpoint"

# Wrapper around real stat(1) to simulate systemd .automount traversal activation.
cat > "$tmp/bin/stat" <<'MOCK'
#!/bin/bash
set -eu
for arg in "$@"; do
	if [[ -n ${KERNEL_INSTALL_BOOT_ROOT:-} && $arg == "$KERNEL_INSTALL_BOOT_ROOT/." &&
	      -n ${MOCK_AUTOMOUNT_TRIGGER_FILE:-} ]]; then
		: > "$MOCK_AUTOMOUNT_TRIGGER_FILE"
	fi
done
exec "$REAL_STAT" "$@"
MOCK
chmod +x "$tmp/bin/stat"

# Mock findmnt(8) reading lines of "mountpoint|fstype|uuid" from $MOCK_MOUNT_TABLE.
cat > "$tmp/bin/findmnt" <<'MOCK'
#!/bin/bash
set -eu
first_only=0
filter_type=""
output_col=""
mountpoint_arg=""
while (( $# > 0 )); do
	case "$1" in
		-n|--noheadings) shift ;;
		-f|--first-only) first_only=1; shift ;;
		-t|--types) filter_type=${2:-}; shift 2 ;;
		-o|--output) output_col=${2:-}; shift 2 ;;
		--mountpoint) mountpoint_arg=${2:-}; shift 2 ;;
		--mountpoint=*) mountpoint_arg=${1#--mountpoint=}; shift ;;
		*) echo "mock findmnt: unsupported arg: $1" >&2; exit 2 ;;
	esac
done
[[ -n $mountpoint_arg ]] || exit 2
[[ $mountpoint_arg != / ]] && mountpoint_arg=${mountpoint_arg%/}

rows=()
if [[ -n ${MOCK_MOUNT_TABLE:-} && -f $MOCK_MOUNT_TABLE ]]; then
	while IFS= read -r line || [[ -n $line ]]; do
		[[ -z $line || $line == \#* ]] && continue
		rows+=("$line")
	done < "$MOCK_MOUNT_TABLE"
fi
if [[ -n ${MOCK_AUTOMOUNT_TRIGGER_FILE:-} && -e $MOCK_AUTOMOUNT_TRIGGER_FILE &&
      -n ${MOCK_AUTOMOUNT_EXTRA_ROW:-} ]]; then
	rows+=("$MOCK_AUTOMOUNT_EXTRA_ROW")
fi

found=0
for row in "${rows[@]}"; do
	IFS='|' read -r mp fstype uuid <<< "$row"
	[[ $mp != / ]] && mp=${mp%/}
	[[ $mp == "$mountpoint_arg" ]] || continue
	if [[ $filter_type == noautofs ]]; then
		[[ $fstype == autofs ]] && continue
	elif [[ -n $filter_type && $fstype != "$filter_type" ]]; then
		continue
	fi
	found=1
	if [[ $output_col == UUID ]]; then
		printf '%s\n' "$uuid"
	else
		printf '%s %s %s\n' "$mp" "$fstype" "$uuid"
	fi
	if (( first_only == 1 )); then
		break
	fi
done
(( found == 1 ))
MOCK
chmod +x "$tmp/bin/findmnt"

export PATH="$tmp/bin:$PATH"
export KERNEL_INSTALL_LAYOUT=bls KERNEL_INSTALL_BOOT_ROOT="$tmp/boot"
export KERNEL_INSTALL_ENTRY_TOKEN=token
export MOCK_MOUNT_TABLE="$tmp/mounts"
export KERNEL_INSTALL_MAINTENANCE_UUID_FILE="$tmp/no-uuid-pin"
unset MOCK_AUTOMOUNT_TRIGGER_FILE MOCK_AUTOMOUNT_EXTRA_ROW

guard() { bash "$files/00-00-maintenance-mount.install" "$@"; }
recovery() { bash "$files/95-maintenance-recovery.install" "$@"; }
fail() { if "$@"; then echo "Unexpected success: $*" >&2; exit 1; fi; }

# (a) Unmounted directory must fail for both hooks under BLS, and pass for UKI.
: > "$MOCK_MOUNT_TABLE"
fail guard add 1.2.3
fail guard remove 1.2.3
fail recovery add 1.2.3
fail recovery remove 1.2.3
KERNEL_INSTALL_LAYOUT=uki guard add 1.2.3
KERNEL_INSTALL_LAYOUT=uki recovery add 1.2.3
printf '/|ext4|ROOT-UUID\n' > "$MOCK_MOUNT_TABLE"
KERNEL_INSTALL_BOOT_ROOT=/ fail guard add 1.2.3
KERNEL_INSTALL_BOOT_ROOT=// fail guard add 1.2.3
KERNEL_INSTALL_BOOT_ROOT=/ fail recovery add 1.2.3
KERNEL_INSTALL_BOOT_ROOT=// fail recovery add 1.2.3

# (b) Idle autofs-only stub (no backing mount even after stat traversal) must fail.
printf '%s|autofs|\n' "$tmp/boot" > "$MOCK_MOUNT_TABLE"
fail guard add 1.2.3
fail guard remove 1.2.3
fail recovery add 1.2.3
fail recovery remove 1.2.3

# (c1) Idle autofs that activates backing vfat on "$root/." traversal must succeed.
export MOCK_AUTOMOUNT_TRIGGER_FILE="$tmp/automount-triggered"
export MOCK_AUTOMOUNT_EXTRA_ROW="$tmp/boot|vfat|ABCD-1234"
rm -f "$MOCK_AUTOMOUNT_TRIGGER_FILE"
guard add 1.2.3
[[ -e $MOCK_AUTOMOUNT_TRIGGER_FILE ]]
rm -f "$MOCK_AUTOMOUNT_TRIGGER_FILE"
guard remove 1.2.3
[[ -e $MOCK_AUTOMOUNT_TRIGGER_FILE ]]
rm -f "$MOCK_AUTOMOUNT_TRIGGER_FILE"
recovery remove 1.2.3
[[ -e $MOCK_AUTOMOUNT_TRIGGER_FILE ]]
unset MOCK_AUTOMOUNT_TRIGGER_FILE MOCK_AUTOMOUNT_EXTRA_ROW

# (c2) Stacked autofs (first entry, empty UUID) + vfat with UUID pin checks.
cat > "$MOCK_MOUNT_TABLE" <<MOUNTS
$tmp/boot|autofs|
$tmp/boot|vfat|ABCD-1234
MOUNTS
export KERNEL_INSTALL_MAINTENANCE_UUID_FILE="$tmp/maintenance-boot-uuid"
printf 'ABCD-1234\n' > "$KERNEL_INSTALL_MAINTENANCE_UUID_FILE"
guard add 1.2.3
guard remove 1.2.3

# UUID file without trailing newline should also work cleanly under set -eu.
printf 'ABCD-1234' > "$KERNEL_INSTALL_MAINTENANCE_UUID_FILE"
guard add 1.2.3

# Mismatching or empty UUID pin must fail.
printf 'DEAD-BEEF\n' > "$KERNEL_INSTALL_MAINTENANCE_UUID_FILE"
fail guard add 1.2.3
fail guard remove 1.2.3
: > "$KERNEL_INSTALL_MAINTENANCE_UUID_FILE"
fail guard add 1.2.3
rm -f "$KERNEL_INSTALL_MAINTENANCE_UUID_FILE"

# (d) Recovery entry generation and new options filter cases.
entries="$tmp/boot/loader/entries"
prefix="$entries/maintenance-recovery-token-1.2.3"
cat > "$entries/token-1.2.3.conf" <<'ENTRY'
title Test Linux
version 1.2.3
sort-key test
linux /token/1.2.3/linux
initrd /token/1.2.3/initrd
options rw ro noresume single emergency root=UUID=test root=UUID=test resume=UUID=swap resume_offset=12345 init=/sbin/init systemd.unit=multi-user.target systemd.mask=foo.service quiet
ENTRY
echo kernel > "$tmp/boot/token/1.2.3/linux"
fail recovery add 1.2.3
[[ ! -e $prefix-ro.conf && ! -e $prefix-bash.conf ]]
echo initrd > "$tmp/boot/token/1.2.3/initrd"
recovery add 1.2.3
grep -Fx 'options ro noresume root=UUID=test quiet systemd.unit=emergency.target systemd.mask=systemd-remount-fs.service' "$prefix-ro.conf"
grep -Fx 'options ro noresume root=UUID=test quiet init=/bin/bash' "$prefix-bash.conf"
grep -Fx 'initrd /token/1.2.3/initrd' "$prefix-bash.conf"
recovery add 1.2.3
cp "$entries/token-1.2.3.conf" "$entries/token-1.2.3+3.conf"
fail recovery add 1.2.3
rm "$entries/token-1.2.3.conf"
recovery add 1.2.3
fail recovery add ../bad
echo unrelated > "$entries/independent.conf"
recovery remove 1.2.3
[[ ! -e $prefix-ro.conf && ! -e $prefix-bash.conf ]]
[[ -f $entries/token-1.2.3+3.conf && -f $entries/independent.conf ]]
echo unmanaged > "$prefix-ro.conf"
fail recovery add 1.2.3
recovery remove 1.2.3
grep -Fx unmanaged "$prefix-ro.conf"
[[ ! -e $prefix-bash.conf ]]
rm "$prefix-ro.conf"
ln -s "$entries/independent.conf" "$prefix-ro.conf"
fail recovery add 1.2.3
recovery remove 1.2.3
[[ -L $prefix-ro.conf ]]
echo "All kernel-install-maintenance tests passed"
