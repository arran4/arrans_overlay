# Copyright 2024-2026 Gentoo Authors
# Distributed under the terms of the GNU General Public License v2

# Flutter Engine's upstream DEPS graph is converted to explicit Gentoo sources
# by scripts/generate_flutter_engine_ebuild.py. Do not edit the generated block.

EAPI=8

PYTHON_COMPAT=( python3_{12..15} )
inherit multiprocessing ninja-utils python-any-r1 toolchain-funcs

DESCRIPTION="The runtime engine for Flutter applications"
HOMEPAGE="https://flutter.dev/ https://github.com/flutter/flutter"

FLUTTER_ENGINE_REV="9cd60c2018612c4602571f959abc20236181c996"

# BEGIN GENERATED FLUTTER ENGINE DEPS
ABSEIL_CPP_REV="ff6e8ce3e932c16cebd1611c8fc42c45080a0e55"
BORINGSSL_REV="c7eb007fd10627f1abb41a3e368b85e24cd20af9"
BROTLI_REV="db24a98aed38a16de78cc05ca15cdd8dc2a0d92d"
DARTDOC_REV="2a040a8fcf79b0844f7bc83254d69701122dd4f9"
DART_BINARYEN_REV="1c0c9f3836e858e01c4f94ac2e5a936d16a6ba1d"
DART_CORE_REV="08e4022160c465780690c43ffdbce60812975d2c"
DART_ECOSYSTEM_REV="16dca7ae5d3ff896a4db47e1ed6cd50f7ebbf115"
DART_HTTP_REV="d8e8e9cd1ae6ed0f0339cfa0f47f92e837a786f5"
DART_I18N_REV="1f5ea2fb2381bdf7bab054a43c0d69771f104561"
DART_LEAK_TRACKER_REV="f5620600a5ce1c44f65ddaa02001e200b096e14c"
DART_NATIVE_REV="27f767827be80615378e3c0b2d936ac8b4cefaa8"
DART_PERFETTO_REV="13ce0c9e13b0940d2476cd0cff2301708a9a2e2b"
DART_PROTOBUF_REV="a73edc98c98fb25152aa3f12c1b9db91594c1369"
DART_PUB_REV="eca8f8ada939be70f0be3189db31e421dd0be7fd"
DART_SHELF_REV="e5c8dc663bf1325ad8f997c4a2387923d37a90d9"
DART_STYLE_REV="5a9534fad9ff2faba89596a70323d2b1f1bcf163"
DART_SYNC_HTTP_REV="6666fff944221891182e1f80bf56569338164d72"
DART_TAR_REV="13479f7c2a18f499e840ad470cfcca8c579f6909"
DART_TEST_REV="4f92d530daf7e1c9e8a9acf518304a41408dbdc4"
DART_TOOLS_REV="d87eaf7946e7939592c876ea6fb2fa1d72929efe"
DART_VECTOR_MATH_REV="cf3b5db7340d317dd3489e5a35434b408020a852"
DART_WEB_REV="ec71a4c303acb4dc15f2cf4ec2579802395653d7"
DART_WEBDRIVER_REV="8e5c611ea242efdc9f597a8a37c38a9c586120ee"
DART_WEBKIT_PROTOCOL_REV="762115a971d1968bc940454ad1e88d506d8c5640"
DEVTOOLS_SHARED_REV="85f945ac99379d64d4df6f67d9b011e4cc418e7e"
EXPAT_REV="8e49998f003d693213b538ef765814c7d21abada"
FLATBUFFERS_REV="067bfdbde9b10c1beb5d6b02d67ae9db8b96f736"
HARFBUZZ_REV="49844c32a7a3f6be371355a1213c952a3f4a44e7"
ICU_REV="5aa526207171ecadf31597f0980a7b7ad8872f33"
INJA_REV="88bd6112575a80d004e551c98cf956f88ff4d445"
JSON_REV="17d9eacd248f58b73f4d1be518ef649fe2295642"
LIBWEBP_REV="ca332209cb5567c9b249c86788cb2dbf8847e760"
RE2_REV="c84a140c93352cdabbfb547c531be34515b12228"
SDK_REV="d3a238dfe09ec01d7a421364e6bca21e8d677ad3"
SHADERC_REV="0c40fcc31d5cf56fba33bff0b1d469c344139cd8"
SHADERC_PATCH_REV="70b1130380fcbf1d1e9719ee78ba7202a5161424"
SKIA_REV="0e5d8d1be81b22f5529a41cf4810dd89b63527ba"
SPIRV_CROSS_REV="b8fcf307f1f347089e3c46eb4451d27f32ebc8d3"
SPIRV_HEADERS_REV="c63848ecf2200425511319fd8bf2c17b751e501e"
SPIRV_TOOLS_REV="58fe144fdc8847b303be51d4f8fcc9e7da17056e"
SWIFTSHADER_REV="a7c547b55474c3d8bde53711eae24ae0e28bbc0a"
SWIFTSHADER_PATCH_REV="1be9f83618f8ba258431c0c13d7a083eb193df11"
VK_GLSLANG_REV="ce138e2c2d6992b31ff4cd2e955904637785a881"
VK_GLSLANG_PATCH_REV="fdbdca9263a4c09dbfb4a51c76e3e9d9f52bc504"
VULKANTOOLS_REV="be9744eb74f522c6829c5e8d842cc29dce8259bd"
VULKAN_HEADERS_REV="0307c70bfbf0646d56a604384b2a91525cefea15"
VULKAN_LOADER_REV="ddaf5c7c2302b07ef2385727c9a54b073ebb563e"
VULKAN_MEMORY_ALLOCATOR_REV="c788c52156f3ef7bc7ab769cb03c110a53ac8fcb"
VULKAN_TOOLS_REV="b7ae55b37cda76d16368c302f37cb0c7ea2f8409"
VULKAN_UTILITY_LIBRARIES_REV="8183a0b86632bf1107553eab1e69d7b85d455477"
VULKAN_VALIDATIONLAYERS_REV="9a47aeb53821f5fe54b715fa9fc9d74b66077c46"
WUFFS_REV="600cd96cf47788ee3a74b40a6028b035c9fd6a61"
ZLIB_REV="7eda07b1e067ef3fd7eea0419c88b5af45c9a776"

CHROMIUM_MIRROR="https://github.com/chromium-full-mirror"
ABSEIL_GIT="${CHROMIUM_MIRROR}/chromium_src_third_party_abseil-cpp"
BINARYEN_GIT="https://github.com/WebAssembly/binaryen"
DEVTOOLS_GIT="https://github.com/flutter/devtools"
ECOSYSTEM_GIT="https://github.com/dart-lang/ecosystem"
FLUTTER_GLSLANG_GIT="https://flutter.googlesource.com/third_party/glslang"
ICU_GIT="${CHROMIUM_MIRROR}/chromium_deps_icu"
KH_GLSLANG_GIT="https://github.com/KhronosGroup/glslang"
KH_SPIRV_CROSS_GIT="https://github.com/KhronosGroup/SPIRV-Cross"
KH_SPIRV_HEADERS_GIT="https://github.com/KhronosGroup/SPIRV-Headers"
KH_SPIRV_TOOLS_GIT="https://github.com/KhronosGroup/SPIRV-Tools"
KH_VK_HEADERS_GIT="https://github.com/KhronosGroup/Vulkan-Headers"
KH_VK_LAYERS_GIT="https://github.com/KhronosGroup/Vulkan-ValidationLayers"
KH_VK_LOADER_GIT="https://github.com/KhronosGroup/Vulkan-Loader"
KH_VK_TOOLS_GIT="https://github.com/KhronosGroup/Vulkan-Tools"
KH_VK_UTIL_GIT="https://github.com/KhronosGroup/Vulkan-Utility-Libraries"
LEAK_TRACKER_GIT="https://github.com/dart-lang/leak_tracker"
LUNARG_VK_TOOLS_GIT="https://github.com/LunarG/VulkanTools"
PROTOBUF_GIT="https://github.com/google/protobuf.dart"
SHADERC_GIT="https://flutter.googlesource.com/third_party/shaderc"
SWIFTSHADER_GIT="https://flutter.googlesource.com/third_party/swiftshader"
SYNC_HTTP_GIT="https://github.com/google/sync_http.dart"
VECTOR_MATH_GIT="https://github.com/google/vector_math.dart"
VK_VMA_GIT="https://github.com/GPUOpen-LibrariesAndSDKs/VulkanMemoryAllocator"
WEBDRIVER_GIT="https://github.com/google/webdriver.dart"
WEBKIT_GIT="https://github.com/google/webkit_inspection_protocol.dart"
WUFFS_GIT="https://github.com/google/wuffs-mirror-release-c"
ZLIB_GIT="https://github.com/gsource-mirror/chromium-src-third_party-zlib"

DART_PKG_DIR="flutter/third_party/dart/third_party/pkg"
DART_TP_DIR="flutter/third_party/dart/third_party"
VK_DEPS_DIR="flutter/third_party/vulkan-deps"

ABSEIL_CPP_SRC="chromium_src_third_party_abseil-cpp-${ABSEIL_CPP_REV}"
DART_WEBKIT_SRC="webkit_inspection_protocol.dart-${DART_WEBKIT_PROTOCOL_REV}"
DEVTOOLS_SHARED_SRC="devtools-${DEVTOOLS_SHARED_REV}/packages/devtools_shared"
VK_UTIL_SRC="Vulkan-Utility-Libraries-${VULKAN_UTILITY_LIBRARIES_REV}"
VK_VALIDATION_SRC="Vulkan-ValidationLayers-${VULKAN_VALIDATIONLAYERS_REV}"
VK_VMA_SRC="VulkanMemoryAllocator-${VULKAN_MEMORY_ALLOCATOR_REV}"

FLUTTER_ENGINE_DEPENDENCY_TREES=(
	"${ABSEIL_CPP_SRC}|third_party/abseil-cpp"
	"brotli-${BROTLI_REV}|flutter/third_party/brotli"
	"sdk-${SDK_REV}|flutter/third_party/dart"
	"libexpat-${EXPAT_REV}|flutter/third_party/expat"
	"flatbuffers-${FLATBUFFERS_REV}|flutter/third_party/flatbuffers"
	"harfbuzz-${HARFBUZZ_REV}|flutter/third_party/harfbuzz"
	"chromium_deps_icu-${ICU_REV}|flutter/third_party/icu"
	"inja-${INJA_REV}|flutter/third_party/inja"
	"json-${JSON_REV}|flutter/third_party/json"
	"libwebp-${LIBWEBP_REV}|flutter/third_party/libwebp"
	"re2-${RE2_REV}|flutter/third_party/re2"
	"shaderc-${SHADERC_REV}|flutter/third_party/shaderc"
	"skia-${SKIA_REV}|flutter/third_party/skia"
	"swiftshader-${SWIFTSHADER_REV}|flutter/third_party/swiftshader"
	"${VK_VMA_SRC}|flutter/third_party/vulkan_memory_allocator"
	"wuffs-mirror-release-c-${WUFFS_REV}|flutter/third_party/wuffs"
	"chromium-src-third_party-zlib-${ZLIB_REV}|flutter/third_party/zlib"
	"boringssl-${BORINGSSL_REV}|flutter/third_party/boringssl/src"
	"glslang-${VK_GLSLANG_REV}|${VK_DEPS_DIR}/glslang/src"
	"VulkanTools-${VULKANTOOLS_REV}|${VK_DEPS_DIR}/lunarg-vulkantools/src"
	"SPIRV-Cross-${SPIRV_CROSS_REV}|${VK_DEPS_DIR}/spirv-cross/src"
	"SPIRV-Headers-${SPIRV_HEADERS_REV}|${VK_DEPS_DIR}/spirv-headers/src"
	"SPIRV-Tools-${SPIRV_TOOLS_REV}|${VK_DEPS_DIR}/spirv-tools/src"
	"Vulkan-Headers-${VULKAN_HEADERS_REV}|${VK_DEPS_DIR}/vulkan-headers/src"
	"Vulkan-Loader-${VULKAN_LOADER_REV}|${VK_DEPS_DIR}/vulkan-loader/src"
	"Vulkan-Tools-${VULKAN_TOOLS_REV}|${VK_DEPS_DIR}/vulkan-tools/src"
	"${VK_UTIL_SRC}|${VK_DEPS_DIR}/vulkan-utility-libraries/src"
	"${VK_VALIDATION_SRC}|${VK_DEPS_DIR}/vulkan-validation-layers/src"
	"binaryen-${DART_BINARYEN_REV}|${DART_TP_DIR}/binaryen/src"
	"${DEVTOOLS_SHARED_SRC}|${DART_TP_DIR}/devtools/devtools_shared"
	"perfetto-${DART_PERFETTO_REV}|${DART_TP_DIR}/perfetto/src"
	"core-${DART_CORE_REV}|${DART_PKG_DIR}/core"
	"dart_style-${DART_STYLE_REV}|${DART_PKG_DIR}/dart_style"
	"dartdoc-${DARTDOC_REV}|${DART_PKG_DIR}/dartdoc"
	"ecosystem-${DART_ECOSYSTEM_REV}|${DART_PKG_DIR}/ecosystem"
	"http-${DART_HTTP_REV}|${DART_PKG_DIR}/http"
	"i18n-${DART_I18N_REV}|${DART_PKG_DIR}/i18n"
	"leak_tracker-${DART_LEAK_TRACKER_REV}|${DART_PKG_DIR}/leak_tracker"
	"native-${DART_NATIVE_REV}|${DART_PKG_DIR}/native"
	"protobuf.dart-${DART_PROTOBUF_REV}|${DART_PKG_DIR}/protobuf"
	"pub-${DART_PUB_REV}|${DART_PKG_DIR}/pub"
	"shelf-${DART_SHELF_REV}|${DART_PKG_DIR}/shelf"
	"sync_http.dart-${DART_SYNC_HTTP_REV}|${DART_PKG_DIR}/sync_http"
	"tar-${DART_TAR_REV}|${DART_PKG_DIR}/tar"
	"test-${DART_TEST_REV}|${DART_PKG_DIR}/test"
	"tools-${DART_TOOLS_REV}|${DART_PKG_DIR}/tools"
	"vector_math.dart-${DART_VECTOR_MATH_REV}|${DART_PKG_DIR}/vector_math"
	"web-${DART_WEB_REV}|${DART_PKG_DIR}/web"
	"webdriver.dart-${DART_WEBDRIVER_REV}|${DART_PKG_DIR}/webdriver"
	"${DART_WEBKIT_SRC}|${DART_PKG_DIR}/webkit_inspection_protocol"
)

SRC_URI="
	https://github.com/flutter/flutter/archive/${FLUTTER_ENGINE_REV}.tar.gz
		-> ${P}.tar.gz
	${ABSEIL_GIT}/archive/${ABSEIL_CPP_REV}.tar.gz
		-> flutter-dep-chromium-abseil-cpp-ff6e8ce3.tar.gz
	https://github.com/google/boringssl/archive/${BORINGSSL_REV}.tar.gz
		-> dart-dep-boringssl-c7eb007f.tar.gz
	https://github.com/google/brotli/archive/${BROTLI_REV}.tar.gz
		-> flutter-dep-brotli-db24a98a.tar.gz
	https://github.com/dart-lang/dartdoc/archive/${DARTDOC_REV}.tar.gz
		-> flutter-dep-dartdoc-2a040a8f.tar.gz
	${BINARYEN_GIT}/archive/${DART_BINARYEN_REV}.tar.gz
		-> dart-dep-dart-binaryen-1c0c9f38.tar.gz
	https://github.com/dart-lang/core/archive/${DART_CORE_REV}.tar.gz
		-> dart-dep-dart-core-08e40221.tar.gz
	${ECOSYSTEM_GIT}/archive/${DART_ECOSYSTEM_REV}.tar.gz
		-> dart-dep-dart-ecosystem-16dca7ae.tar.gz
	https://github.com/dart-lang/http/archive/${DART_HTTP_REV}.tar.gz
		-> dart-dep-dart-http-d8e8e9cd.tar.gz
	https://github.com/dart-lang/i18n/archive/${DART_I18N_REV}.tar.gz
		-> dart-dep-dart-i18n-1f5ea2fb.tar.gz
	${LEAK_TRACKER_GIT}/archive/${DART_LEAK_TRACKER_REV}.tar.gz
		-> dart-dep-dart-leak-tracker-f5620600.tar.gz
	https://github.com/dart-lang/native/archive/${DART_NATIVE_REV}.tar.gz
		-> dart-dep-dart-native-27f76782.tar.gz
	https://github.com/google/perfetto/archive/${DART_PERFETTO_REV}.tar.gz
		-> dart-dep-dart-perfetto-13ce0c9e.tar.gz
	${PROTOBUF_GIT}/archive/${DART_PROTOBUF_REV}.tar.gz
		-> dart-dep-dart-protobuf-a73edc98.tar.gz
	https://github.com/dart-lang/pub/archive/${DART_PUB_REV}.tar.gz
		-> dart-dep-dart-pub-eca8f8ad.tar.gz
	https://github.com/dart-lang/shelf/archive/${DART_SHELF_REV}.tar.gz
		-> dart-dep-dart-shelf-e5c8dc66.tar.gz
	https://github.com/dart-lang/dart_style/archive/${DART_STYLE_REV}.tar.gz
		-> dart-dep-dart-style-5a9534fa.tar.gz
	${SYNC_HTTP_GIT}/archive/${DART_SYNC_HTTP_REV}.tar.gz
		-> dart-dep-dart-sync-http-6666fff9.tar.gz
	https://github.com/simolus3/tar/archive/${DART_TAR_REV}.tar.gz
		-> dart-dep-dart-tar-13479f7c.tar.gz
	https://github.com/dart-lang/test/archive/${DART_TEST_REV}.tar.gz
		-> dart-dep-dart-test-4f92d530.tar.gz
	https://github.com/dart-lang/tools/archive/${DART_TOOLS_REV}.tar.gz
		-> dart-dep-dart-tools-d87eaf79.tar.gz
	${VECTOR_MATH_GIT}/archive/${DART_VECTOR_MATH_REV}.tar.gz
		-> dart-dep-dart-vector-math-cf3b5db7.tar.gz
	https://github.com/dart-lang/web/archive/${DART_WEB_REV}.tar.gz
		-> dart-dep-dart-web-ec71a4c3.tar.gz
	${WEBDRIVER_GIT}/archive/${DART_WEBDRIVER_REV}.tar.gz
		-> dart-dep-dart-webdriver-8e5c611e.tar.gz
	${WEBKIT_GIT}/archive/${DART_WEBKIT_PROTOCOL_REV}.tar.gz
		-> dart-dep-dart-webkit-protocol-762115a9.tar.gz
	${DEVTOOLS_GIT}/archive/${DEVTOOLS_SHARED_REV}.tar.gz
		-> dart-dep-devtools-shared-85f945ac.tar.gz
	https://github.com/libexpat/libexpat/archive/${EXPAT_REV}.tar.gz
		-> flutter-dep-expat-8e49998f.tar.gz
	https://github.com/google/flatbuffers/archive/${FLATBUFFERS_REV}.tar.gz
		-> flutter-dep-flatbuffers-067bfdbd.tar.gz
	https://github.com/harfbuzz/harfbuzz/archive/${HARFBUZZ_REV}.tar.gz
		-> flutter-dep-harfbuzz-49844c32.tar.gz
	${ICU_GIT}/archive/${ICU_REV}.tar.gz
		-> dart-dep-chromium-icu-5aa52620.tar.gz
	https://github.com/pantor/inja/archive/${INJA_REV}.tar.gz
		-> flutter-dep-inja-88bd6112.tar.gz
	https://github.com/nlohmann/json/archive/${JSON_REV}.tar.gz
		-> flutter-dep-json-17d9eacd.tar.gz
	https://github.com/webmproject/libwebp/archive/${LIBWEBP_REV}.tar.gz
		-> flutter-dep-libwebp-ca332209.tar.gz
	https://github.com/google/re2/archive/${RE2_REV}.tar.gz
		-> flutter-dep-re2-c84a140c.tar.gz
	https://github.com/dart-lang/sdk/archive/${SDK_REV}.tar.gz
		-> flutter-dep-sdk-d3a238df.tar.gz
	https://github.com/google/shaderc/archive/${SHADERC_REV}.tar.gz
		-> flutter-dep-shaderc-0c40fcc3.tar.gz
	${SHADERC_GIT}/+/${SHADERC_PATCH_REV}%5E%21?format=TEXT
		-> flutter-dep-shaderc-70b11303.patch.b64
	https://github.com/google/skia/archive/${SKIA_REV}.tar.gz
		-> flutter-dep-skia-0e5d8d1b.tar.gz
	${KH_SPIRV_CROSS_GIT}/archive/${SPIRV_CROSS_REV}.tar.gz
		-> flutter-dep-spirv-cross-b8fcf307.tar.gz
	${KH_SPIRV_HEADERS_GIT}/archive/${SPIRV_HEADERS_REV}.tar.gz
		-> flutter-dep-spirv-headers-c63848ec.tar.gz
	${KH_SPIRV_TOOLS_GIT}/archive/${SPIRV_TOOLS_REV}.tar.gz
		-> flutter-dep-spirv-tools-58fe144f.tar.gz
	https://github.com/google/swiftshader/archive/${SWIFTSHADER_REV}.tar.gz
		-> flutter-dep-swiftshader-a7c547b5.tar.gz
	${SWIFTSHADER_GIT}/+/${SWIFTSHADER_PATCH_REV}%5E%21?format=TEXT
		-> flutter-dep-swiftshader-1be9f836.patch.b64
	${KH_GLSLANG_GIT}/archive/${VK_GLSLANG_REV}.tar.gz
		-> flutter-dep-vk-glslang-ce138e2c.tar.gz
	${FLUTTER_GLSLANG_GIT}/+/${VK_GLSLANG_PATCH_REV}%5E%21?format=TEXT
		-> flutter-dep-vk-glslang-fdbdca92.patch.b64
	${LUNARG_VK_TOOLS_GIT}/archive/${VULKANTOOLS_REV}.tar.gz
		-> flutter-dep-vulkantools-be9744eb.tar.gz
	${KH_VK_HEADERS_GIT}/archive/${VULKAN_HEADERS_REV}.tar.gz
		-> flutter-dep-vulkan-headers-0307c70b.tar.gz
	${KH_VK_LOADER_GIT}/archive/${VULKAN_LOADER_REV}.tar.gz
		-> flutter-dep-vulkan-loader-ddaf5c7c.tar.gz
	${VK_VMA_GIT}/archive/${VULKAN_MEMORY_ALLOCATOR_REV}.tar.gz
		-> flutter-dep-vulkan-memory-allocator-c788c521.tar.gz
	${KH_VK_TOOLS_GIT}/archive/${VULKAN_TOOLS_REV}.tar.gz
		-> flutter-dep-vulkan-tools-b7ae55b3.tar.gz
	${KH_VK_UTIL_GIT}/archive/${VULKAN_UTILITY_LIBRARIES_REV}.tar.gz
		-> flutter-dep-vulkan-utility-libraries-8183a0b8.tar.gz
	${KH_VK_LAYERS_GIT}/archive/${VULKAN_VALIDATIONLAYERS_REV}.tar.gz
		-> flutter-dep-vulkan-validationlayers-9a47aeb5.tar.gz
	${WUFFS_GIT}/archive/${WUFFS_REV}.tar.gz
		-> flutter-dep-wuffs-600cd96c.tar.gz
	${ZLIB_GIT}/archive/${ZLIB_REV}.tar.gz
		-> dart-dep-zlib-7eda07b1.tar.gz
"
# END GENERATED FLUTTER ENGINE DEPS

LICENSE="Apache-2.0 BSD FTL GPL-2+ IJG libpng MIT openssl Unicode-DFS-2016 ZLIB"
SLOT="0/${PV}"
RESTRICT+=" mirror"
KEYWORDS="~amd64"
IUSE=""

RDEPEND="
	dev-libs/glib:2
	dev-libs/wayland
	games-util/libtess2
	media-libs/fontconfig
	media-libs/freetype
	media-libs/libglvnd
	media-libs/libjpeg-turbo
	media-libs/libpng
	x11-libs/cairo
	x11-libs/gtk+:3
	x11-libs/libX11
	x11-libs/pango
"
DEPEND="
	${RDEPEND}
	dev-libs/rapidjson
	dev-util/vulkan-headers
	media-libs/vulkan-loader
"
BDEPEND="
	${PYTHON_DEPS}
	dev-build/gn
	dev-vcs/git
	dev-build/ninja
	dev-python/pyyaml
	sys-devel/gcc[cxx]
	>=virtual/dart-3.14.4
	<virtual/dart-3.15.0
"

PATCHES=(
	"${FILESDIR}/flutter-engine-gn-version-fallback-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-climits-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-climits2-r1.patch"
	"${FILESDIR}/flutter-engine-compiler-version-python3-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-cpu-affinity-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-display-list-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-embedder-surface-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-float-conversion-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-impeller-color-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-impeller-compiler-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-impeller-display-list-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-impeller-formats-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-impeller-lifetimebound-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-lib-switches-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-no-werror-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-skia-comments-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-skia-reinitializes-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-skia-unused-createproc-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-string-conversion-r1.patch"
	"${FILESDIR}/flutter-engine-gcc-vulkan-memory-r1.patch"
	"${FILESDIR}/flutter-engine-pango-context-autoptr-r1.patch"
	"${FILESDIR}/flutter-engine-gtk-wayland-r2.patch"
	"${FILESDIR}/flutter-engine-skia-skcms-cxx-r1.patch"
	"${FILESDIR}/flutter-engine-system-gcc-prefix-r1.patch"
	"${FILESDIR}/flutter-engine-system-libraries-r1.patch"
	"${FILESDIR}/flutter-engine-txt-font-collection-gtest-r1.patch"
)

FLUTTER_ENGINE_DIR="/usr/lib/flutter-engine/${PV}"
FLUTTER_ENGINE_ARCH_DIR="${FLUTTER_ENGINE_DIR}/linux-x64"

S="${WORKDIR}/flutter-${FLUTTER_ENGINE_REV}/engine/src"

src_unpack() {
	# Gitiles patch files are decoded in src_prepare, not unpacked.
	local archive
	for archive in ${A}; do
		case ${archive} in
			*.patch.b64) continue ;;
		esac
		unpack "${archive}" || die
	done

	for dep in "${FLUTTER_ENGINE_DEPENDENCY_TREES[@]}"; do
		local src="${WORKDIR}/${dep%%|*}"
		local dest="${S}/${dep##*|}"
		mkdir -p "$(dirname "${dest}")" || die
		mv "${src}" "${dest}" || die
	done
}

src_prepare() {
	# Apply deterministic Gitiles fork commits onto GitHub bases.
	local p
	p="flutter-dep-shaderc-${SHADERC_PATCH_REV:0:8}.patch.b64"
	base64 -d "${DISTDIR}/${p}" > "${T}/shaderc.patch" || die
	pushd flutter/third_party/shaderc >/dev/null || die
	git apply "${T}/shaderc.patch" || die
	popd >/dev/null || die
	p="flutter-dep-swiftshader-${SWIFTSHADER_PATCH_REV:0:8}.patch.b64"
	base64 -d "${DISTDIR}/${p}" > "${T}/swiftshader.patch" || die
	pushd flutter/third_party/swiftshader >/dev/null || die
	git apply "${T}/swiftshader.patch" || die
	popd >/dev/null || die
	p="flutter-dep-vk-glslang-${VK_GLSLANG_PATCH_REV:0:8}.patch.b64"
	base64 -d "${DISTDIR}/${p}" > "${T}/vk-glslang.patch" || die
	pushd "${VK_DEPS_DIR}/glslang/src" >/dev/null || die
	git apply "${T}/vk-glslang.patch" || die
	popd >/dev/null || die

	default

	# Flutter's secondary Skia GN tree, rather than third_party/skia's own
	# BUILD files, defines the targets used by the Engine build.
	if grep -q -- '-std=c11' flutter/skia/modules/skcms/BUILD.gn; then
		die "SkCMS C++ targets still request the C11 language mode"
	fi

	sed -i 's/"vpython3"/"python3"/' .gn || die

	# Build and toolchain helpers expect buildtools to exist.
	mkdir -p flutter/third_party/gn || die
	ln -sf "${BROOT}/usr/bin/gn" flutter/third_party/gn/gn || die

	# Compatibility symlink for unbundled libtess2 header.
	mkdir -p third_party/libtess2/Include || die
	ln -sf "${ESYSROOT}/usr/include/tesselator.h" \
		third_party/libtess2/Include/tesselator.h || die

	# Compatibility symlink for unbundled rapidjson headers.
	mkdir -p third_party/rapidjson/include || die
	ln -sf "${ESYSROOT}/usr/include/rapidjson" \
		third_party/rapidjson/include/rapidjson || die

	# Dart inside Flutter engine requires devtools_from_source disabled
	# and the host Dart SDK linked for offline pub package resolution.
	mkdir -p flutter/third_party/dart/build/config || die
	printf '%s\n' \
		'declare_args() {' \
		'  build_devtools_from_source = false' \
		'}' \
		> flutter/third_party/dart/build/config/gclient_args.gni || die

	local host_dart
	host_dart=$(readlink -f "$(type -P dart)") || die
	local host_dart_sdk
	host_dart_sdk="$(dirname "$(dirname "${host_dart}")")"
	local dart_sdks_dir="flutter/third_party/dart/tools/sdks"
	mkdir -p "${dart_sdks_dir}" || die
	ln -sf "${host_dart_sdk}" "${dart_sdks_dir}/dart-sdk" || die

	pushd flutter/third_party/dart >/dev/null || die
	dart pub get --offline || die
	popd >/dev/null || die

	# Upstream GN rules (e.g. application_snapshot for const_finder) default to
	# //flutter/.dart_tool/package_config.json. Synthesize the root Engine
	# package config by re-rooting the vendored Dart SDK packages and declaring
	# the Engine workspace packages for offline resolution.
	"${EPYTHON:-python3}" \
		"${FILESDIR}/flutter-engine-${PV}-package-config.py" || die
}

src_configure() {
	tc-export AR CC CXX NM RANLIB READELF STRIP
	export FLUTTER_ENGINE_VERSION="${FLUTTER_ENGINE_REV}"
	export FLUTTER_CONTENT_HASH="${FLUTTER_ENGINE_REV}"
	export SKIA_VERSION="${SKIA_REV}"
	export DART_VERSION="${SDK_REV}"

	local gn_common_args=(
		--no-goma
		--no-rbe
		--no-prebuilt-dart
		--no-build-embedder-examples
		--no-default-linux-sysroot
		--no-enable-unittests
		--no-clang
		--gn-args="toolchain_prefix=\"${CHOST}-\""
		--gn-args="target_cc=\"$(tc-getCC)\""
		--gn-args="target_cxx=\"$(tc-getCXX)\""
		--gn-args="target_ar=\"$(tc-getAR)\""
		--gn-args="target_nm=\"$(tc-getNM)\""
		--gn-args="target_readelf=\"$(tc-getREADELF)\""
		--gn-args="target_ld=\"$(tc-getCXX)\""
		--gn-args="target_strip=\"$(tc-getSTRIP)\""
	)

	python3 flutter/tools/gn "${gn_common_args[@]}" \
		--runtime-mode=debug || die "GN configure debug failed"

	python3 flutter/tools/gn "${gn_common_args[@]}" \
		--runtime-mode=profile || die "GN configure profile failed"

	python3 flutter/tools/gn "${gn_common_args[@]}" \
		--runtime-mode=release || die "GN configure release failed"

	# Verify generated toolchain rules invoke real Portage tools and
	# never derive invalid sibling paths such as gcc-bin/.../ar.
	local mode ninja_file tool tool_cmd
	for mode in host_debug host_profile host_release; do
		ninja_file="out/${mode}/toolchain.ninja"
		[[ -f "${ninja_file}" ]] || \
			die "missing generated ${ninja_file}"

		if grep -E 'gcc-bin.*/(ar|nm|readelf|strip)' \
			"${ninja_file}"; then
			die "invalid sibling binutils path in ${ninja_file}"
		fi

		for tool in "$(tc-getCC)" "$(tc-getCXX)" "$(tc-getAR)" \
			"$(tc-getNM)" "$(tc-getREADELF)" "$(tc-getSTRIP)"; do
			tool_cmd=$(type -P "${tool%% *}") || \
				die "cannot resolve toolchain binary: ${tool}"
			[[ -x "${tool_cmd}" ]] || \
				die "tool binary not executable: ${tool_cmd}"
		done
	done
}

src_compile() {
	local debug_targets=(
		flutter/shell/platform/linux:flutter_gtk
		flutter/shell/testing:flutter_tester
		flutter/impeller/compiler:impellerc
		flutter/impeller/tessellator:tessellator_shared
		flutter/lib/snapshot:generate_snapshot_bin
		flutter/tools/font_subset:font_subset
		flutter/build/archives:flutter_patched_sdk
		flutter/sky/packages/sky_engine:sky_engine
	)

	eninja -C out/host_debug "${debug_targets[@]}"
	eninja -C out/host_profile \
		flutter/shell/platform/linux:flutter_gtk \
		flutter/third_party/dart/runtime/bin:gen_snapshot
	eninja -C out/host_release \
		flutter/shell/platform/linux:flutter_gtk \
		flutter/build/archives:flutter_patched_sdk \
		flutter/third_party/dart/runtime/bin:gen_snapshot
}


src_install() {
	local engine_root="${FLUTTER_ENGINE_DIR}"
	local linux_x64="${FLUTTER_ENGINE_ARCH_DIR}"
	local linux_x64_fl="${linux_x64}/flutter_linux"
	local linux_profile="${engine_root}/linux-x64-profile"
	local linux_profile_fl="${linux_profile}/flutter_linux"
	local linux_release="${engine_root}/linux-x64-release"
	local linux_release_fl="${linux_release}/flutter_linux"
	local patched_sdk="${engine_root}/common/flutter_patched_sdk"
	local sdk_product="${patched_sdk}_product"
	local pkg_dir="${engine_root}/pkg"
	local flutter_gpu="${pkg_dir}/flutter_gpu"
	local shader_lib="${linux_x64}/shader_lib"
	local bin_dir="/usr/bin"
	local include_dir="/usr/include/flutter-engine"
	local lib_dir="/usr/$(get_libdir)"
	local system_font_subset="${linux_x64}/font-subset"
	local system_flutter_tester="${linux_x64}/flutter_tester"
	local system_gen_snapshot="${linux_release}/gen_snapshot"
	local system_impellerc="${linux_x64}/impellerc"
	local system_linux_gtk="${linux_release}/libflutter_linux_gtk.so"
	local system_tessellator="${linux_x64}/libtessellator.so"

	# Upstream combines debug host tools with the debug Linux runtime here.
	insinto "${linux_x64}"
	doins out/host_debug/libflutter_linux_gtk.so
	doins out/host_debug/libtessellator.so
	fperms 0755 "${linux_x64}/libflutter_linux_gtk.so"
	fperms 0755 "${linux_x64}/libtessellator.so"

	exeinto "${linux_x64}"
	doexe out/host_debug/gen_snapshot
	doexe out/host_debug/flutter_tester
	doexe out/host_debug/impellerc
	doexe out/host_debug/font-subset

	insinto "${linux_x64}"
	doins out/host_debug/icudtl.dat
	if [[ -f flutter/tools/const_finder/BUILD.gn ]]; then
		doins out/host_debug/gen/const_finder.dart.snapshot
	fi
	doins out/host_debug/gen/flutter/lib/snapshot/isolate_snapshot.bin
	doins out/host_debug/gen/flutter/lib/snapshot/vm_isolate_snapshot.bin

	insinto "${linux_x64_fl}"
	doins out/host_debug/flutter_linux/*.h

	insinto "${shader_lib}"
	doins -r flutter/impeller/compiler/shader_lib/.

	# Profile and release require their own runtime and AOT snapshotter.
	insinto "${linux_profile}"
	doins out/host_profile/libflutter_linux_gtk.so
	fperms 0755 "${linux_profile}/libflutter_linux_gtk.so"

	exeinto "${linux_profile}"
	doexe out/host_profile/gen_snapshot

	# Published headers are mode-independent, so share one copy.
	dosym ../linux-x64/flutter_linux "${linux_profile_fl}"

	# Install linux-x64-release layout
	insinto "${linux_release}"
	doins out/host_release/libflutter_linux_gtk.so
	fperms 0755 "${linux_release}/libflutter_linux_gtk.so"

	exeinto "${linux_release}"
	doexe out/host_release/gen_snapshot

	dosym ../linux-x64/flutter_linux "${linux_release_fl}"

	# Debug/profile share dart.vm.product=false; release needs true.
	insinto "${patched_sdk}"
	doins out/host_debug/flutter_patched_sdk/platform_strong.dill
	doins out/host_debug/flutter_patched_sdk/vm_outline_strong.dill

	insinto "${sdk_product}"
	doins out/host_release/flutter_patched_sdk/platform_strong.dill
	doins out/host_release/flutter_patched_sdk/vm_outline_strong.dill

	insinto "${pkg_dir}"
	doins -r out/host_debug/gen/dart-pkg/sky_engine

	insinto "${flutter_gpu}"
	doins -r flutter/lib/gpu/.

	# Provide conventional system entry points without duplicating payloads.
	dosym -r "${system_gen_snapshot}" "${bin_dir}/gen_snapshot"
	dosym -r "${system_flutter_tester}" "${bin_dir}/flutter_tester"
	dosym -r "${system_impellerc}" "${bin_dir}/impellerc"
	dosym -r "${system_font_subset}" "${bin_dir}/font-subset"
	dosym -r "${system_linux_gtk}" \
		"${lib_dir}/libflutter_linux_gtk.so"
	dosym -r "${system_tessellator}" \
		"${lib_dir}/libtessellator.so"
	dosym -r "${linux_x64_fl}" "${include_dir}/flutter_linux"
}
