# SPDX-License-Identifier: MIT
# pull-packager-ebuild: v1 arran4/gocdm app-misc/gocdm-bin
EAPI=8

DESCRIPTION="Terminal-based Linux session selector and PAM-aware login manager"
HOMEPAGE="https://github.com/arran4/gocdm"
SRC_URI="
	amd64? ( https://github.com/arran4/gocdm/releases/download/v0.0.32/gocdm_0.0.32_linux_amd64.tar.gz -> ${P}-gocdm_0.0.32_linux_amd64.tar.gz )
	arm64? ( https://github.com/arran4/gocdm/releases/download/v0.0.32/gocdm_0.0.32_linux_arm64.tar.gz -> ${P}-gocdm_0.0.32_linux_arm64.tar.gz )
"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
RESTRICT="strip"
RDEPEND="
	elibc_glibc? ( sys-libs/glibc )
	sys-libs/pam
"

# The upstream PAM-enabled Linux binaries require glibc. The overlay cannot
# mask a package specifically in its master repository's musl profiles.
# Reject unsupported libc at pretend/setup rather than declaring impossible
# REQUIRED_USE against a profile-forced USE flag.
gocdm_check_libc() {
	use elibc_glibc || die "GoCDM binary requires a glibc profile."
}

pkg_pretend() {
	gocdm_check_libc
}

pkg_setup() {
	gocdm_check_libc
}

src_install() {
	dobin gocdm
	# Preserve existing getty overrides and scripts using this path.
	dosym ../../usr/bin/gocdm /opt/bin/gocdm

	dodoc README.md license.txt profile.sh
	if [[ -f examples/gocdmrc ]]; then
		newdoc examples/gocdmrc gocdmrc.example
	else
		newdoc examples/cdmrc cdmrc.example
	fi

	insinto /usr/share/gocdm/themes
	doins themes/*
}

pkg_postinst() {
	elog "GoCDM does not enable getty or change PAM or SDDM settings."
	elog "For package-managed systemd login, see app-misc/gocdm-getty-config."
	elog "Configuration, integration and recovery: https://arran4.github.io/gocdm/docs/"
}
