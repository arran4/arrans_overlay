# SPDX-License-Identifier: MIT
# Generated from scripts/gocdm-bin.ebuild.in by the retained GoCDM updater.
EAPI=8

DESCRIPTION="Terminal-based Linux session selector and PAM-aware login manager"
HOMEPAGE="https://github.com/arran4/gocdm"
MY_URI="${HOMEPAGE}/releases/download/v${PV}"
SRC_URI="
	amd64? (
		${MY_URI}/gocdm_${PV}_linux_amd64.tar.gz ->
			${P}-gocdm_${PV}_linux_amd64.tar.gz
	)
	arm64? (
		${MY_URI}/gocdm_${PV}_linux_arm64.tar.gz ->
			${P}-gocdm_${PV}_linux_arm64.tar.gz
	)
"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
RESTRICT="strip"
RDEPEND="
	sys-libs/glibc
	sys-libs/pam
"

src_install() {
	dobin gocdm
	# Preserve existing getty overrides and scripts using this path.
	dosym ../../usr/bin/gocdm /opt/bin/gocdm

	dodoc README.md license.txt profile.sh
	newdoc examples/cdmrc cdmrc.example

	insinto /usr/share/gocdm/themes
	doins themes/*
}

pkg_postinst() {
	elog "GoCDM does not change getty, PAM or shell startup configuration."
	elog "See ${EROOT}/usr/share/doc/${PF}/ and"
	elog "https://arran4.github.io/gocdm/ for optional integration."
}
