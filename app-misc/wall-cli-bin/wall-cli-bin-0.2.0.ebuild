# SPDX-License-Identifier: MIT
# pull-packager-ebuild: v1 arran4/wall app-misc/wall-cli-bin
EAPI=8

DESCRIPTION="Self-hosted card wall and authenticated task CLI"
HOMEPAGE="https://github.com/arran4/wall"
SRC_URI="
	amd64? ( https://github.com/arran4/wall/releases/download/v0.2.0/wall_0.2.0_linux_amd64.tar.gz -> ${P}-wall_0.2.0_linux_amd64.tar.gz )
	arm64? ( https://github.com/arran4/wall/releases/download/v0.2.0/wall_0.2.0_linux_arm64.tar.gz -> ${P}-wall_0.2.0_linux_arm64.tar.gz )
"
S="${WORKDIR}"

LICENSE="AGPL-3"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
RESTRICT="strip"

src_install() {
	newbin wall wall-cli
	dodoc README.md LICENSE docs/*.md
	insinto /usr/share/wall/skills/wall
	doins skills/wall/SKILL.md
}
