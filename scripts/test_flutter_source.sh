#!/bin/bash
set -Eeuo pipefail

# Build and smoke-test Flutter (dev-lang/flutter) from source in an offline container.
#
# Usage: scripts/test_flutter_source.sh [--distfiles DIR] [--binpkgs DIR]
#
# The host needs Docker and network access during preparation. The script
# disconnects the test container before emerging dev-lang/flutter and running
# tests offline.

usage() {
	cat <<'HELP'
Usage: scripts/test_flutter_source.sh [options]

Options:
  --distfiles DIR    Persistent host directory for downloaded distfiles
  --binpkgs DIR      Persistent host directory for binary packages
  --keep-containers  Leave the test containers behind for inspection
  -h, --help         Show this help

Environment overrides:
  FLUTTER_SOURCE_ATOM, FLUTTER_ENGINE_SOURCE_ATOM, FLUTTER_VIRTUAL_ATOM,
  FLUTTER_BIN_ATOM, DART_VIRTUAL_ATOM, FLUTTER_DISTDIR, FLUTTER_BINPKGS
HELP
}

repo_root=$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)
cache_root=${XDG_CACHE_HOME:-${HOME}/.cache}
default_dist="${cache_root}/arrans-overlay/flutter-distfiles"
distfiles=${FLUTTER_DISTDIR:-${default_dist}}
default_binpkgs="${cache_root}/arrans-overlay/binpkgs"
binpkgs=${FLUTTER_BINPKGS:-${PKGDIR:-${default_binpkgs}}}
keep_containers=false

while [[ $# -gt 0 ]]; do
	case $1 in
		--distfiles)
			[[ $# -ge 2 ]] || {
				echo "--distfiles requires a directory" >&2
				exit 2
			}
			distfiles=$2
			shift 2
			;;
		--binpkgs)
			[[ $# -ge 2 ]] || {
				echo "--binpkgs requires a directory" >&2
				exit 2
			}
			binpkgs=$2
			shift 2
			;;
		--keep-containers)
			keep_containers=true
			shift
			;;
		-h|--help)
			usage
			exit 0
			;;
		*)
			echo "Unknown argument: $1" >&2
			usage >&2
			exit 2
			;;
	esac
done

command -v docker >/dev/null || {
	echo "Docker is required for Flutter source integration test" >&2
	exit 1
}

mkdir -p "${distfiles}" "${binpkgs}"
distfiles=$(cd "${distfiles}" && pwd -P)
binpkgs=$(cd "${binpkgs}" && pwd -P)

latest_flutter_ebuild=$(find "${repo_root}/dev-lang/flutter" -maxdepth 1 -type f -name 'flutter-*.ebuild' -printf '%f\n' | sort -V | tail -n1)
latest_engine_ebuild=$(find "${repo_root}/dev-libs/flutter-engine" -maxdepth 1 -type f -name 'flutter-engine-*.ebuild' -printf '%f\n' | sort -V | tail -n1)
latest_virtual_ebuild=$(find "${repo_root}/virtual/flutter" -maxdepth 1 -type f -name 'flutter-*.ebuild' -printf '%f\n' | sort -V | tail -n1)
latest_bin_ebuild=$(find "${repo_root}/dev-lang/flutter-bin" -maxdepth 1 -type f -name 'flutter-bin-*.ebuild' -printf '%f\n' | sort -V | tail -n1)
for required in "${latest_flutter_ebuild}" "${latest_engine_ebuild}" "${latest_virtual_ebuild}" "${latest_bin_ebuild}"; do
	if [[ -z ${required} ]]; then
		echo "Missing Flutter integration package fixture" >&2
		exit 1
	fi
done

default_flutter_pf=${latest_flutter_ebuild%.ebuild}
default_engine_pf=${latest_engine_ebuild%.ebuild}
default_virtual_pf=${latest_virtual_ebuild%.ebuild}
default_bin_pf=${latest_bin_ebuild%.ebuild}

flutter_source_atom=${FLUTTER_SOURCE_ATOM:-=dev-lang/${default_flutter_pf}}
engine_source_atom=${FLUTTER_ENGINE_SOURCE_ATOM:-=dev-libs/${default_engine_pf}}
flutter_virtual_atom=${FLUTTER_VIRTUAL_ATOM:-=virtual/${default_virtual_pf}}
flutter_bin_atom=${FLUTTER_BIN_ATOM:-=dev-lang/${default_bin_pf}}
# By default let the Engine and Flutter dependencies resolve a compatible host SDK.
dart_virtual_atom=${DART_VIRTUAL_ATOM:-}

flutter_source_pf=${flutter_source_atom#=dev-lang/}
flutter_source_prefix=${flutter_source_pf%\*}
flutter_ebuild_path=$(find "${repo_root}/dev-lang/flutter" -maxdepth 1 -type f -name "${flutter_source_prefix}*.ebuild" | sort -V | tail -n1)
if [[ -z ${flutter_ebuild_path} || ! -f ${flutter_ebuild_path} ]]; then
	echo "Could not find ebuild matching ${flutter_source_atom}" >&2
	exit 1
fi
flutter_source_pf=$(basename "${flutter_ebuild_path}" .ebuild)
flutter_source_pvr=${flutter_source_pf#flutter-}
flutter_version=${flutter_source_pvr%-r[0-9]*}
expected_dart_version=$(sed -n 's/^FLUTTER_DART_SDK_VERSION="\([^"]*\)"/\1/p' "${flutter_ebuild_path}" | head -n1)
dart_upper_bound=$(sed -nE 's/^[[:space:]]*<virtual\/dart-([0-9]+\.[0-9]+\.[0-9]+).*/\1/p' "${flutter_ebuild_path}" | head -n1)
[[ -n ${expected_dart_version} && -n ${dart_upper_bound} ]]

flutter_virtual_pf=${flutter_virtual_atom#=virtual/}
flutter_virtual_prefix=${flutter_virtual_pf%\*}
flutter_virtual_ebuild_path=$(find "${repo_root}/virtual/flutter" -maxdepth 1 -type f -name "${flutter_virtual_prefix}*.ebuild" | sort -V | tail -n1)
if [[ -n ${flutter_virtual_ebuild_path} && -f ${flutter_virtual_ebuild_path} ]]; then
	flutter_virtual_pf=$(basename "${flutter_virtual_ebuild_path}" .ebuild)
	flutter_virtual_pvr=${flutter_virtual_pf#flutter-}
	flutter_virtual_version=${flutter_virtual_pvr%-r[0-9]*}
else
	flutter_virtual_version=""
fi
test_flutter_virtual=true
if [[ ${flutter_virtual_version} != "${flutter_version}" ]]; then
	test_flutter_virtual=false
	echo "No matching virtual/flutter for ${flutter_version}; testing source package without changing deferred virtual policy"
fi

engine_source_pf=${engine_source_atom#=dev-libs/}
engine_source_prefix=${engine_source_pf%\*}
engine_ebuild_path=$(find "${repo_root}/dev-libs/flutter-engine" -maxdepth 1 -type f -name "${engine_source_prefix}*.ebuild" | sort -V | tail -n1)
if [[ -z ${engine_ebuild_path} || ! -f ${engine_ebuild_path} ]]; then
	echo "Could not find ebuild matching ${engine_source_atom}" >&2
	exit 1
fi
expected_engine_rev=$(sed -n 's/^FLUTTER_ENGINE_REV="\([^"]*\)"/\1/p' "${engine_ebuild_path}")
if [[ -z ${expected_engine_rev} ]]; then
	echo "Could not read FLUTTER_ENGINE_REV from ${engine_ebuild_path}" >&2
	exit 1
fi

container_suffix="${UID:-0}-$$"
portage_container="flutter-source-portage-${container_suffix}"
gentoo_container="flutter-source-gentoo-${container_suffix}"
guru_tmp=$(mktemp -d --tmpdir guru-repo-XXXXXX)

cleanup() {
	local status=$?
	trap - EXIT
	if ${keep_containers}; then
		echo "Keeping containers:" \
			"${gentoo_container} and ${portage_container}"
	else
		docker rm --force \
			"${gentoo_container}" "${portage_container}" \
			>/dev/null 2>&1 || true
	fi
	rm -rf "${guru_tmp}"
	exit "${status}"
}
trap cleanup EXIT

echo "Fetching GURU overlay for games-util/libtess2"
git clone --depth=1 https://github.com/gentoo-mirror/guru.git "${guru_tmp}"
chmod -R a+rX "${guru_tmp}"

echo "Pulling Gentoo stage3 and Portage images"
docker pull gentoo/stage3:latest
docker pull gentoo/portage:latest

docker create --name "${portage_container}" gentoo/portage:latest >/dev/null
docker run --detach \
	--name "${gentoo_container}" \
	--privileged \
	--volumes-from "${portage_container}" \
	--volume "${repo_root}:/var/db/repos/arrans-overlay:ro" \
	--volume "${guru_tmp}:/var/db/repos/guru:ro" \
	--volume "${distfiles}:/var/cache/distfiles:rw" \
	--volume "${binpkgs}:/var/cache/binpkgs:rw" \
	gentoo/stage3:latest \
	sleep infinity >/dev/null

echo "Preparing toolchain, dependencies, and distfiles online"
docker exec -i "${gentoo_container}" bash -euxo pipefail -s -- \
	"${flutter_source_atom}" \
	"${flutter_virtual_atom}" \
	"${flutter_bin_atom}" \
	"${engine_source_atom}" \
	"${dart_virtual_atom}" <<'ONLINE'
flutter_source_atom=$1
flutter_virtual_atom=$2
flutter_bin_atom=$3
engine_source_atom=$4
dart_virtual_atom=$5

chmod 777 /var/cache/distfiles /var/cache/binpkgs
mkdir -p /etc/portage/repos.conf
printf '%s\n' \
	'[gentoo]' \
	'location = /var/db/repos/gentoo' \
	'auto-sync = no' \
	> /etc/portage/repos.conf/gentoo.conf
printf '%s\n' \
	'[guru]' \
	'location = /var/db/repos/guru' \
	'auto-sync = no' \
	> /etc/portage/repos.conf/guru.conf
printf '%s\n' \
	'[arrans-overlay]' \
	'location = /var/db/repos/arrans-overlay' \
	'masters = gentoo guru' \
	'auto-sync = no' \
	> /etc/portage/repos.conf/arrans-overlay.conf

printf '%s\n' \
	'ACCEPT_LICENSE="*"' \
	'FEATURES="${FEATURES} buildpkg"' \
	'CONFIG_PROTECT_MASK="${CONFIG_PROTECT_MASK} ' \
	'/etc/portage/package.accept_keywords /etc/portage/package.use"' \
	>> /etc/portage/make.conf

mkdir -p /etc/portage/package.accept_keywords
printf '%s\n' \
	'*/*::arrans-overlay ~amd64' \
	'*/*::guru ~amd64' \
	'dev-lang/dart-bootstrap-bin ~amd64' \
	'dev-lang/dart ~amd64' \
	'games-util/libtess2 ~amd64' \
	"${flutter_source_atom} ~amd64" \
	"${flutter_virtual_atom} ~amd64" \
	"${flutter_bin_atom} ~amd64" \
	"${engine_source_atom} ~amd64" \
	"virtual/dart ~amd64" \
	> /etc/portage/package.accept_keywords/flutter-source-test

# GCC with C++ support from binhost
emerge -v --oneshot --usepkg --getbinpkg sys-devel/gcc
gcc-config latest
eval "$(gcc-config -E)"
hash -r
cxx_probe=g++
test "$(dirname "$(type -P "${cxx_probe}")")" = "$(gcc-config -B)"

# Install GTK+ and desktop dependencies required for building Flutter apps on Linux
emerge -v --usepkg --getbinpkg \
	x11-libs/gtk+:3 \
	dev-build/cmake \
	dev-build/ninja \
	virtual/pkgconfig

# Ensure Dart and Flutter Engine dependencies are emerged (using binpkg cache if present)
emerge -v --usepkg --getbinpkg --binpkg-changed-deps=y \
	${dart_virtual_atom:+"${dart_virtual_atom}"} \
	"${engine_source_atom}"

# Ensure all dependencies for source flutter are emerged online
emerge -v --onlydeps --usepkg --getbinpkg --binpkg-changed-deps=y --usepkg-exclude dev-lang/flutter \
    --autounmask=y --autounmask-keep-masks=y \
	--autounmask-write=y --autounmask-continue=y \
    "${flutter_source_atom}" || \
    emerge -v --onlydeps --usepkg --getbinpkg --binpkg-changed-deps=y --usepkg-exclude dev-lang/flutter \
    --autounmask=y --autounmask-keep-masks=y \
	--autounmask-write=y --autounmask-continue=y \
    "${flutter_source_atom}"

# Pre-fetch all declared distfiles for source flutter
emerge --fetchonly --nodeps "${flutter_source_atom}"

# Create non-root test user
useradd --create-home --shell /bin/bash fluttertest
install -d -o fluttertest -g fluttertest /home/fluttertest/.cache
ONLINE

echo "Disconnecting container before offline emerge"
docker network disconnect bridge "${gentoo_container}"
networks=$(docker inspect \
	--format='{{json .NetworkSettings.Networks}}' "${gentoo_container}")
if [[ ${networks} != '{}' ]]; then
	echo "Container still has network attachments: ${networks}" >&2
	exit 1
fi
echo "Network disabled; emerging dev-lang/flutter and virtual/flutter offline"

docker exec -i "${gentoo_container}" bash -euxo pipefail -s -- \
	"${flutter_source_atom}" \
	"${flutter_virtual_atom}" \
	"${flutter_bin_atom}" \
	"${test_flutter_virtual}" \
	"${flutter_source_pf}" <<'OFFLINE'
flutter_source_atom=$1
flutter_virtual_atom=$2
flutter_bin_atom=$3
test_flutter_virtual=$4
flutter_source_pf=$5

# Build and install dev-lang/flutter offline from source
if ! emerge -v --oneshot "${flutter_source_atom}"; then
	source_vdb_pf=${flutter_source_pf%-r0}
	build_log=$(find "/var/tmp/portage/dev-lang/${source_vdb_pf}" -path "*/temp/build.log" -print -quit 2>/dev/null || true)
	if [ -n "${build_log}" ]; then
		echo "===== dev-lang/flutter Portage build.log ====="
		cat "${build_log}"
		echo "===== end dev-lang/flutter Portage build.log ====="
	fi
	exit 1
fi

# Install virtual/flutter only when a matching virtual exists. Source updates
# deliberately defer the virtual when the binary provider has not caught up.
if [[ ${test_flutter_virtual} == true ]]; then
	emerge -v --oneshot "${flutter_virtual_atom}"
else
	echo "Skipping deferred ${flutter_virtual_atom}; it does not match ${flutter_source_atom}"
fi

# Verify blocker prevents flutter-bin from installing alongside source flutter
echo "Verifying dev-lang/flutter-bin blocker enforcement"
pretend_output=$(emerge --pretend "${flutter_bin_atom}" 2>&1 || true)
printf "emerge --pretend output:\n%s\n" "${pretend_output}"

if echo "${pretend_output}" | grep -Fq "dev-lang/flutter" && \
   echo "${pretend_output}" | grep -Eq "(blocks b|is soft blocking|is blocking)"; then
	echo "Blocker correctly detected for ${flutter_bin_atom} against ${flutter_source_atom}"
else
	echo "ERROR: Blocker failed: ${flutter_bin_atom} did not report block against ${flutter_source_atom}" >&2
	exit 1
fi

# Canonical executable checks
test -x /usr/bin/flutter
test -L /opt/bin/flutter
test "$(readlink /opt/bin/flutter)" = "../../usr/bin/flutter"

# Make the package-managed SDK root strictly read-only to verify XDG cache usage
chmod -R a-w /opt/flutter
find /opt/flutter -xdev -printf "%P %y %m\n" | sort > /tmp/flutter-tree.before
find /opt/flutter -xdev -type f -print0 | sort -z | xargs -0 sha256sum > /tmp/flutter-files.before
OFFLINE

echo "Running offline smoke tests as non-root user fluttertest"
docker exec \
	--user fluttertest \
	--env HOME=/home/fluttertest \
	--env XDG_CACHE_HOME=/home/fluttertest/.cache \
	--env CI=true \
	--env EXPECTED_FLUTTER_VERSION="${flutter_version}" \
	--env EXPECTED_FLUTTER_PVR="${flutter_source_pvr}" \
	--env EXPECTED_ENGINE_REV="${expected_engine_rev}" \
	--env EXPECTED_DART_VERSION="${expected_dart_version}" \
	--env DART_UPPER_BOUND="${dart_upper_bound}" \
	--workdir /home/fluttertest \
	"${gentoo_container}" \
	bash -euxo pipefail <<'SMOKE'
# 1. flutter --version checks
version_out=$(flutter --version)
echo "${version_out}"
echo "${version_out}" | grep -Fq "Flutter ${EXPECTED_FLUTTER_VERSION}"
echo "${version_out}" | grep -Fq "Engine • hash ${EXPECTED_ENGINE_REV}"
echo "${version_out}" | grep -q "Dart "
echo "${version_out}" | grep -Fq "Dart ${EXPECTED_DART_VERSION}"
# The packaged Flutter metadata describes the pinned Engine SDK. The host
# Dart executable can be a compatible patch release selected by Portage.
host_dart_output=$(/opt/bin/dart --version 2>&1)
echo "${host_dart_output}"
[[ ${host_dart_output} =~ ^Dart\ SDK\ version:\ ([0-9]+\.[0-9]+\.[0-9]+)\  ]]
host_dart_version=${BASH_REMATCH[1]}
[[ $(printf '%s\n' "${EXPECTED_DART_VERSION}" "${host_dart_version}" | sort -V | head -n1) == "${EXPECTED_DART_VERSION}" ]]
[[ ${host_dart_version} != "${DART_UPPER_BOUND}" && $(printf '%s\n' "${host_dart_version}" "${DART_UPPER_BOUND}" | sort -V | head -n1) == "${host_dart_version}" ]]

# 2. flutter doctor checks
flutter doctor --suppress-analytics

# 3. Verify provider-specific user cache layout and symlink preserving
sdk_cache="${XDG_CACHE_HOME}/flutter/source/${EXPECTED_FLUTTER_PVR}/bin-cache"
test -L "${sdk_cache}/dart-sdk"
test -L "${sdk_cache}/artifacts/engine/linux-x64"
test -L "${sdk_cache}/artifacts/engine/linux-x64-profile"
test -L "${sdk_cache}/artifacts/engine/linux-x64-release"
test -L "${sdk_cache}/artifacts/engine/common/flutter_patched_sdk"
test -L "${sdk_cache}/artifacts/engine/common/flutter_patched_sdk_product"
test -L "${sdk_cache}/pkg/sky_engine"
test -w "${sdk_cache}"
test ! -w /opt/flutter

# Verify stamps
test "$(cat "${sdk_cache}/.gentoo-sdk-identity")" = "source:${EXPECTED_FLUTTER_PVR}"
test "$(cat "${XDG_CACHE_HOME}/flutter/pub-cache/.gentoo-flutter-pub-seed-version")" = "${EXPECTED_FLUTTER_PVR}"

# 4. Foreign SDK identity refuses reuse without replacing existing data.
before=$(sha256sum "${sdk_cache}/flutter_tools.snapshot")
printf '%s\n' "binary:${EXPECTED_FLUTTER_PVR}" > "${sdk_cache}/.gentoo-sdk-identity"
if flutter --version > /tmp/flutter-foreign-cache.log 2>&1; then
	echo "foreign SDK cache was accepted" >&2
	exit 1
fi
grep -F "choose a fresh FLUTTER_CACHE_DIR" /tmp/flutter-foreign-cache.log
test "$(sha256sum "${sdk_cache}/flutter_tools.snapshot")" = "${before}"
test "$(cat "${sdk_cache}/.gentoo-sdk-identity")" = "binary:${EXPECTED_FLUTTER_PVR}"
printf '%s\n' "source:${EXPECTED_FLUTTER_PVR}" > "${sdk_cache}/.gentoo-sdk-identity"
flutter --version
# A caller's already populated Pub directory is not reseeded destructively.
explicit_pub="${HOME}/custom-pub"
mkdir -p "${explicit_pub}"
printf '%s\n' "caller data" > "${explicit_pub}/canary"
chmod 400 "${explicit_pub}/canary"
PUB_CACHE="${explicit_pub}" FLUTTER_CACHE_DIR="${HOME}/custom-sdk" flutter --version
test "$(cat "${explicit_pub}/canary")" = "caller data"
test "$(stat -c %a "${explicit_pub}/canary")" = 400
test "$(cat "${HOME}/custom-sdk/.gentoo-sdk-identity")" = "source:${EXPECTED_FLUTTER_PVR}"

# 5. Offline sample app create and build
flutter create --offline --empty --platforms=linux app
cd app
flutter build linux --debug
test -f build/linux/x64/debug/bundle/app

flutter build linux --release
test -f build/linux/x64/release/bundle/app
test -f build/linux/x64/release/bundle/lib/libapp.so
SMOKE

echo "Verifying package-managed SDK remained untouched"
docker exec "${gentoo_container}" bash -euxo pipefail <<'VERIFY'
find /opt/flutter -xdev -printf "%P %y %m\n" | sort > /tmp/flutter-tree.after
diff -u /tmp/flutter-tree.before /tmp/flutter-tree.after
sha256sum --check /tmp/flutter-files.before
echo "All package-managed Flutter files unmodified!"
VERIFY

echo "Flutter source integration test completed successfully!"
