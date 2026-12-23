# Copyright 2026 Arran Ubels
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Opt-in strict encrypted DNS configuration for systemd-resolved"
HOMEPAGE="https://github.com/arran4/arrans_overlay"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
IUSE="+cloudflare google quad9 systemd"
REQUIRED_USE="^^ ( cloudflare google quad9 )"

S="${WORKDIR}"

RDEPEND="
	app-misc/ca-certificates
	systemd? ( sys-apps/systemd[dns-over-tls] )
"

src_install() {
	insinto /usr/lib/systemd/resolved.conf.d
	if use cloudflare; then
		newins "${FILESDIR}/cloudflare.conf" 60-arrans-resolved.conf
	elif use google; then
		newins "${FILESDIR}/google.conf" 60-arrans-resolved.conf
	elif use quad9; then
		newins "${FILESDIR}/quad9.conf" 60-arrans-resolved.conf
	else
		die "Select one DNS provider"
	fi

	newdoc "${FILESDIR}/README-r1.md" README.md
}
