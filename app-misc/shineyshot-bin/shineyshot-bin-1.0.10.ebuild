# SPDX-License-Identifier: MIT
# pull-packager-ebuild: v1 arran4/shineyshot app-misc/shineyshot-bin
EAPI=8

DESCRIPTION="Screenshot capture and annotation for X11 and Wayland"
HOMEPAGE="https://github.com/arran4/shineyshot"
SRC_URI="
	arm64? ( https://github.com/arran4/shineyshot/releases/download/v1.0.10/shineyshot_1.0.10_Linux_arm64.tar.gz -> ${P}-shineyshot_1.0.10_Linux_arm64.tar.gz )
	arm? ( https://github.com/arran4/shineyshot/releases/download/v1.0.10/shineyshot_1.0.10_Linux_armv7.tar.gz -> ${P}-shineyshot_1.0.10_Linux_armv7.tar.gz )
	x86? ( https://github.com/arran4/shineyshot/releases/download/v1.0.10/shineyshot_1.0.10_Linux_i386.tar.gz -> ${P}-shineyshot_1.0.10_Linux_i386.tar.gz )
	amd64? ( https://github.com/arran4/shineyshot/releases/download/v1.0.10/shineyshot_1.0.10_Linux_x86_64.tar.gz -> ${P}-shineyshot_1.0.10_Linux_x86_64.tar.gz )
"
S="${WORKDIR}"

LICENSE="AGPL-3"
SLOT="0"
KEYWORDS="~amd64 ~arm ~arm64 ~x86"
IUSE="doc"
RESTRICT="strip"

# This archive contains an already-built binary and an upstream install-only
# Makefile. In particular the default EAPI compile phase must not run make.
src_compile() { :; }

src_install() {
	dobin shineyshot
	dosym ../../usr/bin/shineyshot /opt/bin/shineyshot
	insinto /usr/share/applications
	doins assets/shineyshot.desktop
	insinto /usr/share/icons/hicolor/scalable/apps
	doins assets/icons/shineyshot.svg
	doman docs/shineyshot.1
	if use doc; then
		dodoc README.md
	fi
}
