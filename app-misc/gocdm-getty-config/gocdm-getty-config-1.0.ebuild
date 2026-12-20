# Copyright 2026 Arran Ubels
# Distributed under the terms of the GNU General Public License v2

EAPI=8

inherit systemd

DESCRIPTION="Opt-in GoCDM login-manager configuration for local systemd VTs"
HOMEPAGE="https://github.com/arran4/arrans_overlay"

S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
IUSE="getty"

RDEPEND="
	>=app-misc/gocdm-bin-0.0.29-r1
	sys-apps/systemd
"

src_install() {
	dodoc "${FILESDIR}/README.md"

	use getty || return 0

	local unitdir vt
	unitdir=$(systemd_get_systemunitdir)
	unitdir=${unitdir#"${EPREFIX}"}
	for vt in 1 2 3 4 5; do
		insinto "${unitdir}/getty@tty${vt}.service.d"
		newins "${FILESDIR}/gocdm-getty.conf" 50-gocdm.conf
	done
}

pkg_postinst() {
	elog "No services, boot target or PAM policy were changed automatically."
	elog "Read ${EROOT}/usr/share/doc/${PF}/README.md* before changing login managers."

	if use getty; then
		elog "GoCDM getty drop-ins were installed for tty1-5; tty6 is untouched."
		elog "They take effect on a systemd reload/reboot and subsequent getty start."
		elog "Keep an independent recovery session and verify ordinary tty6 login."
		elog "After testing GoCDM, switch from SDDM at the next boot:"
		elog "  sudo systemctl enable getty@tty{1..6}.service"
		elog "  sudo systemctl disable sddm.service"
		elog "  sudo systemctl set-default multi-user.target"
		elog "  sudo systemctl daemon-reload"
		elog "Reboot when ready; do not restart an occupied VT."
	else
		elog "USE=-getty stages GoCDM without installing login-manager drop-ins."
		elog "To activate the getty configuration, set USE=getty for this package"
		elog "and re-emerge it after testing direct login on a spare VT."
		elog "To return to SDDM, restore its enablement and original boot target."
	fi
}
