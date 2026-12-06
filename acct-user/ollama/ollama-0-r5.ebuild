# New ebuild for creating the ollama user

EAPI=8

inherit acct-user

DESCRIPTION="System user for ollama"
HOMEPAGE="https://github.com/ollama/ollama"
LICENSE="BSD"
SLOT="0"
KEYWORDS="~amd64 ~arm64"

ACCT_USER_ID="-1"
ACCT_USER_GROUPS=( "ollama" "video" )
ACCT_USER_HOME="/var/lib/ollama"
ACCT_USER_HOME_PERMS=755

acct-user_add_deps

pkg_postinst() {
	acct-user_pkg_postinst
	elog "Restart Ollama to apply the updated home directory and supplementary groups."
	elog "Existing home contents are not moved. If your previous models are in a"
	elog "different directory, stop Ollama and review the paths before restarting."
	elog "Use ACCT_USER_OLLAMA_HOME in make.conf for a custom account home."
}
