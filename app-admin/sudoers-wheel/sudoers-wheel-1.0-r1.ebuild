EAPI=8

DESCRIPTION="Installs a sudoers.d drop-in to enable wheel group sudo access"
HOMEPAGE="https://www.sudo.ws/"
LICENSE="public-domain"
SLOT="0"
KEYWORDS="~amd64 ~arm ~arm64"

S="${WORKDIR}"

src_install() {
    insinto /etc/sudoers.d
    newins "${FILESDIR}"/00-wheel 00-wheel
    fperms 0440 /etc/sudoers.d/00-wheel
}

pkg_postinst() {
    elog "Installed /etc/sudoers.d/00-wheel."
    ewarn "Members of wheel can run any command via sudo with authentication."
    elog "Ensure /etc/sudoers includes /etc/sudoers.d via @includedir or #includedir."
    elog "Keep the package-managed /etc/sudoers defaults; put local policy in sudoers.d."
    ewarn "Before accepting a sudoers update in dispatch-conf, verify that needed local rules"
    ewarn "are preserved in drop-ins and that the include directive remains enabled."
    elog "Validate the complete configuration with visudo -c and check access with sudo -l."
}
