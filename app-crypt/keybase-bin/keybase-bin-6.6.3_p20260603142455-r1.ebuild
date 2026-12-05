# Copyright 1999-2022 Gentoo Authors
# Copyright 2026 Arran Ubels
# Distributed under the terms of the GNU General Public License v2
# Adapted from powerman/powerman-overlay's app-crypt/keybase-bin.

EAPI=8

inherit systemd unpacker xdg

DESCRIPTION="Keybase desktop client, CLI and encrypted filesystem (binary package)"
HOMEPAGE="https://keybase.io/"
MY_COMMIT="f60f2ff97e"
MY_PV="${PV/_p/-}.${MY_COMMIT}"
SRC_URI="https://prerelease.keybase.io/linux_binaries/deb/keybase_${MY_PV}_amd64.deb"
S="${WORKDIR}"

LICENSE="BSD MIT"
SLOT="0"
KEYWORDS="~amd64"
RESTRICT="strip"
RDEPEND="
	!app-crypt/keybase
	!app-crypt/kbfs
	app-crypt/gnupg
	app-crypt/libsecret
	app-accessibility/at-spi2-core
	dev-libs/glib
	dev-libs/libayatana-appindicator
	dev-libs/nspr
	dev-libs/nss
	media-libs/alsa-lib
	media-libs/mesa
	net-print/cups
	sys-apps/dbus
	sys-apps/lsb-release
	sys-process/psmisc
	sys-fs/fuse:0
	sys-process/procps
	x11-libs/cairo
	x11-libs/gtk+:3
	x11-libs/libdrm
	x11-libs/libX11
	x11-libs/libXcomposite
	x11-libs/libXdamage
	x11-libs/libXext
	x11-libs/libXfixes
	x11-libs/libXrandr
	x11-libs/libXScrnSaver
	x11-libs/libXtst
	x11-libs/libxcb
	x11-libs/libxkbcommon
	x11-libs/pango
"
BDEPEND="$(unpacker_src_uri_depends)"

QA_PREBUILT="
	opt/keybase/*
	usr/bin/keybase
	usr/bin/kbfsfuse
	usr/bin/kbnm
	usr/bin/git-remote-keybase
	usr/bin/keybase-redirector
"

src_install() {
	# Retain the upstream Electron layout and executable modes, including
	# helpers and nested resources. Do not install or run apt-specific files.
	dodir /opt/keybase /usr/bin
	cp -a --no-preserve=ownership opt/keybase/. "${ED}/opt/keybase/" || die
	rm "${ED}/opt/keybase/post_install.sh" || die
	exeinto /usr/bin
	doexe usr/bin/*

	# Install only the desktop integration and browser native messaging
	# manifests, not the Debian repository/keyring or cron scripts.
	local path
	for path in usr/share/applications usr/share/icons usr/share/mime/packages \
		etc/opt/chrome/native-messaging-hosts etc/chromium/native-messaging-hosts \
		usr/lib/mozilla/native-messaging-hosts usr/lib64/mozilla/native-messaging-hosts; do
		[[ -d ${path} ]] || continue
		insinto "/${path%/*}"
		doins -r "${path}"
	done
	systemd_douserunit usr/lib/systemd/user/*
	dodoc usr/share/doc/keybase/*

	# Match upstream's sandbox and multi-user KBFS redirector modes.
	fowners root:root /opt/keybase/chrome-sandbox /usr/bin/keybase-redirector
	fperms 4755 /opt/keybase/chrome-sandbox /usr/bin/keybase-redirector
	keepdir /keybase
}

pkg_postinst() {
	xdg_pkg_postinst
	elog "Start or restart Keybase as your desktop user: run_keybase"
	elog "To start without the encrypted filesystem: run_keybase -f"
	elog "The bundled Chromium sandbox and KBFS redirector are setuid root, as upstream."
	elog "Portage manages updates; Debian package-maintainer scripts are not installed."
}
