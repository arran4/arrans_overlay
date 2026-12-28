# Copyright 2023-2024 Gentoo Authors
# Distributed under the terms of the GNU General Public License v2

# Generated via:
# .github/workflows/dev-lang-dart-bin-update.yaml
EAPI=8

DESCRIPTION="The Dart SDK, including the VM, dart2js, core libraries, and more"
HOMEPAGE="https://dart.dev/"

U="storage.googleapis.com/dart-archive/channels/stable/release/${PV}/sdk"
SRC_URI="
	amd64? ( https://${U}/dartsdk-linux-x64-release.zip -> ${P}.amd64.zip )
	arm? ( https://${U}/dartsdk-linux-arm-release.zip -> ${P}.arm.zip )
	arm64? ( https://${U}/dartsdk-linux-arm64-release.zip -> ${P}.arm64.zip )
	riscv? ( https://${U}/dartsdk-linux-riscv64-release.zip -> ${P}.riscv.zip )
"

# The SDK bundles Binaryen/LLVM/FP16, BoringSSL, ICU, Perfetto, RequireJS,
# double-conversion, and zlib in addition to Dart itself.
LICENSE="Apache-2.0 Apache-2.0-with-LLVM-exceptions BSD MIT Unicode-3.0 ZLIB"
SLOT="0"
RESTRICT+=" mirror"
KEYWORDS="~amd64 ~arm ~arm64 ~riscv"

RDEPEND="!dev-lang/dart"
BDEPEND="app-arch/unzip"

S="${WORKDIR}/dart-sdk"

src_install() {
	local executable executable_list="${T}/dart-sdk-executables"

	# doins preserves SDK symlinks, but installs regular files as 0644.
	# Restore launchers and nested native tools without marking SDK data executable.
	find "${S}" -type f -perm /111 -print0 > "${executable_list}" || die
	insinto /opt
	doins -r "${S}"
	while IFS= read -r -d "" executable; do
		fperms 0755 "/opt/dart-sdk/${executable#"${S}/"}"
	done < "${executable_list}"

	dosym "../dart-sdk/bin/dart" "/opt/bin/dart"
}
