# Copyright 2026 Arran Ubels
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Opt-in systemd hardware watchdog configuration"
HOMEPAGE="https://systemd.io/"

S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64"

# Configuration only: do not pull in systemd on non-systemd profiles.
src_install() {
	insinto /usr/lib/systemd/system.conf.d
	doins "${FILESDIR}/60-hardware-watchdog.conf"
}

pkg_postinst() {
	ewarn "This policy is inert on systems not running systemd as PID 1."
	ewarn "On systemd, automatic watchdog resets become enabled the next"
	ewarn "time the manager reads its configuration. Verify hardware support,"
	ewarn "device selection and physical recovery access before activation."
	elog "Set WatchdogDevice= in a later /etc/systemd/system.conf.d drop-in"
	elog "if the default watchdog is not appropriate."
	elog "Override RuntimeWatchdogSec=0 and RebootWatchdogSec=0 to disable"
	elog "both watchdog policies, or mask 60-hardware-watchdog.conf with a"
	elog "same-named symlink to /dev/null in /etc/systemd/system.conf.d."
	elog "See systemd-system.conf(5) for details."
}
