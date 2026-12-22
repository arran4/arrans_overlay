# SPDX-License-Identifier: MIT
# Shared local recipe for versioned ebuild symlinks.
# This binary-only package has no live build; versioned links supply PV.
EAPI=8

DESCRIPTION="Terminal-based Linux session selector and PAM-aware login manager"
HOMEPAGE="https://github.com/arran4/gocdm"
MY_URI="${HOMEPAGE}/releases/download/v${PV}"
SRC_URI="
	amd64? (
		${MY_URI}/gocdm_${PV}_linux_amd64.tar.gz ->
			${P}-gocdm_${PV}_linux_amd64.tar.gz
	)
	arm64? (
		${MY_URI}/gocdm_${PV}_linux_arm64.tar.gz ->
			${P}-gocdm_${PV}_linux_arm64.tar.gz
	)
"
S="${WORKDIR}"

LICENSE="GPL-2"
SLOT="0"
KEYWORDS="~amd64 ~arm64"
RESTRICT="strip"
RDEPEND="
	elibc_glibc? ( sys-libs/glibc )
	sys-libs/pam
"

# The upstream PAM-enabled Linux binaries require glibc. The overlay cannot
# mask a package specifically in its master repository's musl profiles.
# Reject unsupported libc at pretend/setup rather than declaring impossible
# REQUIRED_USE against a profile-forced USE flag.
gocdm_check_libc() {
	use elibc_glibc || die "GoCDM binary requires a glibc profile."
}

pkg_pretend() {
	gocdm_check_libc
}

pkg_setup() {
	gocdm_check_libc
}

src_install() {
	dobin gocdm
	# Preserve existing getty overrides and scripts using this path.
	dosym ../../usr/bin/gocdm /opt/bin/gocdm

	dodoc README.md license.txt profile.sh
	newdoc examples/cdmrc cdmrc.example

	insinto /usr/share/gocdm/themes
	doins themes/*
}

pkg_postinst() {
	elog "GoCDM does not change getty, PAM, SDDM or shell startup configuration."
	elog "See ${EROOT}/usr/share/doc/${PF}/ and"
	elog "https://arran4.github.io/gocdm/ for optional integration."

	elog "Optional systemd login-manager setup (experimental; use a test system):"
	elog "Keep tty1 and an independent administrator session working initially."
	elog "Verify the PAM login service, and inspect existing getty overrides."
	elog "Choose an unused VT, e.g. tty2 (not the VT occupied by SDDM)."
	elog "Run: sudo systemctl edit --drop-in=zz-gocdm.conf getty@tty2.service"
	elog "Save any existing file of that name first; enter this override:"
	elog "  [Service]"
	elog "  ExecStart="
	elog "  ExecStart=-/usr/bin/gocdm -mode=login"
	elog "  StandardInput=tty"
	elog "  StandardOutput=tty"
	elog "  StandardError=tty"
	elog "  TTYPath=/dev/%I"
	elog "  TTYReset=yes"
	elog "  TTYVHangup=yes"
	elog "  TTYVTDisallocate=yes"
	elog "Check: systemctl cat getty@tty2.service"
	elog "From the recovery session, run:"
	elog "  sudo systemctl daemon-reload"
	elog "  sudo systemctl restart getty@tty2.service"
	elog "Test console and desktop login, logout and repeated login."

	elog "For package-managed tty1-5 overrides, consider app-misc/gocdm-getty-config."
	elog "Enable its getty USE flag only after testing a spare VT; see its README."
	elog "Alternatively, to manually replace SDDM and all but one local getty:"
	elog "Save current service enablement and systemctl get-default output."
	elog "Keep a stock getty on tty6; verify it has no GoCDM override."
	elog "  sudo systemctl enable --now getty@tty6.service"
	elog "Verify conventional tty6 login before replacing tty1."
	elog "Apply the same named drop-in to each of tty1 through tty5,"
	elog "checking existing overrides; never apply it to tty6 or serial gettys."
	elog "Enable the local gettys and disable SDDM for the next boot:"
	elog "  sudo systemctl enable getty@tty{1..6}.service"
	elog "  sudo systemctl disable sddm.service"
	elog "  sudo systemctl set-default multi-user.target"
	elog "Do not stop SDDM or restart an occupied VT from your desktop."
	elog "Reboot when ready; tty1-5 should offer GoCDM and tty6 normal login."
	elog "Test the intended desktop and recovery login after reboot."

	elog "Rollback before uninstall: from tty6 or SSH, remove only the new"
	elog "zz-gocdm.conf drop-ins from getty@tty1 through tty5 (or restore"
	elog "their saved contents). Restore prior getty enablement and boot target."
	elog "If previously using SDDM, restore it for the next boot:"
	elog "  sudo systemctl enable sddm.service"
	elog "  sudo systemctl set-default graphical.target"
	elog "  sudo systemctl daemon-reload"
	elog "Reboot or restart only unused gettys; verify the original login."
	elog "OpenRC setup is not yet validated upstream."
	elog "Guide: https://arran4.github.io/gocdm/docs/login-manager/"
	elog "Desktop sessions: https://arran4.github.io/gocdm/docs/desktops/"
	elog "Recovery: https://arran4.github.io/gocdm/docs/recovery/"
}
