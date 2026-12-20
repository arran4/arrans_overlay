EAPI=8

DESCRIPTION="Allow wheel to run dispatch-conf without a password"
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
    ewarn "Passwordless dispatch-conf can invoke an editor as root."
}
