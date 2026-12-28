# Copyright 2024-2026 Gentoo Authors
# Distributed under the terms of the GNU General Public License v2

# Dart's upstream DEPS graph is converted to explicit Gentoo sources by
# scripts/generate_dart_ebuild.py. Do not edit the generated block manually.

EAPI=8

PYTHON_COMPAT=( python3_{12..15} )
inherit multiprocessing python-any-r1

DESCRIPTION="The Dart SDK, including the VM, compilers, and core libraries"
HOMEPAGE="https://dart.dev/ https://github.com/dart-lang/sdk"

# BEGIN GENERATED DART DEPS
BINARYEN_REV="1c0c9f3836e858e01c4f94ac2e5a936d16a6ba1d"
BORINGSSL_REV="c7eb007fd10627f1abb41a3e368b85e24cd20af9"
CORE_REV="08e4022160c465780690c43ffdbce60812975d2c"
DARTDOC_REV="2a040a8fcf79b0844f7bc83254d69701122dd4f9"
DART_STYLE_REV="5a9534fad9ff2faba89596a70323d2b1f1bcf163"
DEVTOOLS_SHARED_REV="85f945ac99379d64d4df6f67d9b011e4cc418e7e"
ECOSYSTEM_REV="16dca7ae5d3ff896a4db47e1ed6cd50f7ebbf115"
HTTP_REV="d8e8e9cd1ae6ed0f0339cfa0f47f92e837a786f5"
I18N_REV="1f5ea2fb2381bdf7bab054a43c0d69771f104561"
ICU_REV="d578f2e8b7bd5938e21cfb6bf15c079e0aa5b738"
LEAK_TRACKER_REV="f5620600a5ce1c44f65ddaa02001e200b096e14c"
NATIVE_REV="27f767827be80615378e3c0b2d936ac8b4cefaa8"
PERFETTO_REV="13ce0c9e13b0940d2476cd0cff2301708a9a2e2b"
PROTOBUF_REV="a73edc98c98fb25152aa3f12c1b9db91594c1369"
PUB_REV="3e19f7343164958c7279f460bc3dc2c04cce9c5a"
SHELF_REV="ec6c15dcad7bedbde00d6c356bded07608834bd6"
SYNC_HTTP_REV="6666fff944221891182e1f80bf56569338164d72"
TAR_REV="13479f7c2a18f499e840ad470cfcca8c579f6909"
TEST_REV="4f92d530daf7e1c9e8a9acf518304a41408dbdc4"
TOOLS_REV="d87eaf7946e7939592c876ea6fb2fa1d72929efe"
VECTOR_MATH_REV="cf3b5db7340d317dd3489e5a35434b408020a852"
WEB_REV="ec71a4c303acb4dc15f2cf4ec2579802395653d7"
WEBDRIVER_REV="8e5c611ea242efdc9f597a8a37c38a9c586120ee"
WEBKIT_PROTOCOL_REV="762115a971d1968bc940454ad1e88d506d8c5640"
ZLIB_REV="3008c4b3a06bd65392c31db8846000a21e3d03c5"

ICU_GIT="https://github.com/chromium-full-mirror/chromium_deps_icu"
WEBKIT_GIT="https://github.com/google/webkit_inspection_protocol.dart"
ZLIB_GIT="https://github.com/gsource-mirror/chromium-src-third_party-zlib"

DEVTOOLS_SHARED_SRC="devtools-${DEVTOOLS_SHARED_REV}/packages/devtools_shared"
WEBKIT_SRC="webkit_inspection_protocol.dart-${WEBKIT_PROTOCOL_REV}"

DART_DEPENDENCY_TREES=(
	"binaryen-${BINARYEN_REV}|third_party/binaryen/src"
	"boringssl-${BORINGSSL_REV}|third_party/boringssl/src"
	"core-${CORE_REV}|third_party/pkg/core"
	"dartdoc-${DARTDOC_REV}|third_party/pkg/dartdoc"
	"dart_style-${DART_STYLE_REV}|third_party/pkg/dart_style"
	"${DEVTOOLS_SHARED_SRC}|third_party/devtools/devtools_shared"
	"ecosystem-${ECOSYSTEM_REV}|third_party/pkg/ecosystem"
	"http-${HTTP_REV}|third_party/pkg/http"
	"i18n-${I18N_REV}|third_party/pkg/i18n"
	"chromium_deps_icu-${ICU_REV}|third_party/icu"
	"leak_tracker-${LEAK_TRACKER_REV}|third_party/pkg/leak_tracker"
	"native-${NATIVE_REV}|third_party/pkg/native"
	"perfetto-${PERFETTO_REV}|third_party/perfetto/src"
	"protobuf.dart-${PROTOBUF_REV}|third_party/pkg/protobuf"
	"pub-${PUB_REV}|third_party/pkg/pub"
	"shelf-${SHELF_REV}|third_party/pkg/shelf"
	"sync_http.dart-${SYNC_HTTP_REV}|third_party/pkg/sync_http"
	"tar-${TAR_REV}|third_party/pkg/tar"
	"test-${TEST_REV}|third_party/pkg/test"
	"tools-${TOOLS_REV}|third_party/pkg/tools"
	"vector_math.dart-${VECTOR_MATH_REV}|third_party/pkg/vector_math"
	"web-${WEB_REV}|third_party/pkg/web"
	"webdriver.dart-${WEBDRIVER_REV}|third_party/pkg/webdriver"
	"${WEBKIT_SRC}|third_party/pkg/webkit_inspection_protocol"
	"chromium-src-third_party-zlib-${ZLIB_REV}|third_party/zlib"
)

SRC_URI="
	https://github.com/dart-lang/sdk/archive/refs/tags/${PV}.tar.gz
		-> ${P}.tar.gz
	https://github.com/WebAssembly/binaryen/archive/${BINARYEN_REV}.tar.gz
		-> dart-dep-binaryen-1c0c9f38.tar.gz
	https://github.com/google/boringssl/archive/${BORINGSSL_REV}.tar.gz
		-> dart-dep-boringssl-c7eb007f.tar.gz
	https://github.com/dart-lang/core/archive/${CORE_REV}.tar.gz
		-> dart-dep-core-08e40221.tar.gz
	https://github.com/dart-lang/dartdoc/archive/${DARTDOC_REV}.tar.gz
		-> dart-dep-dartdoc-2a040a8f.tar.gz
	https://github.com/dart-lang/dart_style/archive/${DART_STYLE_REV}.tar.gz
		-> dart-dep-dart-style-5a9534fa.tar.gz
	https://github.com/flutter/devtools/archive/${DEVTOOLS_SHARED_REV}.tar.gz
		-> dart-dep-devtools-shared-85f945ac.tar.gz
	https://github.com/dart-lang/ecosystem/archive/${ECOSYSTEM_REV}.tar.gz
		-> dart-dep-ecosystem-16dca7ae.tar.gz
	https://github.com/dart-lang/http/archive/${HTTP_REV}.tar.gz
		-> dart-dep-http-d8e8e9cd.tar.gz
	https://github.com/dart-lang/i18n/archive/${I18N_REV}.tar.gz
		-> dart-dep-i18n-1f5ea2fb.tar.gz
	${ICU_GIT}/archive/${ICU_REV}.tar.gz
		-> dart-dep-chromium-icu-d578f2e8.tar.gz
	https://github.com/dart-lang/leak_tracker/archive/${LEAK_TRACKER_REV}.tar.gz
		-> dart-dep-leak-tracker-f5620600.tar.gz
	https://github.com/dart-lang/native/archive/${NATIVE_REV}.tar.gz
		-> dart-dep-native-27f76782.tar.gz
	https://github.com/google/perfetto/archive/${PERFETTO_REV}.tar.gz
		-> dart-dep-perfetto-13ce0c9e.tar.gz
	https://github.com/google/protobuf.dart/archive/${PROTOBUF_REV}.tar.gz
		-> dart-dep-protobuf-a73edc98.tar.gz
	https://github.com/dart-lang/pub/archive/${PUB_REV}.tar.gz
		-> dart-dep-pub-3e19f734.tar.gz
	https://github.com/dart-lang/shelf/archive/${SHELF_REV}.tar.gz
		-> dart-dep-shelf-ec6c15dc.tar.gz
	https://github.com/google/sync_http.dart/archive/${SYNC_HTTP_REV}.tar.gz
		-> dart-dep-sync-http-6666fff9.tar.gz
	https://github.com/simolus3/tar/archive/${TAR_REV}.tar.gz
		-> dart-dep-tar-13479f7c.tar.gz
	https://github.com/dart-lang/test/archive/${TEST_REV}.tar.gz
		-> dart-dep-test-4f92d530.tar.gz
	https://github.com/dart-lang/tools/archive/${TOOLS_REV}.tar.gz
		-> dart-dep-tools-d87eaf79.tar.gz
	https://github.com/google/vector_math.dart/archive/${VECTOR_MATH_REV}.tar.gz
		-> dart-dep-vector-math-cf3b5db7.tar.gz
	https://github.com/dart-lang/web/archive/${WEB_REV}.tar.gz
		-> dart-dep-web-ec71a4c3.tar.gz
	https://github.com/google/webdriver.dart/archive/${WEBDRIVER_REV}.tar.gz
		-> dart-dep-webdriver-8e5c611e.tar.gz
	${WEBKIT_GIT}/archive/${WEBKIT_PROTOCOL_REV}.tar.gz
		-> dart-dep-webkit-protocol-762115a9.tar.gz
	${ZLIB_GIT}/archive/${ZLIB_REV}.tar.gz
		-> dart-dep-zlib-3008c4b3.tar.gz
"
# END GENERATED DART DEPS

# The SDK output includes Dart/double-conversion, Binaryen/LLVM/FP16,
# BoringSSL, ICU, Perfetto, RequireJS, and zlib.
LICENSE="Apache-2.0 Apache-2.0-with-LLVM-exceptions BSD MIT Unicode-3.0 ZLIB"
SLOT="0"
RESTRICT+=" mirror"
KEYWORDS="~amd64"

RDEPEND="!dev-lang/dart-bin"
BDEPEND="${PYTHON_DEPS}
	dev-build/gn
	dev-build/ninja
	dev-vcs/git
	sys-devel/gcc[cxx]
	=dev-lang/dart-bootstrap-bin-3.14.0_alpha226-r0:3.14
"

PATCHES=(
	"${FILESDIR}/dart-gentoo-gcc-prefixes-r1.patch"
	"${FILESDIR}/dart-no-prebuilt-devtools-r2.patch"
	"${FILESDIR}/dart-binaryen-assert-unused-r1.patch"
)

src_unpack() {
	default

	mv "sdk-${PV}" "${S}" || die

	local dependency source destination
	for dependency in "${DART_DEPENDENCY_TREES[@]}"; do
		IFS='|' read -r source destination <<< "${dependency}"
		mkdir -p "${S}/${destination%/*}" || die
		mv "${source}" "${S}/${destination}" || die
	done
}

src_prepare() {
	default
	python_setup

	# These files are normally created by gclient hooks.  Generate them with
	# the declared bootstrap compiler, forcing pub to resolve local DEPS only.
	mkdir -p build/config buildtools/ninja || die
	printf '%s\n' \
		'declare_args() {' \
		'  build_devtools_from_source = false' \
		'}' \
		> build/config/gclient_args.gni || die
	ln -s "/opt/dart-bootstrap-3.14.0-226.0.dev" \
		tools/sdks/dart-sdk || die
	_PUB_TEST_SDK_VERSION=${PV} tools/sdks/dart-sdk/bin/dart \
		pub get --offline || die
	"${EPYTHON}" tools/generate_sdk_version_file.py || die

	ln -s "${BROOT}/usr/bin/gn" buildtools/gn || die
	ln -s "${BROOT}/usr/bin/ninja" buildtools/ninja/ninja || die
}

src_compile() {
	# --no-clang selects the native system toolchain and, consequently, no
	# downloaded Dart sysroot.  This package intentionally supports native
	# amd64 builds only.
	./tools/build.py \
		--arch x64 \
		--mode release \
		--no-clang \
		--no-git-version \
		--no-verify-sdk-hash \
		--toolchain-prefix "x64=${CHOST}-" \
		-j "$(makeopts_jobs)" \
		create_sdk || die
}

src_install() {
	dodir /opt/dart-sdk
	cp -a out/ReleaseX64/dart-sdk/. "${ED}/opt/dart-sdk/" || die
	dosym ../dart-sdk/bin/dart /opt/bin/dart
}
