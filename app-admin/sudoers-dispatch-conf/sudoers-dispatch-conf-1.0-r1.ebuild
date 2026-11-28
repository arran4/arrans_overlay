EAPI=8

DESCRIPTION="Installs a sudoers.d drop-in to enable dispatch-conf without password"
HOMEPAGE="https://www.sudo.ws/"
LICENSE="public-domain"
SLOT="0"
KEYWORDS="~amd64 ~arm ~arm64"

RDEPEND="app-admin/sudo"

S="${WORKDIR}"

src_install() {
    insinto /etc/sudoers.d
    newins "${FILESDIR}"/10-dispatch-conf 10-dispatch-conf
    fperms 0440 /etc/sudoers.d/10-dispatch-conf
}

pkg_postinst() {
    elog "Installed /etc/sudoers.d/10-dispatch-conf."
    ewarn "Members of wheel can run dispatch-conf without a password."
    ewarn "dispatch-conf can edit privileged configuration files and invoke an editor as root."
    elog "Ensure /etc/sudoers includes /etc/sudoers.d via @includedir or #includedir."
    elog "Keep the package-managed /etc/sudoers defaults; put local policy in sudoers.d."
    ewarn "Before accepting a sudoers update in dispatch-conf, verify that needed local rules"
    ewarn "are preserved in drop-ins and that the include directive remains enabled."
    elog "Validate the complete configuration with visudo -c and check access with sudo -l."
}
