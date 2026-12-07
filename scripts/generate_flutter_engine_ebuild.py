#!/usr/bin/env python3
"""Regenerate the pinned Flutter Engine DEPS source graph in the ebuild.

The release updater passes one validated ``--release-spec`` to this generator
and the Flutter generator. The exact reviewed exclusions intentionally prevent
this script from pretending an unreviewed version bump is automatic.

Conditions are evaluated for the only supported source build: Linux/amd64 host,
using the system compiler, GN, Ninja, and C library.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys
import tempfile
import urllib.request

sys.path.insert(0, str(Path(__file__).parent))
from flutter_release_spec import (
    FlutterReleaseSpec,
    dart_compatibility_bounds,
)
from source_mirrors import (
    CHROMIUM_ABSEIL_MIRROR,
    CHROMIUM_ICU_MIRROR,
    CHROMIUM_MIRROR,
    collision_free_distfile_name,
    resolve_stable_github_repository,
)


FLUTTER_VERSION = "3.47.2"
_VALID_GIT_REV_RE = re.compile(r"[0-9a-f]{40}")
_VALID_CIPD_VER_RE = re.compile(r"[^\s]+")


def parse_flutter_major_minor(version: str) -> tuple[int, int]:
    parts = version.split(".")
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError(f"invalid Flutter version {version!r}")
    return int(parts[0]), int(parts[1])


def is_legacy_flutter_347(version: str) -> bool:
    return parse_flutter_major_minor(version) == (3, 47)
FLUTTER_ENGINE_REV = "a804b261645ef8c13eb3d5c44a5c2fb0340c5539"
DART_REVISION = "60a57cd42d64dc03e9f07aa60a2e250755c1ef28"
DEPS_URL = (
    "https://raw.githubusercontent.com/flutter/flutter/"
    f"{FLUTTER_ENGINE_REV}/DEPS"
)
EBUILD = (
    Path(__file__).parents[1]
    / "dev-libs"
    / "flutter-engine"
    / f"flutter-engine-{FLUTTER_VERSION}.ebuild"
)
BEGIN = "# BEGIN GENERATED FLUTTER ENGINE DEPS"
END = "# END GENERATED FLUTTER ENGINE DEPS"


@dataclass(frozen=True)
class DependencyIdentity:
    """The complete reviewed identity of one excluded DEPS entry."""

    dep_type: str
    repository: str | None = None
    revision: str | None = None
    packages: tuple[tuple[str, str], ...] = ()
    condition: str | None = None


@dataclass(frozen=True)
class GitSource:
    """One pinned Git archive and its destination in the Engine source tree."""

    identifier: str
    repository: str
    revision: str
    filename: str
    destination: str
    subdirectory: str | None = None
    archive_kind: str = "github"
    patch_repository: str | None = None
    patch_revision: str | None = None
    patch_filename: str | None = None

    @property
    def repository_name(self) -> str:
        return self.repository.rstrip("/").rsplit("/", 1)[-1]

    def unpacked_source(self) -> str:
        source = f"{self.repository_name}-${{{self.identifier}_REV}}"
        if self.subdirectory is not None:
            source = f"{source}/{self.subdirectory}"
        return source


def cipd_identity(
    package: str,
    version: str,
    condition: str | None = None,
) -> DependencyIdentity:
    return DependencyIdentity(
        dep_type="cipd",
        packages=((package, version),),
        condition=condition,
    )


def git_identity(
    repository: str,
    revision: str,
    condition: str | None = None,
) -> DependencyIdentity:
    return DependencyIdentity(
        dep_type="git",
        repository=repository,
        revision=revision,
        condition=condition,
    )


# Active CIPD and Git dependencies deliberately excluded from materialization.
# Each review is bound to the exact upstream type, repository/package,
# revision/version, and condition. Any identity change requires a new review.
REVIEWED_EXCLUSIONS: dict[str, tuple[DependencyIdentity, str]] = {
    "engine/src/flutter/buildtools/linux-x64/clang": (
        cipd_identity(
            "fuchsia/third_party/clang/linux-amd64",
            "git_revision:80743bd43fd5b38fedc503308e7a652e23d3ec93",
            'host_os == "linux" or host_os == "mac"',
        ),
        "system GCC selected by --no-clang",
    ),
    "engine/src/flutter/prebuilts/linux-arm64/dart-sdk": (
        cipd_identity(
            "flutter/dart-sdk/linux-arm64",
            f"git_revision:{DART_REVISION}",
            'host_os == "linux" and download_dart_sdk',
        ),
        "arm64 prebuilt; amd64 build only",
    ),
    "engine/src/flutter/prebuilts/linux-x64/dart-sdk": (
        cipd_identity(
            "flutter/dart-sdk/linux-amd64",
            f"git_revision:{DART_REVISION}",
            'host_os == "linux" and download_dart_sdk',
        ),
        "provided by virtual/dart",
    ),
    "engine/src/flutter/prebuilts/linux-x64/esbuild": (
        cipd_identity(
            "flutter/tools/esbuild/linux-amd64",
            "0.19.5",
            'host_os == "linux" and download_esbuild',
        ),
        "web engine tooling only",
    ),
    "engine/src/flutter/third_party/android_tools/google-java-format": (
        cipd_identity(
            "flutter/android/google-java-format",
            "version:1.7-1",
        ),
        "Android Java formatter only",
    ),
    "engine/src/flutter/third_party/dart/third_party/devtools": (
        cipd_identity(
            "dart/third_party/flutter/devtools",
            "git_revision:12d595649f189f1896722623f72599077f476848",
        ),
        "replaced by the pinned devtools_shared source package",
    ),
    "engine/src/flutter/third_party/dart/tools/sdks/dart-sdk": (
        cipd_identity(
            "dart/dart-sdk/${{platform}}",
            "version:3.13.0-103.1.beta",
        ),
        "provided by virtual/dart",
    ),
    "engine/src/flutter/third_party/gn": (
        cipd_identity(
            "gn/gn/${{platform}}",
            "git_revision:81b24e01531ecf0eff12ec9359a555ec3944ec4e",
        ),
        "provided by dev-build/gn",
    ),
    "engine/src/flutter/third_party/google_fonts_for_unit_tests": (
        cipd_identity(
            "flutter/flutter_font_fallbacks",
            "44bd38be0bc8c189a397ca6dd6f737746a9e0c6117b96a8f84f1edf6acd1206b",
        ),
        "unit test fonts only; --no-enable-unittests",
    ),
    "engine/src/flutter/third_party/java/openjdk": (
        cipd_identity(
            "flutter/java/openjdk/${{platform}}",
            "version:21",
            'not (host_os == "linux" and host_cpu == "arm64")',
        ),
        "Android build only",
    ),
    "third_party/ninja": (
        cipd_identity(
            "infra/3pp/tools/ninja/${{platform}}",
            "version:2@1.11.1.chromium.4",
        ),
        "provided by dev-build/ninja",
    ),
    "engine/src/flutter/third_party/ai": (
        git_identity(
            "https://dart.googlesource.com/ai.git",
            "9c96bfe5f091c9451eff5b59c9bffeb2e806b875",
        ),
        "AI and prompt tooling only",
    ),
    "engine/src/flutter/third_party/angle": (
        git_identity(
            "https://flutter.googlesource.com/third_party/angle",
            "84027aca9b71c9ba335bd000dad1107b8810a511",
        ),
        "desktop embedder examples only; "
        "system GLES headers used; --no-enable-unittests",
    ),
    "engine/src/flutter/third_party/benchmark": (
        git_identity(
            "https://chromium.googlesource.com/external/github.com/google/"
            "benchmark",
            "431abd149fd76a072f821913c0340137cc755f36",
        ),
        "benchmark fixture only",
    ),
    "engine/src/flutter/third_party/cpu_features/src": (
        git_identity(
            "https://chromium.googlesource.com/external/github.com/google/"
            "cpu_features.git",
            "936b9ab5515dead115606559502e3864958f7f6e",
        ),
        "Android NDK stubs only; amd64 uses inline CPUID",
    ),
    "engine/src/flutter/third_party/depot_tools": (
        git_identity(
            "https://chromium.googlesource.com/chromium/tools/depot_tools.git",
            "580b4ff3f5cd0dcaa2eacda28cefe0f45320e8f7",
        ),
        "Chromium/Flutter bot helper tooling only",
    ),
    "engine/src/flutter/third_party/freetype2": (
        git_identity(
            "https://flutter.googlesource.com/third_party/freetype2",
            "be4bcb57914154fc1b9e2900bf8e4b516057e2b8",
        ),
        "unbundled; system media-libs/freetype",
    ),
    "engine/src/flutter/third_party/glfw": (
        git_identity(
            "https://flutter.googlesource.com/third_party/glfw",
            "9352d8fe93cd443be18157abe81f16500549aec0",
        ),
        "desktop embedder examples only; --no-build-embedder-examples",
    ),
    "engine/src/flutter/third_party/icu": (
        git_identity(
            "https://chromium.googlesource.com/chromium/deps/icu.git",
            "d578f2e8b7bd5938e21cfb6bf15c079e0aa5b738",
        ),
        "replaced by stable librepo/chromium-icu "
        "revision shared with dev-lang/dart",
    ),
    "engine/src/flutter/third_party/googletest": (
        git_identity(
            "https://chromium.googlesource.com/external/github.com/google/"
            "googletest",
            "e9907112b47255d50b4d343e7e2160bce8dc85d1",
        ),
        "unit tests only; --no-enable-unittests",
    ),
    "engine/src/flutter/third_party/gtest-parallel": (
        git_identity(
            "https://chromium.googlesource.com/external/github.com/google/"
            "gtest-parallel",
            "38191e2733d7cbaeaef6a3f1a942ddeb38a2ad14",
        ),
        "unit test runner only",
    ),
    "engine/src/flutter/third_party/imgui": (
        git_identity(
            "https://flutter.googlesource.com/third_party/imgui.git",
            "2a1b69f05748ad909f03acf4533447cac1331611",
        ),
        "embedder examples only",
    ),
    "engine/src/flutter/third_party/libjpeg-turbo/src": (
        git_identity(
            "https://flutter.googlesource.com/third_party/libjpeg-turbo",
            "0fb821f3b2e570b2783a94ccd9a2fb1f4916ae9f",
        ),
        "unbundled; system media-libs/libjpeg-turbo",
    ),
    "engine/src/flutter/third_party/libpng": (
        git_identity(
            "https://flutter.googlesource.com/third_party/libpng",
            "ced6b6c0c1e24716423a417b399d3c7d4623890d",
        ),
        "unbundled; system media-libs/libpng",
    ),
    "engine/src/flutter/third_party/libtess2": (
        git_identity(
            "https://flutter.googlesource.com/third_party/libtess2",
            "725e5e08ec8751477565f1d603fd7eb9058c277c",
        ),
        "unbundled; system games-util/libtess2",
    ),
    "engine/src/flutter/third_party/libcxx": (
        git_identity(
            "https://llvm.googlesource.com/llvm-project/libcxx",
            "bd557f6f764d1e40b62528a13b124ce740624f8f",
        ),
        "unused with the system GCC/libstdc++ toolchain",
    ),
    "engine/src/flutter/third_party/libcxxabi": (
        git_identity(
            "https://llvm.googlesource.com/llvm-project/libcxxabi",
            "a4dda1589d37a7e4b4f7a81ebad01b1083f2e726",
        ),
        "unused with the system GCC/libstdc++ toolchain",
    ),
    "engine/src/flutter/third_party/llvm_libc": (
        git_identity(
            "https://llvm.googlesource.com/llvm-project/libc",
            "5af39a19a1ad51ce93972cdab206dcd3ff9b6afa",
        ),
        "unused with the system GCC/libstdc++ toolchain",
    ),
    "engine/src/flutter/third_party/ocmock": (
        git_identity(
            "https://flutter.googlesource.com/third_party/ocmock",
            "c4ec0e3a7a9f56cfdbd0aa01f4f97bb4b75c5ef8",
        ),
        "macOS/iOS Objective-C tests only",
    ),
    "engine/src/flutter/third_party/pkg/archive": (
        git_identity(
            "https://chromium.googlesource.com/external/github.com/"
            "brendan-duncan/archive.git",
            "f1d164f8f5d8aea0be620a9b1e8d300b75a29388",
        ),
        "tooling pub package only",
    ),
    "engine/src/flutter/third_party/pkg/equatable": (
        git_identity(
            "https://flutter.googlesource.com/third_party/equatable.git",
            "2117551ff3054f8edb1a58f63ffe1832a8d25623",
        ),
        "tooling pub package only",
    ),
    "engine/src/flutter/third_party/pkg/flutter_packages": (
        git_identity(
            "https://flutter.googlesource.com/mirrors/packages",
            "25454e63851fe7933f04d025606e68c1eac4fe0f",
        ),
        "tooling pub package only",
    ),
    "engine/src/flutter/third_party/pkg/gcloud": (
        git_identity(
            "https://flutter.googlesource.com/third_party/gcloud.git",
            "a5276b85c4714378e84b1fb478b8feeeb686ac26",
        ),
        "bot upload pub package only",
    ),
    "engine/src/flutter/third_party/pkg/googleapis": (
        git_identity(
            "https://flutter.googlesource.com/third_party/googleapis.dart.git",
            "526011f56d98eab183cc6075ee1392e8303e43e2",
        ),
        "bot tooling pub package only",
    ),
    "engine/src/flutter/third_party/pkg/io": (
        git_identity(
            "https://flutter.googlesource.com/third_party/io.git",
            "997a6243aad20af4238147d9ec00bf638b9169af",
        ),
        "tooling pub package only",
    ),
    "engine/src/flutter/third_party/pkg/node_preamble": (
        git_identity(
            "https://flutter.googlesource.com/third_party/"
            "node_preamble.dart.git",
            "47245865175929ec452d8058e563c267b64c3d64",
        ),
        "web tooling pub package only",
    ),
    "engine/src/flutter/third_party/pkg/process": (
        git_identity(
            "https://dart.googlesource.com/process.dart",
            "0c9aeac86dcc4e3a6cf760b76fed507107e244d5",
        ),
        "tooling pub package only",
    ),
    "engine/src/flutter/third_party/pkg/process_runner": (
        git_identity(
            "https://flutter.googlesource.com/third_party/process_runner.git",
            "f24c69efdcaf109168f23d381fa281453d2bc9b1",
        ),
        "tooling pub package only",
    ),
    "engine/src/flutter/third_party/pkg/vector_math": (
        git_identity(
            "https://dart.googlesource.com/external/github.com/google/"
            "vector_math.dart.git",
            "0a5fd95449083d404df9768bc1b321b88a7d2eef",
        ),
        "tooling pub package only",
    ),
    "engine/src/flutter/third_party/pyyaml": (
        git_identity(
            "https://flutter.googlesource.com/third_party/pyyaml.git",
            "03c67afd452cdff45b41bfe65e19a2fb5b80a0e8",
        ),
        "provided by dev-python/pyyaml",
    ),
    "engine/src/flutter/third_party/rapidjson": (
        git_identity(
            "https://flutter.googlesource.com/third_party/rapidjson",
            "47253cab97e9cfe99dbd6b90836fc11589d7d802",
        ),
        "provided by dev-libs/rapidjson",
    ),
    "engine/src/flutter/third_party/re2": (
        git_identity(
            "https://chromium.googlesource.com/external/github.com/google/re2",
            "c84a140c93352cdabbfb547c531be34515b12228",
        ),
        "unused in host_release build",
    ),
    "engine/src/flutter/third_party/sqlite": (
        git_identity(
            "https://flutter.googlesource.com/third_party/sqlite",
            "0f61bd2023ba94423b4e4c8cfb1a23de1fe6a21c",
        ),
        "unused in host_release build",
    ),
    "engine/src/flutter/third_party/vulkan-deps": (
        git_identity(
            "https://chromium.googlesource.com/vulkan-deps",
            "a9e2ca3b57aba86a22a2df1b84bf12f8cc98806e",
        ),
        "expanded into Khronos Vulkan sub-packages",
    ),
    "engine/src/flutter/third_party/yapf": (
        git_identity(
            "https://flutter.googlesource.com/third_party/yapf",
            "212c5b5ad8e172d2d914ae454c121c89cccbcb35",
        ),
        "Python code formatter only",
    ),
}

# Pinned Khronos Vulkan sub-dependencies aggregated by vulkan-deps.
VULKAN_DEPS_SUBPACKAGES: list[tuple[str, str, str, str]] = [
    (
        "VK_GLSLANG",
        "https://github.com/KhronosGroup/glslang",
        "a57276bf558f5cf94d3a9854ebdf5a2236849a5a",
        "flutter/third_party/vulkan-deps/glslang/src",
    ),
    (
        "VK_LUNARG_VULKANTOOLS",
        "https://github.com/LunarG/VulkanTools",
        "b9afdd8c070500c375e95acf33c79f0420d59b17",
        "flutter/third_party/vulkan-deps/lunarg-vulkantools/src",
    ),
    (
        "VK_SPIRV_CROSS",
        "https://github.com/KhronosGroup/SPIRV-Cross",
        "b8fcf307f1f347089e3c46eb4451d27f32ebc8d3",
        "flutter/third_party/vulkan-deps/spirv-cross/src",
    ),
    (
        "VK_SPIRV_HEADERS",
        "https://github.com/KhronosGroup/SPIRV-Headers",
        "01e0577914a75a2569c846778c2f93aa8e6feddd",
        "flutter/third_party/vulkan-deps/spirv-headers/src",
    ),
    (
        "VK_SPIRV_TOOLS",
        "https://github.com/KhronosGroup/SPIRV-Tools",
        "19042c8921f35f7bec56b9e5c96c5f5691588ca8",
        "flutter/third_party/vulkan-deps/spirv-tools/src",
    ),
    (
        "VK_HEADERS",
        "https://github.com/KhronosGroup/Vulkan-Headers",
        "a4f8ada9f4f97c45b8c89c57997be9cebaae65d2",
        "flutter/third_party/vulkan-deps/vulkan-headers/src",
    ),
    (
        "VK_LOADER",
        "https://github.com/KhronosGroup/Vulkan-Loader",
        "f703f919c30c5b67958d35d40a4297cb3823ed78",
        "flutter/third_party/vulkan-deps/vulkan-loader/src",
    ),
    (
        "VK_TOOLS",
        "https://github.com/KhronosGroup/Vulkan-Tools",
        "d643b80d6ba8c191bc289fdda52867c3bb3c190b",
        "flutter/third_party/vulkan-deps/vulkan-tools/src",
    ),
    (
        "VK_UTILITY_LIBRARIES",
        "https://github.com/KhronosGroup/Vulkan-Utility-Libraries",
        "4322db5906e67b57ec9c327e6afe3d98ed893df7",
        "flutter/third_party/vulkan-deps/vulkan-utility-libraries/src",
    ),
    (
        "VK_VALIDATION_LAYERS",
        "https://github.com/KhronosGroup/Vulkan-ValidationLayers",
        "951aec1ecf22dc84a99a5c8bec9223c5810cc3e1",
        "flutter/third_party/vulkan-deps/vulkan-validation-layers/src",
    ),
]

SHORT_NAMES = {
    "abseil-cpp": "ABSEIL_CPP",
    "angle": "ANGLE",
    "binaryen": "DART_BINARYEN",
    "boringssl": "BORINGSSL",
    "brotli": "BROTLI",
    "chromium-icu": "ICU",
    "chromium-src-third_party-zlib": "ZLIB",
    "chromium_deps_icu": "ICU",
    "chromium_src_third_party_abseil-cpp": "ABSEIL_CPP",
    "core": "DART_CORE",
    "dart": "DART_SDK",
    "dart_style": "DART_STYLE",
    "dartdoc": "DARTDOC",
    "devtools": "DEVTOOLS_SHARED",
    "ecosystem": "DART_ECOSYSTEM",
    "expat": "EXPAT",
    "flatbuffers": "FLATBUFFERS",
    "freetype": "FREETYPE2",
    "freetype2": "FREETYPE2",
    "harfbuzz": "HARFBUZZ",
    "http": "DART_HTTP",
    "i18n": "DART_I18N",
    "inja": "INJA",
    "json": "JSON",
    "leak_tracker": "DART_LEAK_TRACKER",
    "libexpat": "EXPAT",
    "libjpeg-turbo": "LIBJPEG_TURBO",
    "libpng": "LIBPNG",
    "libtess2": "LIBTESS2",
    "libwebp": "LIBWEBP",
    "native": "DART_NATIVE",
    "perfetto": "DART_PERFETTO",
    "protobuf.dart": "DART_PROTOBUF",
    "pub": "DART_PUB",
    "shaderc": "SHADERC",
    "shelf": "DART_SHELF",
    "skia": "SKIA",
    "swiftshader": "SWIFTSHADER",
    "sync_http.dart": "DART_SYNC_HTTP",
    "tar": "DART_TAR",
    "test": "DART_TEST",
    "tools": "DART_TOOLS",
    "vector_math.dart": "DART_VECTOR_MATH",
    "VulkanMemoryAllocator": "VULKAN_MEMORY_ALLOCATOR",
    "web": "DART_WEB",
    "webdriver.dart": "DART_WEBDRIVER",
    "webkit_inspection_protocol.dart": "DART_WEBKIT_PROTOCOL",
    "wuffs-mirror-release-c": "WUFFS",
}

# Named repository variables for upstream repository URLs to ensure SRC_URI
# entries remain readable and within Gentoo's 80-column limit.
REPOSITORY_VARIABLES = {
    CHROMIUM_ICU_MIRROR: "ICU_GIT",
    CHROMIUM_ABSEIL_MIRROR: "ABSEIL_GIT",
    "https://flutter.googlesource.com/third_party/shaderc": "SHADERC_GIT",
    "https://flutter.googlesource.com/third_party/swiftshader": (
        "SWIFTSHADER_GIT"
    ),
    "https://flutter.googlesource.com/third_party/glslang": (
        "FLUTTER_GLSLANG_GIT"
    ),
    (
        "https://github.com/GPUOpen-LibrariesAndSDKs/VulkanMemoryAllocator"
    ): "VK_VMA_GIT",
    "https://github.com/KhronosGroup/SPIRV-Cross": "KH_SPIRV_CROSS_GIT",
    "https://github.com/KhronosGroup/SPIRV-Headers": "KH_SPIRV_HEADERS_GIT",
    "https://github.com/KhronosGroup/SPIRV-Tools": "KH_SPIRV_TOOLS_GIT",
    "https://github.com/KhronosGroup/Vulkan-Headers": "KH_VK_HEADERS_GIT",
    "https://github.com/KhronosGroup/Vulkan-Loader": "KH_VK_LOADER_GIT",
    "https://github.com/KhronosGroup/Vulkan-Tools": "KH_VK_TOOLS_GIT",
    (
        "https://github.com/KhronosGroup/Vulkan-Utility-Libraries"
    ): "KH_VK_UTIL_GIT",
    (
        "https://github.com/KhronosGroup/Vulkan-ValidationLayers"
    ): "KH_VK_LAYERS_GIT",
    "https://github.com/KhronosGroup/glslang": "KH_GLSLANG_GIT",
    "https://github.com/LunarG/VulkanTools": "LUNARG_VK_TOOLS_GIT",
    "https://github.com/WebAssembly/binaryen": "BINARYEN_GIT",
    "https://github.com/dart-lang/ecosystem": "ECOSYSTEM_GIT",
    "https://github.com/dart-lang/leak_tracker": "LEAK_TRACKER_GIT",
    "https://github.com/flutter/devtools": "DEVTOOLS_GIT",
    "https://github.com/google/protobuf.dart": "PROTOBUF_GIT",
    "https://github.com/google/sync_http.dart": "SYNC_HTTP_GIT",
    "https://github.com/google/vector_math.dart": "VECTOR_MATH_GIT",
    "https://github.com/google/webdriver.dart": "WEBDRIVER_GIT",
    "https://github.com/google/webkit_inspection_protocol.dart": "WEBKIT_GIT",
    "https://github.com/google/wuffs-mirror-release-c": "WUFFS_GIT",
    (
        "https://github.com/gsource-mirror/chromium-src-third_party-zlib"
    ): "ZLIB_GIT",
}

# Named unpack source variables for dependencies with long unpack paths to keep
# FLUTTER_ENGINE_DEPENDENCY_TREES mappings readable within Gentoo's 80 cols.
UNPACK_SOURCE_VARIABLES = {
    "DEVTOOLS_SHARED": "DEVTOOLS_SHARED_SRC",
    "DART_WEBKIT_PROTOCOL": "DART_WEBKIT_SRC",
    "VK_LUNARG_VULKANTOOLS": "VK_LUNARG_SRC",
    "VK_UTILITY_LIBRARIES": "VK_UTIL_SRC",
    "VK_VALIDATION_LAYERS": "VK_VALIDATION_SRC",
    "VULKAN_UTILITY_LIBRARIES": "VK_UTIL_SRC",
    "VULKAN_VALIDATIONLAYERS": "VK_VALIDATION_SRC",
    "VULKAN_MEMORY_ALLOCATOR": "VK_VMA_SRC",
}

DESTINATION_PREFIXES: list[tuple[str, str]] = [
    ("flutter/third_party/dart/third_party/pkg/", "DART_PKG_DIR"),
    ("flutter/third_party/dart/third_party/", "DART_TP_DIR"),
    ("flutter/third_party/vulkan-deps/", "VK_DEPS_DIR"),
]


def load_deps(path: Path) -> dict[str, object]:
    """Evaluate the data-only DEPS DSL without exposing Python builtins."""
    default_vars = {
        "host_os": "linux",
        "host_cpu": "x64",
    }
    namespace: dict[str, object] = {
        "__builtins__": {},
        "linux": "linux",
        "mac": "mac",
        "win": "win",
        "android": "android",
    }

    def var(name: str) -> object:
        vars_dict = namespace.get("vars")
        if isinstance(vars_dict, dict) and name in vars_dict:
            return vars_dict[name]
        if name in default_vars:
            return default_vars[name]
        raise KeyError(name)

    namespace["Var"] = var
    exec(compile(path.read_text(), str(path), "exec"), namespace)
    variables = namespace["vars"]
    assert isinstance(variables, dict)
    variables.update(default_vars)
    variables.update(
        {
            "download_android_deps": False,
            "download_fuchsia_deps": False,
            "download_windows_deps": False,
            "download_emsdk": False,
            "download_linux_deps": True,
            "build_devtools_from_source": False,
            "build_devtools_from_sources": False,
            "download_dart_sdk": True,
            "download_esbuild": True,
            "download_jdk": True,
        }
    )
    return namespace


def condition_is_true(
    condition: str | None, variables: dict[str, object]
) -> bool:
    if not condition:
        return True
    values = {
        **variables,
        "host_os": "linux",
        "host_cpu": "x64",
        "checkout_linux": True,
        "checkout_mac": False,
        "checkout_win": False,
        "checkout_android": False,
        "linux": "linux",
        "mac": "mac",
        "win": "win",
        "android": "android",
    }
    return bool(eval(condition, {"__builtins__": {}}, values))


def active_dependencies(
    namespace: dict[str, object]
) -> list[tuple[str, object]]:
    variables = namespace["vars"]
    assert isinstance(variables, dict)
    dependencies = dict(namespace["deps"])  # type: ignore[arg-type]
    deps_os = namespace.get("deps_os", {})
    if isinstance(deps_os, dict):
        dependencies.update(deps_os.get("linux", {}))

    active = []
    for destination, dependency in dependencies.items():
        condition = (
            dependency.get("condition")
            if isinstance(dependency, dict)
            else None
        )
        if condition_is_true(condition, variables):
            active.append((str(destination), dependency))
    return sorted(active)


def dependency_identity(
    destination: str,
    dependency: object,
) -> DependencyIdentity:
    """Return the complete identity used to approve an exclusion."""
    condition = (
        dependency.get("condition") if isinstance(dependency, dict) else None
    )
    dep_type = (
        dependency.get("dep_type", "git")
        if isinstance(dependency, dict)
        else "git"
    )

    if dep_type == "git":
        url = (
            dependency.get("url")
            if isinstance(dependency, dict)
            else dependency
        )
        if not isinstance(url, str) or "@" not in url:
            raise ValueError(
                f"unsupported Git DEPS entry at {destination}: {dependency!r}"
            )
        repository, revision = url.rsplit("@", 1)
        return git_identity(repository, revision, condition)

    if dep_type == "cipd":
        if not isinstance(dependency, dict):
            raise ValueError(
                f"unsupported CIPD DEPS entry at {destination}: {dependency!r}"
            )
        raw_packages = dependency.get("packages")
        if not isinstance(raw_packages, list) or not raw_packages:
            raise ValueError(
                f"unsupported CIPD DEPS entry at {destination}: {dependency!r}"
            )
        packages: list[tuple[str, str]] = []
        for package in raw_packages:
            if not isinstance(package, dict):
                raise ValueError(
                    f"unsupported CIPD package at {destination}: {package!r}"
                )
            name = package.get("package")
            version = package.get("version")
            if not isinstance(name, str) or not isinstance(version, str):
                raise ValueError(
                    f"unsupported CIPD package at {destination}: {package!r}"
                )
            packages.append((name, version))
        return DependencyIdentity(
            dep_type="cipd",
            packages=tuple(packages),
            condition=condition,
        )

    raise ValueError(f"unsupported DEPS type {dep_type!r} at {destination}")


def reviewed_exclusions_for_dart_revision(
    dart_revision: str,
) -> dict[str, tuple[DependencyIdentity, str]]:
    """Bind only the excluded Dart SDK prebuilts to the validated release pin.

    Other reviewed identities must remain exact and independently reviewed.
    Never mutate module-level reviews: different releases may be generated in
    the same interpreter.
    """
    if not re.fullmatch(r"[0-9a-f]{40}", dart_revision):
        raise ValueError("invalid pinned Dart revision")
    reviews = REVIEWED_EXCLUSIONS.copy()
    for destination in (
        "engine/src/flutter/prebuilts/linux-arm64/dart-sdk",
        "engine/src/flutter/prebuilts/linux-x64/dart-sdk",
    ):
        identity, reason = reviews[destination]
        if identity.dep_type != "cipd" or len(identity.packages) != 1:
            raise ValueError(
                f"unexpected reviewed Dart SDK identity at {destination}"
            )
        package, _previous_version = identity.packages[0]
        reviews[destination] = (
            cipd_identity(
                package, f"git_revision:{dart_revision}", identity.condition
            ),
            reason,
        )
    return reviews


# Version-specific reviewed exclusion revisions preserve the pinned 3.47
# source closure while allowing explicit review of Flutter 3.50 upstream DEPS.
# The repository/package, dependency type, condition, and reason are inherited
# from the audited baseline; only these exact revisions are changed.
REVIEWED_FLUTTER_350_REVISIONS = {
    "engine/src/flutter/buildtools/linux-x64/clang": 
        "git_revision:07d67299a15ce03b053736e2d31a668ee0576987",
    "engine/src/flutter/third_party/angle": 
        "a8d74ca3e5e9e4ffa241330ceedcbe302443e472",
    "engine/src/flutter/third_party/dart/third_party/devtools": 
        "git_revision:85f945ac99379d64d4df6f67d9b011e4cc418e7e",
    "engine/src/flutter/third_party/dart/tools/sdks/dart-sdk": 
        "version:3.14.0-226.0.dev",
    "engine/src/flutter/third_party/freetype2": 
        "db7276fd53cda30c7f0fcd6b11e2e8f43b4b5e82",
    "engine/src/flutter/third_party/google_fonts_for_unit_tests": 
        "eafae0f49fbf9af7858049ad666b7223bdd7588162d8a687ec7870eb5952055d",
    "engine/src/flutter/third_party/java/openjdk": "version:25.0.2",
    "engine/src/flutter/third_party/vulkan-deps": (
        "0582f446e54aa4ea389c89cd027067ee0f5459aa"
    ),
}


# Reviewed upstream Gitiles fork commits above deterministic GitHub bases.
REVIEWED_GITILES_FORKS: dict[
    tuple[str, str, str], tuple[str, str, str, str]
] = {
    (
        "engine/src/flutter/third_party/shaderc",
        "https://flutter.googlesource.com/third_party/shaderc",
        "70b1130380fcbf1d1e9719ee78ba7202a5161424",
    ): (
        "SHADERC",
        "https://github.com/google/shaderc",
        "0c40fcc31d5cf56fba33bff0b1d469c344139cd8",
        "shaderc",
    ),
    (
        "engine/src/flutter/third_party/swiftshader",
        "https://flutter.googlesource.com/third_party/swiftshader",
        "1be9f83618f8ba258431c0c13d7a083eb193df11",
    ): (
        "SWIFTSHADER",
        "https://github.com/google/swiftshader",
        "a7c547b55474c3d8bde53711eae24ae0e28bbc0a",
        "swiftshader",
    ),
    (
        "engine/src/flutter/third_party/vulkan-deps/glslang/src",
        "https://flutter.googlesource.com/third_party/glslang",
        "fdbdca9263a4c09dbfb4a51c76e3e9d9f52bc504",
    ): (
        "VK_GLSLANG",
        "https://github.com/KhronosGroup/glslang",
        "ce138e2c2d6992b31ff4cd2e955904637785a881",
        "vk-glslang",
    ),
}
REVIEWED_GITILES_FORK_DESTINATIONS = {
    dest: label
    for (dest, _repo, _rev), (_id, _gh, _base, label)
    in REVIEWED_GITILES_FORKS.items()
}
EXACT_PINNED_ENGINE_EXCLUSIONS = frozenset({
    "engine/src/flutter/prebuilts/linux-arm64/dart-sdk",
    "engine/src/flutter/prebuilts/linux-x64/dart-sdk",
})
DEVTOOLS_ENGINE_CIPD_DEST = (
    "engine/src/flutter/third_party/dart/third_party/devtools"
)
REQUIRED_MODERN_ENGINE_EXCLUSIONS = frozenset({
    *EXACT_PINNED_ENGINE_EXCLUSIONS,
    DEVTOOLS_ENGINE_CIPD_DEST,
    "engine/src/flutter/buildtools/linux-x64/clang",
    "engine/src/flutter/third_party/gn",
    "third_party/ninja",
    "engine/src/flutter/third_party/vulkan-deps",
})


def reviewed_exclusions_for_flutter_version(
    version: str,
    reviews: dict[str, tuple[DependencyIdentity, str]],
) -> dict[str, tuple[DependencyIdentity, str]]:
    """Return baseline reviewed identities without mutating older releases."""
    major_minor = parse_flutter_major_minor(version)
    if major_minor == (3, 47):
        return reviews.copy()
    if major_minor < (3, 50):
        raise ValueError(f"unreviewed Clang seed for Flutter {version}")
    updated = reviews.copy()
    # Flutter 3.50+ materializes upstream ICU directly from chromium_deps_icu
    # and impellerc depends on //flutter/third_party/re2.
    updated.pop("engine/src/flutter/third_party/icu", None)
    updated.pop("engine/src/flutter/third_party/re2", None)
    for destination, selected_revision in (
        REVIEWED_FLUTTER_350_REVISIONS.items()
    ):
        identity, reason = updated[destination]
        if identity.dep_type == "cipd" and len(identity.packages) == 1:
            package, _ = identity.packages[0]
            revised = cipd_identity(
                package, selected_revision, identity.condition
            )
        elif identity.dep_type == "git" and identity.repository:
            revised = git_identity(
                identity.repository, selected_revision, identity.condition
            )
        else:
            raise ValueError(
                f"unexpected reviewed dependency identity at {destination}"
            )
        updated[destination] = (revised, reason)
    return updated


def validate_reviewed_exclusion(
    destination: str,
    dependency: object,
    reviews: dict[str, tuple[DependencyIdentity, str]] | None = None,
    *,
    exact_revision: bool = True,
) -> str:
    """Fail unless an exclusion matches reviewed identity and policy."""
    if reviews is None:
        reviews = REVIEWED_EXCLUSIONS
    review = reviews.get(destination)
    if review is None:
        raise ValueError(f"unreviewed DEPS exclusion at {destination}")
    expected, reason = review
    actual = dependency_identity(destination, dependency)
    if exact_revision:
        if actual != expected:
            raise ValueError(
                f"DEPS exclusion changed at {destination}; "
                f"expected={expected!r}, actual={actual!r}"
            )
        return reason

    if (
        actual.dep_type != expected.dep_type
        or actual.condition != expected.condition
    ):
        raise ValueError(
            f"DEPS exclusion changed at {destination}; "
            f"expected={expected!r}, actual={actual!r}"
        )
    if actual.dep_type == "git":
        if actual.repository != expected.repository or not (
            actual.revision and _VALID_GIT_REV_RE.fullmatch(actual.revision)
        ):
            raise ValueError(
                f"DEPS exclusion changed at {destination}; "
                f"expected={expected!r}, actual={actual!r}"
            )
        return reason

    expected_pkgs = [name for name, _ver in expected.packages]
    actual_pkgs = [name for name, _ver in actual.packages]
    if actual_pkgs != expected_pkgs or not all(
        _VALID_CIPD_VER_RE.fullmatch(ver) for _name, ver in actual.packages
    ):
        raise ValueError(
            f"DEPS exclusion changed at {destination}; "
            f"expected={expected!r}, actual={actual!r}"
        )
    return reason


def reviewed_flutter_350_release(version: str) -> bool:
    """Return True for modern Flutter 3.50+ releases, False for 3.47.x."""
    major_minor = parse_flutter_major_minor(version)
    if major_minor == (3, 47):
        return False
    if major_minor >= (3, 50):
        return True
    raise ValueError(f"unsupported Flutter version {version!r}")


def uses_explicit_vulkan_subpackages(
    active: list[tuple[str, object]],
    *,
    require_explicit: bool = False,
) -> bool:
    """Distinguish explicit DEPS children from the legacy umbrella package.

    Require all reviewed Vulkan destinations when they are explicit. A
    partial or changed closure must be reviewed instead of being silently
    combined with the old hard-coded fallback.
    """
    parent = "engine/src/flutter/third_party/vulkan-deps/"
    actual = {
        destination.removeprefix("engine/src/")
        for destination, _dependency in active
        if destination.startswith(parent)
    }
    if not actual:
        if require_explicit:
            raise ValueError(
                "reviewed Flutter source graph requires explicit "
                "Vulkan subpackage destinations"
            )
        return False
    expected = {
        destination for _name, _repo, _rev, destination
        in VULKAN_DEPS_SUBPACKAGES
    }
    if actual != expected:
        raise ValueError(
            "unreviewed explicit Vulkan subpackage destinations: "
            f"missing={sorted(expected - actual)}, "
            f"unexpected={sorted(actual - expected)}"
        )
    return True


def git_source(
    destination: str,
    dependency: object,
) -> GitSource:
    url = dependency.get("url") if isinstance(dependency, dict) else dependency
    if not isinstance(url, str) or "@" not in url:
        raise ValueError(
            f"unsupported Git DEPS entry at {destination}: {dependency!r}"
        )
    repository, revision = url.rsplit("@", 1)
    norm_repo = repository.removesuffix(".git")
    modern = not is_legacy_flutter_347(FLUTTER_VERSION)
    if modern:
        fork_key = (destination, norm_repo, revision)
        fork_entry = REVIEWED_GITILES_FORKS.get(fork_key)
        if fork_entry is not None:
            ident, gh_repo, base_rev, patch_label = fork_entry
            return GitSource(
                ident,
                gh_repo,
                base_rev,
                f"flutter-dep-{patch_label}-{base_rev[:8]}.tar.gz",
                destination.removeprefix("engine/src/"),
                archive_kind="github+gitiles-patch",
                patch_repository=norm_repo,
                patch_revision=revision,
                patch_filename=(
                    f"flutter-dep-{patch_label}-{revision[:8]}.patch.b64"
                ),
            )
        fork_label = REVIEWED_GITILES_FORK_DESTINATIONS.get(destination)
        standard_prefixes = (
            "https://chromium.googlesource.com/",
            "https://dart.googlesource.com/",
            "https://skia.googlesource.com/",
            "https://github.com/",
        )
        if fork_label is not None and not norm_repo.startswith(
            standard_prefixes
        ):
            raise ValueError(
                f"unreviewed Flutter {fork_label} source revision"
            )
    repository = stable_github_repository(norm_repo)
    relative = destination.removeprefix("engine/src/")
    repository_name = repository.rstrip("/").rsplit("/", 1)[-1]
    name = SHORT_NAMES.get(repository_name)
    if name is None:
        name = re.sub(r"[^A-Za-z0-9]+", "_", repository_name).strip("_").upper()
    filename = collision_free_distfile_name(
        repository, name, revision, default_prefix="flutter-dep"
    )
    return GitSource(name, repository, revision, filename, relative)


def stable_github_repository(repository: str) -> str:
    """Return a content-addressed GitHub mirror with stable archive bytes."""
    return resolve_stable_github_repository(
        repository,
        use_chromium_abseil_mirror=not is_legacy_flutter_347(FLUTTER_VERSION),
        allow_skia_external=True,
    )


def format_tree_destination(destination: str) -> str:
    for prefix, var in DESTINATION_PREFIXES:
        if destination.startswith(prefix):
            return f"${{{var}}}/{destination[len(prefix):]}"
    return destination


def unpack_source_variable(source: GitSource) -> str | None:
    if source.identifier == "ABSEIL_CPP":
        if source.repository_name == "chromium_src_third_party_abseil-cpp":
            return "ABSEIL_CPP_SRC"
        return None
    return UNPACK_SOURCE_VARIABLES.get(source.identifier)


def render(deps_path: Path) -> str:
    namespace = load_deps(deps_path)
    variables = namespace["vars"]
    assert isinstance(variables, dict)
    errors: list[str] = []
    if variables.get("dart_revision") != DART_REVISION:
        errors.append(
            "Pinned Dart SDK revision changed: "
            "expected "
            f"{DART_REVISION!r}, got {variables.get('dart_revision')!r}"
        )
    reviewed_exclusions = reviewed_exclusions_for_flutter_version(
        FLUTTER_VERSION, reviewed_exclusions_for_dart_revision(DART_REVISION)
    )
    major_minor = parse_flutter_major_minor(FLUTTER_VERSION)
    legacy = major_minor == (3, 47)
    if not legacy and DEVTOOLS_ENGINE_CIPD_DEST in reviewed_exclusions:
        raw_devtools_rev = variables.get("dart_devtools_rev")
        if isinstance(raw_devtools_rev, str) and raw_devtools_rev:
            dt_id, dt_reason = reviewed_exclusions[DEVTOOLS_ENGINE_CIPD_DEST]
            if dt_id.packages:
                reviewed_exclusions[DEVTOOLS_ENGINE_CIPD_DEST] = (
                    cipd_identity(
                        dt_id.packages[0][0],
                        f"git_revision:{raw_devtools_rev}",
                        dt_id.condition,
                    ),
                    dt_reason,
                )

    git_sources: list[GitSource] = []
    active_reviews: set[str] = set()

    active = active_dependencies(namespace)
    try:
        explicit_vulkan_sources = uses_explicit_vulkan_subpackages(
            active,
            require_explicit=not legacy,
        )
    except ValueError as exc:
        errors.append(str(exc))
        explicit_vulkan_sources = not legacy

    for destination, dependency in active:
        dep_type = (
            dependency.get("dep_type", "git")
            if isinstance(dependency, dict)
            else "git"
        )
        if dep_type == "cipd":
            exact = legacy or destination in (
                EXACT_PINNED_ENGINE_EXCLUSIONS | {DEVTOOLS_ENGINE_CIPD_DEST}
            )
            try:
                validate_reviewed_exclusion(
                    destination,
                    dependency,
                    reviewed_exclusions,
                    exact_revision=exact,
                )
            except ValueError as exc:
                errors.append(str(exc))
            active_reviews.add(destination)
            if destination == DEVTOOLS_ENGINE_CIPD_DEST:
                if "dart_devtools_rev" not in variables:
                    errors.append("missing dart_devtools_rev variable in DEPS")
                else:
                    revision = str(variables["dart_devtools_rev"])
                    git_sources.append(
                        GitSource(
                            "DEVTOOLS_SHARED",
                            "https://github.com/flutter/devtools",
                            revision,
                            f"dart-dep-devtools-shared-{revision[:8]}.tar.gz",
                            "flutter/third_party/dart/third_party/devtools/"
                            "devtools_shared",
                            "packages/devtools_shared",
                        )
                    )
        elif dep_type == "git":
            if destination in reviewed_exclusions:
                try:
                    validate_reviewed_exclusion(
                        destination,
                        dependency,
                        reviewed_exclusions,
                        exact_revision=legacy,
                    )
                except ValueError as exc:
                    errors.append(str(exc))
                active_reviews.add(destination)
                if destination == "engine/src/flutter/third_party/vulkan-deps":
                    if not explicit_vulkan_sources:
                        # Expand only the legacy parent-only source graph.
                        # Modern DEPS pins reviewed children directly.
                        for ident, repo, rev, dest in VULKAN_DEPS_SUBPACKAGES:
                            tag = ident.lower().replace("_", "-")
                            filename = f"flutter-dep-{tag}-{rev[:8]}.tar.gz"
                            git_sources.append(
                                GitSource(ident, repo, rev, filename, dest)
                            )
                elif destination == "engine/src/flutter/third_party/icu":
                    icu_rev = "a86a32e67b8d1384b33f8fa48c83a6079b86f8cd"
                    git_sources.append(
                        GitSource(
                            "ICU",
                            "https://github.com/librepo/chromium-icu",
                            icu_rev,
                            f"dart-dep-icu-{icu_rev[:8]}.tar.gz",
                            "flutter/third_party/icu",
                        )
                    )
            else:
                try:
                    git_sources.append(git_source(destination, dependency))
                except ValueError as exc:
                    errors.append(str(exc))
        else:
            errors.append(
                f"unsupported DEPS type {dep_type!r} at {destination}"
            )

    stale_reviews = sorted(set(reviewed_exclusions) - active_reviews)
    if stale_reviews:
        if major_minor <= (3, 50):
            errors.append(
                "DEPS exclusion audit is out of date; "
                f"no-longer-active={stale_reviews}"
            )
        else:
            missing_core = sorted(
                set(stale_reviews) & REQUIRED_MODERN_ENGINE_EXCLUSIONS
            )
            if missing_core:
                errors.append(
                    "DEPS exclusion audit is out of date; "
                    f"no-longer-active={missing_core}"
                )

    identifiers: dict[str, GitSource] = {}
    for source in git_sources:
        if source.identifier in identifiers:
            errors.append(
                f"duplicate source identifier {source.identifier}"
            )
            continue
        identifiers[source.identifier] = source

    if errors:
        if len(errors) == 1:
            raise ValueError(errors[0])
        joined = "\n".join(f"  - {item}" for item in errors)
        raise ValueError(f"{len(errors)} DEPS generation blocker(s):\n{joined}")

    lines = [BEGIN]
    for identifier, source in sorted(identifiers.items()):
        lines.append(f'{identifier}_REV="{source.revision}"')
        if source.patch_revision is not None:
            lines.append(f'{identifier}_PATCH_REV="{source.patch_revision}"')

    repo_var_lines = []
    used_repo_vars: set[str] = set()
    uses_chromium_mirror = False
    for identifier, source in sorted(identifiers.items()):
        repos = [source.repository]
        if source.patch_repository is not None:
            repos.append(source.patch_repository)
        for repo in repos:
            if repo in REPOSITORY_VARIABLES:
                var_name = REPOSITORY_VARIABLES[repo]
                if var_name not in used_repo_vars:
                    used_repo_vars.add(var_name)
                    if repo.startswith(CHROMIUM_MIRROR + "/"):
                        uses_chromium_mirror = True
                        suffix = repo.removeprefix(CHROMIUM_MIRROR)
                        repo_var_lines.append(
                            f'{var_name}="${{CHROMIUM_MIRROR}}{suffix}"'
                        )
                    else:
                        repo_var_lines.append(f'{var_name}="{repo}"')

    path_var_lines = [
        'DART_PKG_DIR="flutter/third_party/dart/third_party/pkg"',
        'DART_TP_DIR="flutter/third_party/dart/third_party"',
        'VK_DEPS_DIR="flutter/third_party/vulkan-deps"',
    ]

    unpack_var_lines = []
    for identifier, source in sorted(identifiers.items()):
        var_name = unpack_source_variable(source)
        if var_name is not None:
            unpack_var_lines.append(f'{var_name}="{source.unpacked_source()}"')

    if repo_var_lines:
        lines.append("")
        if uses_chromium_mirror:
            lines.append(f'CHROMIUM_MIRROR="{CHROMIUM_MIRROR}"')
        lines.extend(sorted(repo_var_lines))

    lines.append("")
    lines.extend(path_var_lines)

    if unpack_var_lines:
        lines.append("")
        lines.extend(sorted(unpack_var_lines))

    def tree_sort_key(item: GitSource) -> tuple[int, str]:
        dest = item.destination.strip("/")
        return (dest.count("/"), dest)

    lines.extend(["", "FLUTTER_ENGINE_DEPENDENCY_TREES=("])
    for source in sorted(identifiers.values(), key=tree_sort_key):
        var_name = unpack_source_variable(source)
        unpack_src = (
            f"${{{var_name}}}"
            if var_name is not None
            else source.unpacked_source()
        )
        dest_src = format_tree_destination(source.destination)
        lines.append(f'\t"{unpack_src}|{dest_src}"')
    lines.extend([")", "", 'SRC_URI="'])
    engine_archive = (
        "	https://github.com/flutter/flutter/archive/"
        + "${FLUTTER_ENGINE_REV}.tar.gz"
    )
    lines.append(engine_archive)
    lines.append("\t\t-> ${P}.tar.gz")
    for identifier, source in sorted(identifiers.items()):
        repo_expr = (
            f"${{{REPOSITORY_VARIABLES[source.repository]}}}"
            if source.repository in REPOSITORY_VARIABLES
            else source.repository
        )
        lines.append(
            f"\t{repo_expr}/archive/${{{identifier}_REV}}.tar.gz"
        )
        lines.append(f"\t\t-> {source.filename}")
        if (
            source.archive_kind == "github+gitiles-patch"
            and source.patch_repository is not None
            and source.patch_revision is not None
            and source.patch_filename is not None
        ):
            patch_expr = (
                f"${{{REPOSITORY_VARIABLES[source.patch_repository]}}}"
                if source.patch_repository in REPOSITORY_VARIABLES
                else source.patch_repository
            )
            lines.append(
                f"\t{patch_expr}/+/${{{identifier}_PATCH_REV}}"
                "%5E%21?format=TEXT"
            )
            lines.append(f"\t\t-> {source.patch_filename}")
    lines.extend(['"', END])
    too_long = [
        (index, line)
        for index, line in enumerate(lines, 1)
        if len(line.expandtabs(8)) > 80 or len(line.expandtabs(4)) > 80
    ]
    if too_long:
        raise ValueError(f"generated lines exceed 80 columns: {too_long}")
    return "\n".join(lines)


def obtain_deps(
    deps_path_arg: Path | None,
) -> tuple[Path, tempfile.TemporaryDirectory[str] | None]:
    if deps_path_arg is not None:
        return deps_path_arg, None

    temporary = tempfile.TemporaryDirectory(prefix="flutter-deps-")
    deps_path = Path(temporary.name) / "DEPS"
    urllib.request.urlretrieve(DEPS_URL, deps_path)
    return deps_path, temporary


def apply_release_identity(text: str, release: FlutterReleaseSpec) -> str:
    """Synchronize Engine source identity outside the generated DEPS block."""
    replacement, count = re.subn(
        r'^FLUTTER_ENGINE_REV="[^"]*"$',
        f'FLUTTER_ENGINE_REV="{release.engine_revision}"',
        text,
        flags=re.MULTILINE,
    )
    if count != 1:
        raise ValueError(
            "expected one Flutter Engine revision outside generated DEPS, "
            f"found {count}"
        )
    lower_dart, upper_dart = dart_compatibility_bounds(
        release.dart_sdk_version, release.host_dart_constraint
    )
    replacement, dart_count = re.subn(
        r'^\t(?:>=)?virtual/dart(?:-[^\s]+)?(?:\n\t<virtual/dart-[^\s]+)?$',
        f'\t>=virtual/dart-{lower_dart}\n\t<virtual/dart-{upper_dart}',
        replacement,
        flags=re.MULTILINE,
    )
    if dart_count != 1:
        raise ValueError(
            "expected one virtual/dart BDEPEND atom in Flutter Engine ebuild, "
            f"found {dart_count}"
        )
    return replacement


def install_gitiles_shaderc_unpack(ebuild: str, generated: str) -> str:
    """Skip .patch.b64 in src_unpack and apply deterministic patches."""
    names = ("SHADERC", "SWIFTSHADER", "VK_GLSLANG")
    active = [
        name for name in names
        if f"${{{name}_PATCH_REV}}%5E%21?format=TEXT" in generated
    ]
    if not active:
        return ebuild
    unpack_orig = "src_unpack() {\n\tdefault\n"
    unpack_repl = (
        "src_unpack() {\n"
        "\t# Gitiles patch files are decoded in src_prepare, not unpacked.\n"
        "\tlocal archive\n"
        "\tfor archive in ${A}; do\n"
        "\t\tcase ${archive} in\n"
        "\t\t\t*.patch.b64) continue ;;\n"
        "\t\tesac\n"
        '\t\tunpack "${archive}" || die\n'
        "\tdone\n"
    )
    result = ebuild
    if unpack_orig in result:
        result = result.replace(unpack_orig, unpack_repl, 1)
    elif unpack_repl not in result:
        raise ValueError("unexpected Flutter Engine src_unpack template")

    prepare_orig = "src_prepare() {\n\tdefault\n"
    patch_lines = [
        "src_prepare() {",
        "\t# Apply deterministic Gitiles fork commits onto GitHub bases.",
        "\tlocal p",
    ]
    dest_map = {
        "SHADERC": ("shaderc", "flutter/third_party/shaderc"),
        "SWIFTSHADER": ("swiftshader", "flutter/third_party/swiftshader"),
        "VK_GLSLANG": ("vk-glslang", '"${VK_DEPS_DIR}/glslang/src"'),
    }
    for name in active:
        label, target_dir = dest_map[name]
        patch_lines.extend([
            f'\tp="flutter-dep-{label}-${{{name}_PATCH_REV:0:8}}.patch.b64"',
            f'\tbase64 -d "${{DISTDIR}}/${{p}}" > "${{T}}/{label}.patch"'
            " || die",
            f"\tpushd {target_dir} >/dev/null || die",
            f'\tgit apply "${{T}}/{label}.patch" || die',
            "\tpopd >/dev/null || die",
        ])
    patch_lines.extend(["", "\tdefault\n"])
    prepare_repl = "\n".join(patch_lines)
    if prepare_orig in result:
        result = result.replace(prepare_orig, prepare_repl, 1)
    elif prepare_repl not in result:
        raise ValueError("unexpected Flutter Engine src_prepare template")
    return result


def install_optional_const_finder(
    ebuild: str, flutter_version: str | None = None
) -> str:
    """Guard const_finder.dart.snapshot install for Flutter 3.50+ releases."""
    version = FLUTTER_VERSION if flutter_version is None else flutter_version
    if not reviewed_flutter_350_release(version):
        return ebuild
    guard = "if [[ -f flutter/tools/const_finder/BUILD.gn ]]; then"
    if guard in ebuild:
        return ebuild
    target = "\tdoins out/host_debug/gen/const_finder.dart.snapshot\n"
    if target not in ebuild:
        return ebuild
    replacement = (
        f"\t{guard}\n"
        "\t\tdoins out/host_debug/gen/const_finder.dart.snapshot\n"
        "\tfi\n"
    )
    return ebuild.replace(target, replacement, 1)


def install_engine_version_exports(
    ebuild: str, flutter_version: str | None = None
) -> str:
    """Export Engine, Skia, and Dart revisions before gn."""
    version = FLUTTER_VERSION if flutter_version is None else flutter_version
    if not reviewed_flutter_350_release(version):
        return ebuild
    marker = 'export FLUTTER_ENGINE_VERSION="${FLUTTER_ENGINE_REV}"'
    if marker in ebuild:
        return ebuild
    anchor = (
        "src_configure() {\n"
        "\ttc-export AR CC CXX NM RANLIB READELF STRIP\n"
    )
    if anchor not in ebuild:
        return ebuild
    exports = (
        '\texport FLUTTER_ENGINE_VERSION="${FLUTTER_ENGINE_REV}"\n'
        '\texport FLUTTER_CONTENT_HASH="${FLUTTER_ENGINE_REV}"\n'
        '\texport SKIA_VERSION="${SKIA_REV}"\n'
        '\texport DART_VERSION="${SDK_REV}"\n'
    )
    return ebuild.replace(anchor, anchor + exports, 1)


def update_ebuild(
    generated: str, check: bool, release: FlutterReleaseSpec | None = None,
) -> int:
    if release:
        ver = re.escape(release.base_version)
        expected = rf"flutter-engine-{ver}(?:-r\d+)?\.ebuild"
        if not re.fullmatch(expected, EBUILD.name):
            raise ValueError(
                f"release {release.version} must update an ebuild for "
                f"{release.base_version}, not {EBUILD.name}"
            )
    existing = EBUILD.read_text()
    pattern = re.compile(
        rf"^{re.escape(BEGIN)}$.*?^{re.escape(END)}$",
        re.MULTILINE | re.DOTALL,
    )
    replacement, count = pattern.subn(generated, existing)
    if count != 1:
        raise ValueError(
            f"expected one generated block in {EBUILD}, found {count}"
        )
    if release is not None:
        replacement = apply_release_identity(replacement, release)
    replacement = install_gitiles_shaderc_unpack(replacement, generated)
    target_version = (
        release.version if release is not None else FLUTTER_VERSION
    )
    replacement = install_optional_const_finder(replacement, target_version)
    replacement = install_engine_version_exports(replacement, target_version)
    if replacement == existing:
        return 0
    if check:
        print(
            f"{EBUILD} is not synchronized with Flutter "
            f"{release.version if release else FLUTTER_VERSION} DEPS",
            file=sys.stderr,
        )
        return 1
    EBUILD.write_text(replacement)
    return 0


def main() -> int:
    global FLUTTER_VERSION, FLUTTER_ENGINE_REV, DART_REVISION, DEPS_URL, EBUILD

    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--deps", type=Path)
    parser.add_argument("--version", type=str, help="Target Flutter version")
    parser.add_argument(
        "--engine-revision", type=str, help="Target Flutter Engine revision"
    )
    parser.add_argument(
        "--dart-revision", type=str, help="Target Dart SDK revision for Engine"
    )
    parser.add_argument("--ebuild", type=Path, help="Path to ebuild to modify")
    parser.add_argument(
        "--release-spec", type=Path,
        help="Validated Flutter release JSON shared with the Flutter generator",
    )
    args = parser.parse_args()

    release = (
        FlutterReleaseSpec.read(args.release_spec)
        if args.release_spec else None
    )
    if release and any((
        args.version, args.engine_revision, args.dart_revision,
    )):
        parser.error(
            "--release-spec cannot be combined with release identity flags"
        )

    if release:
        FLUTTER_VERSION = release.version
        FLUTTER_ENGINE_REV = release.engine_revision
        DART_REVISION = release.dart_revision
    elif args.version:
        FLUTTER_VERSION = args.version
    if args.engine_revision:
        FLUTTER_ENGINE_REV = args.engine_revision
    if args.dart_revision:
        DART_REVISION = args.dart_revision

    if release or args.version or args.engine_revision:
        DEPS_URL = (
            f"https://raw.githubusercontent.com/flutter/flutter/"
            f"{FLUTTER_ENGINE_REV}/DEPS"
        )

    if args.ebuild:
        EBUILD = args.ebuild
    elif args.version or release:
        EBUILD = (
            Path(__file__).parents[1]
            / "dev-libs"
            / "flutter-engine"
            / f"flutter-engine-{FLUTTER_VERSION}.ebuild"
        )

    deps_path, temporary = obtain_deps(args.deps)
    try:
        if not EBUILD.exists():
            print(render(deps_path))
            return 0
        return update_ebuild(render(deps_path), args.check, release)
    finally:
        if temporary is not None:
            temporary.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
