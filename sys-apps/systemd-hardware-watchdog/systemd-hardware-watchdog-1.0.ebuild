# Copyright 2026
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Opt-in systemd hardware watchdog configuration"
HOMEPAGE="https://www.freedesktop.org/software/systemd/man/latest/systemd-system.conf.html"
LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64"
RDEPEND="sys-apps/systemd"
S="${WORKDIR}"

src_install() {
	insinto /usr/lib/systemd/system.conf.d
	doins "${FILESDIR}/60-hardware-watchdog.conf"
}

pkg_postinst() {
	ewarn "Installing this package enables automatic hardware watchdog resets"
	ewarn "the next time systemd reads its manager configuration."
	ewarn "Verify watchdog support, the correct device and physical recovery"
	ewarn "access before rebooting or re-executing the system manager."
	elog "On hosts with multiple watchdog devices, set WatchdogDevice="
	elog "in a later /etc/systemd/system.conf.d/ drop-in."
	elog "To disable runtime watchdog resets, override RuntimeWatchdogSec=0"
	elog "or mask 60-hardware-watchdog.conf with a symlink to /dev/null"
	elog "in /etc/systemd/system.conf.d/ before activation."
	elog "See systemd-system.conf(5) for details."
}
