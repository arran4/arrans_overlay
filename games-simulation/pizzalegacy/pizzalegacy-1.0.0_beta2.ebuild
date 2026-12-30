# Copyright 2026 Gentoo Authors
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit cmake desktop

MY_PV="${PV/_beta/-beta.}"

DESCRIPTION="Open-source reimplementation of Pizza Tycoon (Pizza Connection)"
HOMEPAGE="https://pizzalegacy.nl/ https://codeberg.org/cowomaly/pizzalegacy"
SRC_URI="https://codeberg.org/cowomaly/pizzalegacy/archive/v${MY_PV}.tar.gz
	-> ${P}.tar.gz"
S="${WORKDIR}/${PN}"

LICENSE="GPL-3+ MIT Boost-1.0"
SLOT="0"
KEYWORDS="~amd64"
IUSE="+music test"
RESTRICT="!test? ( test )"

RDEPEND="
	>=media-libs/libsdl3-3.4.0
	dev-libs/libfmt:=
	sys-libs/zlib:=
	music? ( >=media-libs/libadlmidi-1.6.1:= )
"
DEPEND="
	${RDEPEND}
	test? ( >=dev-cpp/catch-3 )
"
BDEPEND="
	>=dev-build/cmake-3.25
	virtual/pkgconfig
"

src_configure() {
	local mycmakeargs=(
		-DUSE_CCACHE=OFF
		-DPLEGACY_ENABLE_MUSIC=$(usex music)
		-DPLEGACY_BUILD_TESTS=$(usex test)
	)
	cmake_src_configure
}

src_install() {
	# The engine loads its data directory relative to the executable.
	exeinto /usr/libexec/${PN}
	doexe "${BUILD_DIR}/plegacy"
	insinto /usr/libexec/${PN}
	doins -r "${BUILD_DIR}/data"
	dosym ../libexec/${PN}/plegacy /usr/bin/plegacy

	domenu assets/plegacy.desktop
	newicon -s 256 assets/plegacy_256.png plegacy.png

	dodoc README.md docs/CREDITS.md
	docinto licenses
	dodoc LICENSES/*
}

pkg_postinst() {
	elog "Pizza Legacy requires the original English DOS Pizza Tycoon /"
	elog "Pizza Connection game files. On first launch, select the directory"
	elog "containing PT.EXE (including from a Steam or GOG installation)."
}
