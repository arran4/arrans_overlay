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
	app-arch/unzip
	app-arch/zip
	app-editors/vim
	app-eselect/eselect-repository
	app-misc/jq
	app-misc/tmux
	app-portage/cpuid2cpuflags
	app-portage/eix
	app-portage/gentoolkit
	app-portage/portage-utils
	app-shells/zsh
	app-text/tree
	dev-debug/strace
	dev-util/github-cli
	dev-util/gitlab-cli
	dev-vcs/git
	net-analyzer/tcpdump
	net-misc/curl
	sys-apps/dmidecode
	sys-apps/etckeeper
	sys-apps/ethtool
	sys-apps/lm-sensors
	sys-apps/pciutils
	sys-apps/ripgrep
	sys-apps/smartmontools
	sys-apps/usbutils
	sys-process/btop
	sys-process/lsof
	sys-process/psmisc
"

src_install() {
	:
}
