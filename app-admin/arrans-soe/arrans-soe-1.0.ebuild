# Copyright 2026 Arran Ubels
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Common administration tools for a Gentoo operating environment"
HOMEPAGE="https://github.com/arran4/arrans_overlay"

S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64"

RDEPEND="
	app-admin/sudo
	app-editors/vim
	app-eselect/eselect-repository
	app-misc/jq
	app-misc/tmux
	app-portage/cpuid2cpuflags
	app-portage/eix
	app-portage/gentoolkit
	app-shells/zsh
	dev-vcs/git
	net-misc/curl
	sys-apps/dmidecode
	sys-apps/etckeeper
	sys-apps/ethtool
	sys-apps/lm-sensors
	sys-apps/pciutils
	sys-apps/ripgrep
	sys-apps/smartmontools
	sys-process/btop
	sys-process/lsof
"

src_install() {
	:
}
