EAPI=8

DESCRIPTION="A DBus notification agent for Portage sync completion"
HOMEPAGE="https://github.com/arran4/arrans_overlay"

LICENSE="MIT"
SLOT="0"
KEYWORDS="~amd64"

RDEPEND="
	app-shells/bash
	dev-libs/glib:2
	sys-apps/coreutils
	sys-apps/util-linux
"

S="${WORKDIR}"

src_install() {
	exeinto /etc/portage/postsync.d
	newexe "${FILESDIR}/portage-sync-notifier-r1" portage-sync-notifier
}
