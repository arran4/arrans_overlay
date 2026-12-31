# SPDX-License-Identifier: MIT
# Generated via:
#   repository: https://github.com/arran4/arrans_overlay
#   commit: d3f77f1f10c8ee88c9361e4c271eefe24850a99e
#   workflow: .github/workflows/dev-util-layerx-bin-update.yaml
EAPI=8
DESCRIPTION=""
DESCRIPTION+="Interactive Docker image layer inspector"
HOMEPAGE=""
HOMEPAGE+="https://github.com/deveshctl/layerx"
SRC_URI=""
SRC_URI+=" amd64? (   "
SRC_URI+="https://github.com/deveshctl/layerx/releases/download/v1.7.0/layerx_linux_amd64.tar.gz "
SRC_URI+=" -> ${P}-layerx_linux_amd64.tar.gz  )   arm64? (   "
SRC_URI+="https://github.com/deveshctl/layerx/releases/download/v1.7.0/layerx_linux_arm64.tar.gz "
SRC_URI+=" -> ${P}-layerx_linux_arm64.tar.gz  )  "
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
		unpack "${DISTDIR}/${P}-layerx_linux_amd64.tar.gz" \
			|| die "Failed to unpack archive file"
	fi
	if use arm64; then
		unpack "${DISTDIR}/${P}-layerx_linux_arm64.tar.gz" \
			|| die "Failed to unpack archive file"
	fi
}

src_install() {
	exeinto /opt/bin
	if use amd64; then
		newexe \
			"layerx" \
			"layerx" \
			|| die "Failed to install Binary"
	fi
	if use arm64; then
		newexe \
			"layerx" \
			"layerx" \
			|| die "Failed to install Binary"
	fi
}
