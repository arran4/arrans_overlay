# Copyright 2026 Arran Ubels
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Opt-in strict encrypted DNS configuration for systemd-resolved"
HOMEPAGE="https://github.com/arran4/arrans_overlay"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
IUSE="systemd"

S="${WORKDIR}"

RDEPEND="
	app-misc/ca-certificates
	systemd? ( sys-apps/systemd[dns-over-tls] )
"

src_install() {
	insinto /usr/lib/systemd/resolved.conf.d
	doins "${FILESDIR}/60-arrans-resolved.conf"
	dodoc "${FILESDIR}/README.md"
}
