# Copyright 2026 Gentoo Authors
# Distributed under the terms of the GNU General Public License v2

# Generated via:
# .github/workflows/dev-lang-flutter-bin-update.yaml

EAPI=8

DESCRIPTION="Flutter makes it easy to build apps for mobile and beyond"
HOMEPAGE="https://flutter.dev/"

# g2 <= 0.0.97 treats the Gentoo -rN revision as part of PV/P when parsing an
# ebuild filename, unlike Portage. Keep the upstream version explicit so its
# Manifest lint resolves the same distfile name; the update workflow rewrites
# this value when copying the packaging to a new upstream Flutter release.
UPSTREAM_PV="3.50.4"
U="https://storage.googleapis.com/flutter_infra_release/releases/stable/linux"
SRC_URI="
	amd64? (
		${U}/flutter_linux_${UPSTREAM_PV}-stable.tar.xz
			-> ${PN}-${UPSTREAM_PV}.amd64.tar.xz
	)
"

LICENSE="BSD"
SLOT="0"
KEYWORDS="~amd64"

RDEPEND="
	!dev-lang/flutter
	app-arch/tar
	app-arch/xz-utils
	dev-vcs/git
	sys-apps/coreutils
	sys-apps/util-linux
"

S="${WORKDIR}/flutter"

PATCHES=(
	"${FILESDIR}/${PN}-user-pub-config.patch"
)

src_compile() {
	# flutter_tools.snapshot is supplied precompiled in the release archive. Our
	# Dart-side cache patch therefore needs a new snapshot or it would never be
	# executed. Flutter strips .dart_tool from release bundles and ships the pub
	# packages as .pub-preload-cache/*.tar.gz. Expand those archives into a
	# temporary build-time pub cache and retain the generated flutter_tools package
	# configuration so Flutter never needs to repair its own SDK at runtime.
	local dart="${S}/bin/cache/dart-sdk/bin/dart"
	local tools="${S}/packages/flutter_tools"
	local snapshot="${S}/bin/cache/flutter_tools.snapshot"
	local preload_cache="${S}/.pub-preload-cache"
	local pub_cache="${T}/flutter-pub-build-cache"
	local package_config="${tools}/.dart_tool/package_config.json"
	local build_home="${T}"
	local preload_archive

	[[ -d "${preload_cache}" ]] ||
		die "Flutter installation bundle has no pub preload cache"
	preload_archive=$(
		find "${preload_cache}" -maxdepth 1 -type f -name '*.tar.gz' \
			-print -quit
	) || die
	[[ -n "${preload_archive}" ]] ||
		die "Flutter installation bundle has no preloaded pub archives"

	HOME="${build_home}" PUB_CACHE="${pub_cache}" \
		"${dart}" pub --suppress-analytics cache preload \
		"${preload_cache}"/*.tar.gz ||
		die "failed to preload bundled pub packages"

	(
		cd "${tools}" || exit 1
		HOME="${build_home}" PUB_CACHE="${pub_cache}" \
			"${dart}" pub --suppress-analytics get --offline
	) || die "failed to prepare flutter_tools dependencies"

	[[ -f "${package_config}" ]] ||
		die "flutter_tools package_config.json was not generated"

	"${dart}" --verbosity=error \
		--snapshot="${snapshot}" \
		--snapshot-kind=app-jit \
		--packages="${package_config}" \
		--no-enable-mirrors \
		"${tools}/bin/flutter_tools.dart" ||
		die "failed to rebuild flutter_tools.snapshot"
	# Record a stable marker rather than a Portage or system pub-cache path.
	# The launcher resolves it against the user's PUB_CACHE before Flutter runs.
	grep -Fq "${pub_cache}" "${package_config}" ||
		die "flutter_tools package config has no pub-cache paths"
	sed -i "s#file://${pub_cache}/#file:///__gentoo_pub_cache__/#g" "${package_config}" ||
		die "failed to mark tool pub-cache paths"
	grep -Fq 'file:///__gentoo_pub_cache__/' "${package_config}" ||
		die "could not mark tool pub-cache paths"
	if grep -Fq "${T}" "${package_config}" || grep -Fq "${S}" "${package_config}"; then
		die "flutter_tools package config still has a build directory path"
	fi
	# Keep the upstream compressed preload. Do not install the expanded build cache.
}

src_install() {
	local wrapper="${T}/flutter"
	sed \
		-e "s/@PV@/${PV}/g" \
		-e "s/@PVR@/${PVR}/g" \
		"${FILESDIR}/${PN}-wrapper" > "${wrapper}" || die
	dobin "${wrapper}"

	insinto /opt/flutter
	local entry
	shopt -s dotglob
	doins -r "${S}"/*
	shopt -u dotglob
	# doins installs data non-executable. Restore executability only for
	# executable regular files in the upstream SDK, not the entire image.
	while IFS= read -r -d "" entry; do
		fperms 0755 "/opt/flutter/${entry#"${S}/"}"
	done < <(find "${S}" -type f -perm /111 -print0)

	# Preserve the old overlay entry point while making /usr/bin/flutter the
	# canonical launcher.
	dosym -r "/usr/bin/flutter" "/opt/bin/flutter"
}
