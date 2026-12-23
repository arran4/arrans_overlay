# Copyright 2026 Arran Ubels
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Opt-in strict encrypted DNS configuration for systemd-resolved"
HOMEPAGE="https://github.com/arran4/arrans_overlay"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
IUSE="+cloudflare google quad9 systemd"
REQUIRED_USE="|| ( cloudflare google quad9 )"

S="${WORKDIR}"

RDEPEND="
	app-misc/ca-certificates
	systemd? ( sys-apps/systemd[dns-over-tls] )
"

src_install() {
	insinto /usr/lib/systemd/resolved.conf.d
	newins "${FILESDIR}/60-arrans-resolved-base.conf" 60-arrans-resolved.conf
	use cloudflare && newins "${FILESDIR}/cloudflare.conf" 61-arrans-resolved-cloudflare.conf
	use google && newins "${FILESDIR}/google.conf" 62-arrans-resolved-google.conf
	use quad9 && newins "${FILESDIR}/quad9.conf" 63-arrans-resolved-quad9.conf

	newdoc "${FILESDIR}/README-r1.md" README.md
}
