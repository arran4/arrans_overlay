EAPI=8

DESCRIPTION="Allow wheel to run selected emerge commands without a password"
HOMEPAGE="https://www.sudo.ws/"
LICENSE="public-domain"
SLOT="0"
KEYWORDS="~amd64 ~arm ~arm64"

RDEPEND="app-admin/sudo"

S="${WORKDIR}"

src_install() {
    insinto /etc/sudoers.d
    newins "${FILESDIR}"/10-emerge 10-emerge
    fperms 0440 /etc/sudoers.d/10-emerge
}

pkg_postinst() {
    ewarn "Passwordless emerge permits root-equivalent package management."
}
