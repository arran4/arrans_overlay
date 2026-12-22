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
	|| ( app-admin/chezmoi app-admin/chezmoi-bin )
	app-admin/g2-bin
	app-admin/sudo
	app-arch/unzip
	app-arch/zip
	app-editors/vim
	app-eselect/eselect-repository
	app-misc/gocdm-bin
	app-misc/jq
	app-misc/mc
	app-misc/tmux
	app-misc/uptimed
	app-portage/cpuid2cpuflags
	app-portage/eix
	app-portage/gentoolkit
	app-portage/portage-utils
	app-shells/bash-completion
	app-shells/zsh
	app-text/tree
	dev-debug/strace
	dev-util/github-cli
	dev-util/gitlab-cli
	dev-vcs/git
	net-analyzer/tcpdump
	net-ftp/lftp
	net-misc/curl
	net-misc/openssh
	net-misc/rsync
	sys-apps/dmidecode
	sys-apps/etckeeper
	sys-apps/ethtool
	sys-apps/lm-sensors
	sys-apps/lxa-bin
	sys-apps/mlocate
	sys-apps/pciutils
	sys-apps/ripgrep
	sys-apps/smartmontools
	sys-apps/usbutils
	sys-fs/btrfs-progs
	sys-fs/dosfstools
	sys-fs/duf
	sys-process/btop
	sys-process/htop
	sys-process/lsof
	sys-process/psmisc
	www-client/elinks
"

src_install() {
	:
}
