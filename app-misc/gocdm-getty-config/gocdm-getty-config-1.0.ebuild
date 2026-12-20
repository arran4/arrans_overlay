# Copyright 2026 Arran Ubels
# Distributed under the terms of the GNU General Public License v2

EAPI=8

DESCRIPTION="Opt-in GoCDM login-manager configuration for local systemd VTs"
HOMEPAGE="https://github.com/arran4/arrans_overlay"

S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
IUSE="getty systemd"
REQUIRED_USE="getty? ( systemd )"

RDEPEND="
	>=app-misc/gocdm-bin-0.0.29-r1
	getty? ( systemd? ( sys-apps/systemd ) )
"

src_install() {
	dodoc "${FILESDIR}/README.md"

	use getty || return 0

	local vt
	# Gentoo systemd uses /usr/lib/systemd/system for vendor units.
	for vt in 1 2 3 4 5; do
		insinto "/usr/lib/systemd/system/getty@tty${vt}.service.d"
		newins "${FILESDIR}/gocdm-getty.conf" 50-gocdm.conf
	done
}

pkg_postinst() {
	elog "No services, boot target or PAM policy were changed automatically."
	elog "Read ${EROOT}/usr/share/doc/${PF}/README.md*"
	elog "before changing login managers."

	if use getty; then
		elog "Installed GoCDM drop-ins for tty1-5; tty6 is untouched."
		elog "They take effect on daemon reload/reboot and a new getty start."
		elog "Keep an independent recovery session; verify normal tty6 login."
		elog "After testing GoCDM, switch from SDDM at the next boot:"
		elog "  sudo systemctl enable getty@tty{1..6}.service"
		elog "  sudo systemctl disable sddm.service"
		elog "  sudo systemctl set-default multi-user.target"
		elog "  sudo systemctl daemon-reload"
		elog "Reboot when ready; do not restart an occupied VT."
	else
		elog "USE=-getty stages GoCDM without installing drop-ins."
		elog "To activate, set USE=getty systemd for this package"
		elog "and re-emerge it after testing direct login on a spare VT."
		elog "To return to SDDM, restore its enablement and boot target."
	fi
}
