EAPI=8

DESCRIPTION="Enable authenticated sudo access for wheel via sudoers.d"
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
    elog "With /etc/sudoers.d enabled, leave the %wheel rule in /etc/sudoers commented out."
    elog "You no longer need to merge that rule into sudoers during dispatch-conf."
}
