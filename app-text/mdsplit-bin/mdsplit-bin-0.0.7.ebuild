# SPDX-License-Identifier: MIT
# Generated via:
#   repository: https://github.com/arran4/arrans_overlay
#   commit: 6f6316431f60d4ed629ee324f33603d7116cb33f
#   workflow: .github/workflows/app-text-mdsplit-bin-update.yaml
EAPI=8
DESCRIPTION=""
DESCRIPTION+="Splits markdown files into chunks suitable for processing with "
DESCRIPTION+="other tools or making into slides"
HOMEPAGE=""
HOMEPAGE+="https://github.com/arran4/mdsplit"
SRC_URI=""
SRC_URI+=" amd64? (   "
SRC_URI+="https://github.com/arran4/mdsplit/releases/download/v0.0.7/mdsplit_0.0.7_linux_amd64.tar.gz "
SRC_URI+=" -> ${P}-mdsplit_${PV}_linux_amd64.tar.gz  )   arm64? (   "
SRC_URI+="https://github.com/arran4/mdsplit/releases/download/v0.0.7/mdsplit_0.0.7_linux_arm64.tar.gz "
SRC_URI+=" -> ${P}-mdsplit_${PV}_linux_arm64.tar.gz  )  "
RESTRICT="mirror"
LICENSE=""
LICENSE+="MIT"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
IUSE=""

REQUIRED_USE=""

RDEPEND=""

S="${WORKDIR}"

src_unpack() {
	if use amd64; then
		unpack "${DISTDIR}/${P}-mdsplit_${PV}_linux_amd64.tar.gz" \
			|| die "Failed to unpack archive file"
	fi
	if use arm64; then
		unpack "${DISTDIR}/${P}-mdsplit_${PV}_linux_arm64.tar.gz" \
			|| die "Failed to unpack archive file"
	fi
}

src_install() {
	exeinto /opt/bin
	if use amd64; then
		newexe \
			"mdsplit" \
			"mdsplit" \
			|| die "Failed to install Binary"
	fi
	if use arm64; then
		newexe \
			"mdsplit" \
			"mdsplit" \
			|| die "Failed to install Binary"
	fi
}
