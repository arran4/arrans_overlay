# SPDX-License-Identifier: GPL-3.0-only
EAPI=8

DESCRIPTION='Some utilities to rename files, to upper, lower, title, camel, kebab, darwin case and many more'
HOMEPAGE='https://github.com/arran4/rntocase'
SRC_URI="
	amd64? ( https://github.com/arran4/rntocase/releases/download/v0.3.7/rntocase_0.3.7_linux_amd64.tar.gz -> ${P}-rntocase_0.3.7_linux_amd64.tar.gz )
	arm64? ( https://github.com/arran4/rntocase/releases/download/v0.3.7/rntocase_0.3.7_linux_arm64.tar.gz -> ${P}-rntocase_0.3.7_linux_arm64.tar.gz )
"
LICENSE="GPL-3"
SLOT='0'
KEYWORDS="~amd64 ~arm64"
IUSE='doc'
RESTRICT="strip test"

S="${WORKDIR}"

src_configure() { :; }
src_compile() { :; }

install_compat() {
	printf '#!/bin/sh\nexec /usr/bin/rntocase %s "$@"\n' "$2" | newbin - "$1" ||
		die "Failed to install $1 compatibility command"
}

src_install() {
	dobin rntocase
	doman man/rntocase*.1
	if use doc; then
		dodoc LICENSE
	fi
	install_compat rnacronym acronym
	install_compat rnreverse reverse
	install_compat rntocamel camel
	install_compat rntodarwin darwin
	install_compat rntodelimited delimited
	install_compat rntokebab kebab
	install_compat rntolower lower
	install_compat rntolowerleading lowerleading
	install_compat rntopascal pascal
	install_compat rntosnake snake
	install_compat rntotitle title
	install_compat rntoupper upper
	install_compat rntoupperleading upperleading
	install_compat rntrim trim
}
