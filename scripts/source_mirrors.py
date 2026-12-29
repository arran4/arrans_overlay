#!/usr/bin/env python3
"""Shared upstream Git mirror mappings and distfile naming helpers.

Both Dart and Flutter Engine source ebuild generators normalize googlesource
repositories to content-addressed GitHub mirrors with deterministic archives
and shared collision-free distfile filenames.
"""

from __future__ import annotations

CHROMIUM_MIRROR = "https://github.com/chromium-full-mirror"

BASE_EXTERNAL_GITHUB_PREFIXES = (
    "https://chromium.googlesource.com/external/github.com/",
    "https://dart.googlesource.com/external/github.com/",
)

SKIA_EXTERNAL_GITHUB_PREFIX = (
    "https://skia.googlesource.com/external/github.com/"
)

SHARED_GIT_MIRRORS = {
    "https://boringssl.googlesource.com/boringssl": (
        "https://github.com/google/boringssl"
    ),
    "https://chromium.googlesource.com/angle/angle": (
        "https://github.com/google/angle"
    ),
    "https://chromium.googlesource.com/chromium/deps/icu": (
        f"{CHROMIUM_MIRROR}/chromium_deps_icu"
    ),
    "https://chromium.googlesource.com/chromium/src/third_party/zlib": (
        "https://github.com/gsource-mirror/chromium-src-third_party-zlib"
    ),
    "https://chromium.googlesource.com/webm/libwebp": (
        "https://github.com/webmproject/libwebp"
    ),
    "https://dart.googlesource.com/protobuf": (
        "https://github.com/google/protobuf.dart"
    ),
    "https://dart.googlesource.com/sync_http": (
        "https://github.com/google/sync_http.dart"
    ),
    "https://dart.googlesource.com/webcore": (
        "https://github.com/dart-archive/webcore"
    ),
    "https://flutter.googlesource.com/third_party/angle": (
        "https://github.com/google/angle"
    ),
    "https://flutter.googlesource.com/third_party/freetype2": (
        "https://github.com/freetype/freetype"
    ),
    "https://flutter.googlesource.com/third_party/harfbuzz": (
        "https://github.com/harfbuzz/harfbuzz"
    ),
    "https://flutter.googlesource.com/third_party/inja": (
        "https://github.com/pantor/inja"
    ),
    "https://flutter.googlesource.com/third_party/json": (
        "https://github.com/nlohmann/json"
    ),
    "https://flutter.googlesource.com/third_party/libjpeg-turbo": (
        "https://github.com/libjpeg-turbo/libjpeg-turbo"
    ),
    "https://flutter.googlesource.com/third_party/libpng": (
        "https://github.com/pnggroup/libpng"
    ),
    "https://flutter.googlesource.com/third_party/libtess2": (
        "https://github.com/memononen/libtess2"
    ),
    "https://skia.googlesource.com/skia": "https://github.com/google/skia",
    "https://swiftshader.googlesource.com/SwiftShader": (
        "https://github.com/google/swiftshader"
    ),
}

CHROMIUM_ABSEIL_UPSTREAM = (
    "https://chromium.googlesource.com/chromium/src/third_party/abseil-cpp"
)
CHROMIUM_ABSEIL_MIRROR = (
    f"{CHROMIUM_MIRROR}/chromium_src_third_party_abseil-cpp"
)
CHROMIUM_ICU_MIRROR = f"{CHROMIUM_MIRROR}/chromium_deps_icu"


def resolve_stable_github_repository(
    repository: str,
    *,
    use_chromium_abseil_mirror: bool = True,
    allow_skia_external: bool = True,
) -> str:
    """Return a content-addressed GitHub mirror with stable archive bytes."""
    prefixes = BASE_EXTERNAL_GITHUB_PREFIXES
    if allow_skia_external:
        prefixes = (*prefixes, SKIA_EXTERNAL_GITHUB_PREFIX)
    for prefix in prefixes:
        if repository.startswith(prefix):
            return "https://github.com/" + repository.removeprefix(prefix)

    if repository == CHROMIUM_ABSEIL_UPSTREAM:
        if use_chromium_abseil_mirror:
            return CHROMIUM_ABSEIL_MIRROR
        return "https://github.com/abseil/abseil-cpp"

    if repository in SHARED_GIT_MIRRORS:
        return SHARED_GIT_MIRRORS[repository]

    dart_prefix = "https://dart.googlesource.com/"
    if repository.startswith(dart_prefix):
        return "https://github.com/dart-lang/" + repository.removeprefix(
            dart_prefix
        )

    raise ValueError(f"no stable archive mirror for {repository}")


def collision_free_distfile_name(
    repository: str,
    identifier: str,
    revision: str,
    *,
    default_prefix: str,
    shared_dart_names: tuple[str, ...] = (
        "BORINGSSL",
        "DEVTOOLS_SHARED",
        "ICU",
        "ZLIB",
    ),
) -> str:
    """Return a distfile archive filename that avoids mirror collisions."""
    if repository == CHROMIUM_ICU_MIRROR:
        return f"dart-dep-chromium-icu-{revision[:8]}.tar.gz"
    if repository == CHROMIUM_ABSEIL_MIRROR:
        return f"flutter-dep-chromium-abseil-cpp-{revision[:8]}.tar.gz"
    if (
        default_prefix == "flutter-dep"
        and (identifier.startswith("DART_") or identifier in shared_dart_names)
    ):
        dist_prefix = f"dart-dep-{identifier.lower().replace('_', '-')}"
    else:
        dist_prefix = f"{default_prefix}-{identifier.lower().replace('_', '-')}"
    return f"{dist_prefix}-{revision[:8]}.tar.gz"
