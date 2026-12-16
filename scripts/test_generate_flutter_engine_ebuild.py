import importlib.util
from pathlib import Path

from ebuild_test_support import latest_versioned_ebuild
import sys
import unittest

GENERATOR = Path(__file__).with_name("generate_flutter_engine_ebuild.py")
EBUILD = latest_versioned_ebuild(
    Path(__file__).parents[1] / "dev-libs" / "flutter-engine"
)
SPEC = importlib.util.spec_from_file_location(
    "flutter_engine_ebuild_generator", GENERATOR
)
assert SPEC is not None and SPEC.loader is not None
generator = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = generator
SPEC.loader.exec_module(generator)


class ReviewedExclusionTest(unittest.TestCase):
    def test_unchanged_reviewed_cipd_exclusion_succeeds(self):
        dependency = {
            "packages": [
                {
                    "package": "gn/gn/${{platform}}",
                    "version": (
                        "git_revision:"
                        "81b24e01531ecf0eff12ec9359a555ec3944ec4e"
                    ),
                }
            ],
            "dep_type": "cipd",
        }

        reason = generator.validate_reviewed_exclusion(
            "engine/src/flutter/third_party/gn", dependency
        )

        self.assertEqual(reason, "provided by dev-build/gn")

    def test_flutter_3_50_clang_is_still_excluded_with_system_gcc(self):
        dependency = {
            "packages": [{
                "package": "fuchsia/third_party/clang/linux-amd64",
                "version": "git_revision:07d67299a15ce03b053736e2d31a668ee0576987",
            }],
            "condition": 'host_os == "linux" or host_os == "mac"',
            "dep_type": "cipd",
        }
        destination = "engine/src/flutter/buildtools/linux-x64/clang"
        reviews = generator.reviewed_exclusions_for_flutter_version(
            "3.50.0", generator.REVIEWED_EXCLUSIONS
        )
        self.assertEqual(
            generator.validate_reviewed_exclusion(destination, dependency, reviews),
            "system GCC selected by --no-clang",
        )
        dependency["packages"][0]["version"] = "git_revision:80743bd43fd5b38fedc503308e7a652e23d3ec93"
        with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
            generator.validate_reviewed_exclusion(destination, dependency, reviews)
        baseline = generator.reviewed_exclusions_for_flutter_version(
            "3.47.8", generator.REVIEWED_EXCLUSIONS
        )
        self.assertEqual(
            generator.validate_reviewed_exclusion(destination, dependency, baseline),
            "system GCC selected by --no-clang",
        )
        with self.assertRaisesRegex(ValueError, "unreviewed Clang seed"):
            generator.reviewed_exclusions_for_flutter_version(
                "3.48.0", generator.REVIEWED_EXCLUSIONS
            )
        modern = generator.reviewed_exclusions_for_flutter_version(
            "3.51.0", generator.REVIEWED_EXCLUSIONS
        )
        bumped = {
            "packages": [{
                "package": "fuchsia/third_party/clang/linux-amd64",
                "version": "git_revision:" + "1" * 40,
            }],
            "condition": 'host_os == "linux" or host_os == "mac"',
            "dep_type": "cipd",
        }
        self.assertEqual(
            generator.validate_reviewed_exclusion(
                destination, bumped, modern, exact_revision=False
            ),
            "system GCC selected by --no-clang",
        )
        bumped["condition"] = "host_os == 'win'"
        with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
            generator.validate_reviewed_exclusion(
                destination, bumped, modern, exact_revision=False
            )

    def test_flutter_350_reviews_do_not_mutate_347_source_graph(self):
        original = generator.REVIEWED_EXCLUSIONS.copy()
        baseline = generator.reviewed_exclusions_for_flutter_version(
            "3.47.8", generator.REVIEWED_EXCLUSIONS
        )
        changed = generator.reviewed_exclusions_for_flutter_version(
            "3.50.0", generator.REVIEWED_EXCLUSIONS
        )
        self.assertEqual(original, generator.REVIEWED_EXCLUSIONS)
        self.assertEqual(original, baseline)
        self.assertEqual(
            set(original) - {
                "engine/src/flutter/third_party/icu",
                "engine/src/flutter/third_party/re2",
            },
            set(changed),
        )
        self.assertNotIn("engine/src/flutter/third_party/icu", changed)
        self.assertNotIn("engine/src/flutter/third_party/re2", changed)
        for destination, (identity, reason) in changed.items():
            with self.subTest(destination=destination):
                self.assertEqual(reason, original[destination][1])
                old = original[destination][0]
                self.assertEqual(identity.dep_type, old.dep_type)
                self.assertEqual(identity.repository, old.repository)
                self.assertEqual(identity.condition, old.condition)
                if destination in generator.REVIEWED_FLUTTER_350_REVISIONS:
                    self.assertNotEqual(identity, old)
                else:
                    self.assertEqual(identity, old)

    def test_flutter_350_uses_exact_gitiles_shaderc_fork(self):
        url = (
            "https://flutter.googlesource.com/third_party/shaderc"
            "@70b1130380fcbf1d1e9719ee78ba7202a5161424"
        )
        from unittest import mock
        for version in ("3.50.0", "3.50.1", "3.50.2"):
            with mock.patch.object(generator, "FLUTTER_VERSION", version):
                source = generator.git_source(
                    "engine/src/flutter/third_party/shaderc", url
                )
                self.assertEqual(source.archive_kind, "github+gitiles-patch")
                self.assertEqual(source.identifier, "SHADERC")
                self.assertEqual(
                    source.unpacked_source(), "shaderc-${SHADERC_REV}"
                )
                self.assertEqual(
                    source.repository, "https://github.com/google/shaderc"
                )
                self.assertEqual(
                    source.revision, "0c40fcc31d5cf56fba33bff0b1d469c344139cd8"
                )
                self.assertEqual(
                    source.patch_repository,
                    "https://flutter.googlesource.com/third_party/shaderc",
                )
                self.assertEqual(
                    source.patch_revision,
                    "70b1130380fcbf1d1e9719ee78ba7202a5161424",
                )
                self.assertEqual(
                    source.patch_filename, "flutter-dep-shaderc-70b11303.patch.b64"
                )
                swiftshader = generator.git_source(
                    "engine/src/flutter/third_party/swiftshader",
                    "https://flutter.googlesource.com/third_party/"
                    "swiftshader.git@1be9f83618f8ba258431c0c13d7a083eb193df11",
                )
                self.assertEqual(
                    swiftshader.archive_kind, "github+gitiles-patch"
                )
                self.assertEqual(swiftshader.identifier, "SWIFTSHADER")
                self.assertEqual(
                    swiftshader.unpacked_source(),
                    "swiftshader-${SWIFTSHADER_REV}",
                )
                self.assertEqual(
                    swiftshader.repository,
                    "https://github.com/google/swiftshader",
                )
                self.assertEqual(
                    swiftshader.patch_revision,
                    "1be9f83618f8ba258431c0c13d7a083eb193df11",
                )
                glslang = generator.git_source(
                    "engine/src/flutter/third_party/vulkan-deps/glslang/src",
                    "https://flutter.googlesource.com/third_party/glslang"
                    "@fdbdca9263a4c09dbfb4a51c76e3e9d9f52bc504",
                )
                self.assertEqual(glslang.archive_kind, "github+gitiles-patch")
                self.assertEqual(glslang.identifier, "VK_GLSLANG")
                self.assertEqual(
                    glslang.unpacked_source(), "glslang-${VK_GLSLANG_REV}"
                )
                self.assertEqual(
                    glslang.repository, "https://github.com/KhronosGroup/glslang"
                )
                self.assertEqual(
                    glslang.patch_revision,
                    "fdbdca9263a4c09dbfb4a51c76e3e9d9f52bc504",
                )
                with self.assertRaisesRegex(ValueError, "unreviewed"):
                    generator.git_source(
                        "engine/src/flutter/third_party/vulkan-deps/glslang/src",
                        "https://flutter.googlesource.com/third_party/glslang"
                        "@0000000000000000000000000000000000000000",
                    )
                with self.assertRaisesRegex(ValueError, "unreviewed"):
                    generator.git_source(
                        "engine/src/flutter/third_party/shaderc",
                        url.replace("70b11303", "00000000"),
                    )

    def test_flutter_350_patch_exclusions_are_still_exact(self):
        expected = generator.reviewed_exclusions_for_flutter_version(
            "3.50.0", generator.REVIEWED_EXCLUSIONS
        )
        for version in ("3.50.1", "3.50.2"):
            with self.subTest(version=version):
                self.assertEqual(
                    generator.reviewed_exclusions_for_flutter_version(
                        version, generator.REVIEWED_EXCLUSIONS
                    ), expected,
                )

    def test_flutter_347_git_sources_remain_generic(self):
        from unittest import mock

        destination = "engine/src/flutter/third_party/shaderc"
        upstream = (
            "https://chromium.googlesource.com/external/"
            "github.com/google/shaderc@" + "a" * 40
        )
        with mock.patch.object(generator, "FLUTTER_VERSION", "3.47.8"):
            source = generator.git_source(destination, upstream)
            abseil = generator.git_source(
                "engine/src/third_party/abseil-cpp",
                "https://chromium.googlesource.com/chromium/src/third_party/"
                "abseil-cpp@" + "b" * 40,
            )
        self.assertEqual(source.archive_kind, "github")
        self.assertEqual(source.repository, "https://github.com/google/shaderc")
        self.assertEqual(source.identifier, "SHADERC")
        self.assertEqual(abseil.repository, "https://github.com/abseil/abseil-cpp")
        self.assertEqual(abseil.filename, f"flutter-dep-abseil-cpp-{'b' * 8}.tar.gz")

    def test_flutter_350_chromium_mirror_sources_avoid_distfile_collisions(self):
        from unittest import mock

        with mock.patch.object(generator, "FLUTTER_VERSION", "3.50.2"):
            icu = generator.git_source(
                "engine/src/flutter/third_party/icu",
                "https://chromium.googlesource.com/chromium/deps/icu.git"
                "@5aa526207171ecadf31597f0980a7b7ad8872f33",
            )
            abseil = generator.git_source(
                "engine/src/third_party/abseil-cpp",
                "https://chromium.googlesource.com/chromium/src/third_party/"
                "abseil-cpp@ff6e8ce3e932c16cebd1611c8fc42c45080a0e55",
            )
        self.assertEqual(
            icu.repository,
            "https://github.com/chromium-full-mirror/chromium_deps_icu",
        )
        self.assertEqual(icu.filename, "dart-dep-chromium-icu-5aa52620.tar.gz")
        self.assertEqual(
            icu.unpacked_source(), "chromium_deps_icu-${ICU_REV}"
        )
        self.assertEqual(
            abseil.repository,
            "https://github.com/chromium-full-mirror/"
            "chromium_src_third_party_abseil-cpp",
        )
        self.assertEqual(
            abseil.filename, "flutter-dep-chromium-abseil-cpp-ff6e8ce3.tar.gz"
        )
        self.assertEqual(
            generator.unpack_source_variable(abseil), "ABSEIL_CPP_SRC"
        )

    def test_flutter_350_fork_identity_changes_fail_closed(self):
        from unittest import mock

        cases = (
            (
                "engine/src/flutter/third_party/shaderc",
                "https://flutter.googlesource.com/third_party/shaderc",
                "70b1130380fcbf1d1e9719ee78ba7202a5161424",
            ),
            (
                "engine/src/flutter/third_party/swiftshader",
                "https://flutter.googlesource.com/third_party/swiftshader.git",
                "1be9f83618f8ba258431c0c13d7a083eb193df11",
            ),
            (
                "engine/src/flutter/third_party/vulkan-deps/glslang/src",
                "https://flutter.googlesource.com/third_party/glslang",
                "fdbdca9263a4c09dbfb4a51c76e3e9d9f52bc504",
            ),
        )
        for version in ("3.50.0", "3.50.1", "3.50.2"):
            with mock.patch.object(generator, "FLUTTER_VERSION", version):
                for destination, repository, revision in cases:
                    with self.subTest(version=version, destination=destination):
                        with self.assertRaisesRegex(ValueError, "unreviewed"):
                            generator.git_source(
                                destination, repository + "@" + "0" * 40
                            )
                        with self.assertRaisesRegex(ValueError, "unreviewed"):
                            generator.git_source(
                                destination,
                                repository.replace("flutter.googlesource.com",
                                                   "other.googlesource.com")
                                + "@" + revision,
                            )

    def test_vulkan_children_derived_from_active_deps(self):
        parent = "engine/src/flutter/third_party/vulkan-deps"
        legacy = [(parent, "legacy parent")]
        explicit = [
            ("engine/src/" + destination, revision)
            for _ident, _repo, revision, destination
            in generator.VULKAN_DEPS_SUBPACKAGES
        ]
        self.assertFalse(
            generator.uses_explicit_vulkan_subpackages(legacy)
        )
        with self.assertRaisesRegex(ValueError, "requires explicit Vulkan"):
            generator.uses_explicit_vulkan_subpackages(
                legacy, require_explicit=True
            )
        self.assertTrue(
            generator.uses_explicit_vulkan_subpackages(legacy + explicit)
        )
        with self.assertRaisesRegex(ValueError, "unreviewed explicit Vulkan"):
            generator.uses_explicit_vulkan_subpackages(
                legacy + explicit[:-1]
            )
        with self.assertRaisesRegex(ValueError, "unreviewed explicit Vulkan"):
            generator.uses_explicit_vulkan_subpackages(
                legacy + explicit + [(parent + "/unexpected/src", "x")]
            )

    def test_gitiles_source_unpack_isolated_and_idempotent(self):
        basic = (
            "src_unpack() {\n\tdefault\n\n\t# existing moves\n}\n\n"
            "src_prepare() {\n\tdefault\n\n\t# existing prep\n}\n"
        )
        block = (
            "SRC_URI=\"\n"
            "\t${SHADERC_GIT}/+/${SHADERC_PATCH_REV}%5E%21?format=TEXT\n"
            "\t${SWIFTSHADER_GIT}/+/${SWIFTSHADER_PATCH_REV}%5E%21?format=TEXT\n"
            "\t${FLUTTER_GLSLANG_GIT}/+/${VK_GLSLANG_PATCH_REV}%5E%21?format=TEXT\n\""
        )
        modified = generator.install_gitiles_shaderc_unpack(basic, block)
        self.assertIn("for archive in ${A}; do", modified)
        self.assertIn("*.patch.b64) continue ;;", modified)
        self.assertIn("unpack \"${archive}\"", modified)
        self.assertIn("base64 -d", modified)
        self.assertIn('git apply "${T}/shaderc.patch" || die', modified)
        self.assertIn('git apply "${T}/swiftshader.patch" || die', modified)
        self.assertIn('git apply "${T}/vk-glslang.patch" || die', modified)
        self.assertIn(
            "flutter-dep-shaderc-${SHADERC_PATCH_REV:0:8}.patch.b64", modified
        )
        self.assertLess(
            modified.index("git apply"), modified.index("\tdefault\n")
        )
        self.assertEqual(
            generator.install_gitiles_shaderc_unpack(modified, block),
            modified,
        )
        self.assertEqual(
            generator.install_gitiles_shaderc_unpack(basic, ""),
            basic,
        )

    def test_optional_const_finder_install_for_350_and_idempotent(self):
        sample = (
            "\tdoins out/host_debug/icudtl.dat\n"
            "\tdoins out/host_debug/gen/const_finder.dart.snapshot\n"
            "\tdoins out/host_debug/gen/flutter/lib/snapshot/isolate_snapshot.bin\n"
        )
        self.assertEqual(
            generator.install_optional_const_finder(sample, "3.47.8"),
            sample,
        )
        updated = generator.install_optional_const_finder(sample, "3.50.2")
        self.assertIn(
            "\tif [[ -f flutter/tools/const_finder/BUILD.gn ]]; then\n"
            "\t\tdoins out/host_debug/gen/const_finder.dart.snapshot\n"
            "\tfi\n",
            updated,
        )
        self.assertEqual(
            generator.install_optional_const_finder(updated, "3.50.2"),
            updated,
        )

    def test_engine_version_exports_for_350_and_idempotent(self):
        sample = (
            "src_configure() {\n"
            "\ttc-export AR CC CXX NM RANLIB READELF STRIP\n\n"
            "\tpython3 flutter/tools/gn\n"
            "}\n"
        )
        self.assertEqual(
            generator.install_engine_version_exports(sample, "3.47.8"),
            sample,
        )
        updated = generator.install_engine_version_exports(sample, "3.50.2")
        self.assertIn('export FLUTTER_ENGINE_VERSION="${FLUTTER_ENGINE_REV}"', updated)
        self.assertIn('export DART_VERSION="${SDK_REV}"', updated)
        self.assertEqual(
            generator.install_engine_version_exports(updated, "3.50.2"),
            updated,
        )

    def test_unchanged_reviewed_git_exclusion_succeeds(self):
        dependency = {
            "url": (
                "https://chromium.googlesource.com/external/github.com/google/"
                "googletest@e9907112b47255d50b4d343e7e2160bce8dc85d1"
            ),
            "dep_type": "git",
        }

        reason = generator.validate_reviewed_exclusion(
            "engine/src/flutter/third_party/googletest", dependency
        )

        self.assertEqual(reason, "unit tests only; --no-enable-unittests")

    def test_unbundled_libraries_reviewed_and_excluded(self):
        unbundled = [
            "engine/src/flutter/third_party/angle",
            "engine/src/flutter/third_party/freetype2",
            "engine/src/flutter/third_party/libjpeg-turbo/src",
            "engine/src/flutter/third_party/libpng",
            "engine/src/flutter/third_party/libtess2",
            "engine/src/flutter/third_party/rapidjson",
        ]
        for dest in unbundled:
            self.assertIn(dest, generator.REVIEWED_EXCLUSIONS)
            _, reason = generator.REVIEWED_EXCLUSIONS[dest]
            self.assertTrue(
                "unbundled" in reason
                or "system GLES" in reason
                or "provided by dev-libs/rapidjson" in reason,
                f"unexpected reason for {dest}: {reason}",
            )

    def test_changed_cipd_version_fails(self):
        dependency = {
            "packages": [
                {
                    "package": "gn/gn/${{platform}}",
                    "version": "git_revision:" + "9" * 40,
                }
            ],
            "dep_type": "cipd",
        }

        with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
            generator.validate_reviewed_exclusion(
                "engine/src/flutter/third_party/gn", dependency
            )

    def test_changed_cipd_package_fails(self):
        dependency = {
            "packages": [
                {
                    "package": "gn/gn/other-platform",
                    "version": (
                        "git_revision:"
                        "81b24e01531ecf0eff12ec9359a555ec3944ec4e"
                    ),
                }
            ],
            "dep_type": "cipd",
        }

        with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
            generator.validate_reviewed_exclusion(
                "engine/src/flutter/third_party/gn", dependency
            )

    def test_changed_git_revision_fails(self):
        dependency = {
            "url": (
                "https://chromium.googlesource.com/external/github.com/google/"
                "googletest@" + "0" * 40
            ),
            "dep_type": "git",
        }

        with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
            generator.validate_reviewed_exclusion(
                "engine/src/flutter/third_party/googletest", dependency
            )

    def test_target_pinned_dart_sdk_revisions_are_exact_and_release_scoped(self):
        original = generator.DART_REVISION
        newer = "04bcd1036cdc799ac6564988f159ee454d42c822"
        reviews = generator.reviewed_exclusions_for_dart_revision(newer)
        for destination in (
            "engine/src/flutter/prebuilts/linux-arm64/dart-sdk",
            "engine/src/flutter/prebuilts/linux-x64/dart-sdk",
        ):
            expected, reason = reviews[destination]
            original_identity, original_reason = generator.REVIEWED_EXCLUSIONS[destination]
            self.assertEqual(reason, original_reason)
            self.assertEqual(expected.condition, original_identity.condition)
            self.assertEqual(expected.packages[0][0], original_identity.packages[0][0])
            self.assertEqual(
                expected.packages[0][1], f"git_revision:{newer}"
            )
            self.assertEqual(
                original_identity.packages[0][1], f"git_revision:{original}"
            )
            self.assertEqual(
                generator.validate_reviewed_exclusion(
                    destination,
                    {
                        "dep_type": "cipd",
                        "packages": [{
                            "package": expected.packages[0][0],
                            "version": expected.packages[0][1],
                        }],
                        "condition": expected.condition,
                    },
                    reviews,
                ),
                reason,
            )
            with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
                generator.validate_reviewed_exclusion(
                    destination,
                    {
                        "dep_type": "cipd",
                        "packages": [{
                            "package": expected.packages[0][0],
                            "version": f"git_revision:{original}",
                        }],
                        "condition": expected.condition,
                    },
                    reviews,
                )
            with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
                generator.validate_reviewed_exclusion(
                    destination,
                    {
                        "dep_type": "cipd",
                        "packages": [{
                            "package": "unexpected/dart-sdk",
                            "version": expected.packages[0][1],
                        }],
                        "condition": expected.condition,
                    },
                    reviews,
                )
            with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
                generator.validate_reviewed_exclusion(
                    destination,
                    {
                        "dep_type": "cipd",
                        "packages": [{
                            "package": expected.packages[0][0],
                            "version": expected.packages[0][1],
                        }],
                        "condition": "changed_condition",
                    },
                    reviews,
                )
        self.assertEqual(
            generator.reviewed_exclusions_for_dart_revision(original),
            generator.REVIEWED_EXCLUSIONS,
        )

    def test_invalid_dart_pin_rejected(self):
        for pin in ("", "git_revision:bad", "f" * 39, "g" * 40):
            with self.assertRaisesRegex(ValueError, "invalid pinned Dart revision"):
                generator.reviewed_exclusions_for_dart_revision(pin)

    def test_unreviewed_exclusion_fails(self):
        dependency = {
            "url": "https://example.com/repo@" + "a" * 40,
            "dep_type": "git",
        }

        with self.assertRaisesRegex(ValueError, "unreviewed DEPS exclusion"):
            generator.validate_reviewed_exclusion(
                "engine/src/flutter/third_party/unknown", dependency
            )


class RenderTest(unittest.TestCase):
    def setUp(self):
        scratch_dir = Path(
            "/home/user/.gemini/antigravity-cli/brain/"
            "78d7929b-833a-417f-bfb0-86c4aa9ad304/scratch"
        )
        self.scratch_deps = scratch_dir / "DEPS"

    def test_exclusion_audit_complete_and_accurate(self):
        if not self.scratch_deps.exists():
            self.skipTest("scratch/DEPS not available")
        namespace = generator.load_deps(self.scratch_deps)
        active = generator.active_dependencies(namespace)
        active_destinations = {dest for dest, _ in active}

        for dest, review in generator.REVIEWED_EXCLUSIONS.items():
            self.assertIn(
                dest,
                active_destinations,
                f"reviewed exclusion {dest} is not active in DEPS",
            )

    def test_icu_shared_with_dart(self):
        if not self.scratch_deps.exists():
            self.skipTest("scratch/DEPS not available")
        rendered = generator.render(self.scratch_deps)
        self.assertIn(
            'ICU_REV="a86a32e67b8d1384b33f8fa48c83a6079b86f8cd"',
            rendered,
        )
        self.assertIn("dart-dep-icu-a86a32e6.tar.gz", rendered)
        self.assertIn(
            '"chromium-icu-${ICU_REV}|flutter/third_party/icu"',
            rendered,
        )

    def test_unbundled_libraries_excluded_from_render(self):
        if not self.scratch_deps.exists():
            self.skipTest("scratch/DEPS not available")
        rendered = generator.render(self.scratch_deps)
        excluded_keys = [
            "ANGLE_REV",
            "FREETYPE2_REV",
            "LIBJPEG_TURBO_REV",
            "LIBPNG_REV",
            "LIBTESS2_REV",
        ]
        for key in excluded_keys:
            self.assertNotIn(key, rendered)

    def test_parent_dependency_trees_precede_subdirectories(self):
        if not self.scratch_deps.exists():
            self.skipTest("scratch/DEPS not available")
        rendered = generator.render(self.scratch_deps)
        tree_lines = []
        in_trees = False
        for line in rendered.splitlines():
            if line.strip() == "FLUTTER_ENGINE_DEPENDENCY_TREES=(":
                in_trees = True
                continue
            if in_trees:
                if line.strip() == ")":
                    break
                content = line.strip().strip('"')
                if "|" in content:
                    dest = content.split("|", 1)[1]
                    tree_lines.append(dest)

        self.assertTrue(
            tree_lines, "No dependency trees found in rendered output"
        )

        resolved = []
        for dest in tree_lines:
            res = (
                dest.replace(
                    "${DART_PKG_DIR}",
                    "flutter/third_party/dart/third_party/pkg",
                )
                .replace(
                    "${DART_TP_DIR}",
                    "flutter/third_party/dart/third_party",
                )
                .replace(
                    "${VK_DEPS_DIR}",
                    "flutter/third_party/vulkan-deps",
                )
            )
            resolved.append(res)

        for i, dest_i in enumerate(resolved):
            for j in range(i + 1, len(resolved)):
                dest_j = resolved[j]
                self.assertFalse(
                    dest_i.startswith(dest_j.rstrip("/") + "/"),
                    f"Parent directory {dest_j} appears after "
                    f"child directory {dest_i}",
                )

    def test_all_lines_under_80_columns(self):
        if not self.scratch_deps.exists():
            self.skipTest("scratch/DEPS not available")
        rendered = generator.render(self.scratch_deps)
        for tab_size in (4, 8):
            for index, line in enumerate(rendered.splitlines(), 1):
                expanded_len = len(line.expandtabs(tab_size))
                self.assertLessEqual(
                    expanded_len,
                    80,
                    f"Line {index} exceeds 80 cols ({expanded_len}) with "
                    f"tab_size={tab_size}: {line}",
                )

    def test_generator_script_lines_under_80_columns(self):
        script_text = GENERATOR.read_text()
        for tab_size in (4, 8):
            for index, line in enumerate(script_text.splitlines(), 1):
                expanded_len = len(line.expandtabs(tab_size))
                self.assertLessEqual(
                    expanded_len,
                    80,
                    f"Gen line {index} exceeds 80 cols ({expanded_len}) with "
                    f"tab_size={tab_size}: {line}",
                )

    def test_render_matches_ebuild_when_ebuild_exists(self):
        if not EBUILD.exists():
            self.skipTest(f"{EBUILD} does not exist yet")
        if not self.scratch_deps.exists():
            self.skipTest("scratch/DEPS not available")
        rendered = generator.render(self.scratch_deps)
        ebuild_text = EBUILD.read_text()
        self.assertIn(rendered, ebuild_text)

    def test_check_mode_returns_zero(self):
        if not EBUILD.exists() or not self.scratch_deps.exists():
            self.skipTest("Ebuild or DEPS missing")
        rendered = generator.render(self.scratch_deps)
        exit_code = generator.update_ebuild(rendered, check=True)
        self.assertEqual(exit_code, 0)


class ToolchainConfigurationTest(unittest.TestCase):
    def setUp(self):
        self.ebuild_text = EBUILD.read_text()
        self.patch = (
            EBUILD.parent
            / "files"
            / "flutter-engine-system-gcc-prefix-r1.patch"
        )
        self.patch_text = self.patch.read_text()

    def test_ebuild_omits_gcc_config_and_exports_portage_tools(self):
        self.assertNotIn(
            "gcc-config -B",
            self.ebuild_text,
            "ebuild must not derive tool paths from gcc-config -B",
        )
        self.assertIn(
            "tc-export AR CC CXX NM RANLIB READELF STRIP",
            self.ebuild_text,
            "ebuild must export Portage toolchain variables",
        )

    def test_ebuild_configures_individual_portage_tools(self):
        expected_gn_args = [
            '--gn-args="toolchain_prefix=\\"${CHOST}-\\""',
            '--gn-args="target_cc=\\"$(tc-getCC)\\""',
            '--gn-args="target_cxx=\\"$(tc-getCXX)\\""',
            '--gn-args="target_ar=\\"$(tc-getAR)\\""',
            '--gn-args="target_nm=\\"$(tc-getNM)\\""',
            '--gn-args="target_readelf=\\"$(tc-getREADELF)\\""',
            '--gn-args="target_ld=\\"$(tc-getCXX)\\""',
            '--gn-args="target_strip=\\"$(tc-getSTRIP)\\""',
        ]
        for arg in expected_gn_args:
            self.assertIn(arg, self.ebuild_text)

    def test_ebuild_validates_toolchain_in_src_configure(self):
        self.assertIn("gcc-bin.*/(ar|nm|readelf|strip)", self.ebuild_text)
        self.assertIn("missing generated ${ninja_file}", self.ebuild_text)
        self.assertIn("type -P", self.ebuild_text)

    def test_patch_declares_target_tools_and_fixes_prefixes(self):
        self.assertIn("target_ar = \"\"", self.patch_text)
        self.assertIn("target_cc = \"\"", self.patch_text)
        self.assertIn("target_cxx = \"\"", self.patch_text)
        self.assertIn("-no-canonical-prefixes", self.patch_text)
        self.assertIn("build/config/gcc/BUILD.gn", self.patch_text)
        self.assertIn("build/toolchain/linux/BUILD.gn", self.patch_text)

    def test_impeller_compiler_deps_materialized(self):
        self.assertNotIn(
            "engine/src/flutter/third_party/inja",
            generator.REVIEWED_EXCLUSIONS,
            "inja is required by impeller/compiler and must not be excluded",
        )
        self.assertNotIn(
            "engine/src/flutter/third_party/json",
            generator.REVIEWED_EXCLUSIONS,
            "json is required by inja/impeller and must not be excluded",
        )
        self.assertIn("flutter-dep-inja-", self.ebuild_text)
        self.assertIn("flutter-dep-json-", self.ebuild_text)
        self.assertIn(
            "inja-${INJA_REV}|flutter/third_party/inja",
            self.ebuild_text,
        )
        self.assertIn(
            "json-${JSON_REV}|flutter/third_party/json",
            self.ebuild_text,
        )

    def test_vulkan_memory_allocator_materialized(self):
        self.assertNotIn(
            "engine/src/flutter/third_party/vulkan_memory_allocator",
            generator.REVIEWED_EXCLUSIONS,
            "vulkan_memory_allocator is required by flutter_vma",
        )
        self.assertIn(
            "flutter-dep-vulkan-memory-allocator-",
            self.ebuild_text,
        )
        self.assertIn(
            "${VK_VMA_SRC}|flutter/third_party/vulkan_memory_allocator",
            self.ebuild_text,
        )

    def test_impeller_compiler_and_no_werror_patches_configured(self):
        compiler_patch = (
            EBUILD.parent
            / "files"
            / "flutter-engine-gcc-impeller-compiler-r1.patch"
        )
        werror_patch = (
            EBUILD.parent
            / "files"
            / "flutter-engine-gcc-no-werror-r1.patch"
        )
        dl_patch = (
            EBUILD.parent
            / "files"
            / "flutter-engine-gcc-display-list-r1.patch"
        )
        self.assertTrue(
            compiler_patch.exists(),
            "gcc-impeller-compiler patch must exist",
        )
        self.assertTrue(
            werror_patch.exists(),
            "gcc-no-werror patch must exist",
        )
        self.assertTrue(
            dl_patch.exists(),
            "gcc-display-list patch must exist",
        )
        compiler_text = compiler_patch.read_text()
        werror_text = werror_patch.read_text()
        dl_text = dl_patch.read_text()

        self.assertIn("reflector.cc", compiler_text)
        self.assertIn("location >= resources.size()", compiler_text)
        self.assertIn("runtime_stage_data.cc", compiler_text)
        self.assertIn("kTargetPlatformKey", compiler_text)
        self.assertIn("types.cc", compiler_text)
        self.assertIn("FML_UNREACHABLE()", compiler_text)

        self.assertIn("-Werror", werror_text)
        self.assertIn("cstring", werror_text)
        self.assertIn("build/config/compiler/BUILD.gn", werror_text)

        self.assertIn("dl_storage.h", dl_text)
        self.assertIn("dl_storage.cc", dl_text)
        self.assertIn("dl_vertices.h", dl_text)
        self.assertIn("dl_vertices.cc", dl_text)
        self.assertIn("#include <cstring>", dl_text)

        self.assertIn(
            "flutter-engine-gcc-impeller-compiler-r1.patch",
            self.ebuild_text,
        )
        self.assertIn(
            "flutter-engine-gcc-no-werror-r1.patch",
            self.ebuild_text,
        )
        self.assertIn(
            "flutter-engine-gcc-display-list-r1.patch",
            self.ebuild_text,
        )


class DurabilityAndDiagnosticsTest(unittest.TestCase):
    def test_future_minor_allows_tool_bumps_and_aggregates_blockers(self):
        from unittest import mock

        dart_rev = "1" * 40
        devtools_rev = "2" * 40
        deps = {
            "vars": {
                "dart_revision": dart_rev,
                "dart_devtools_rev": devtools_rev,
                "download_dart_sdk": True,
            },
            "deps": {
                **{
                    "engine/src/" + dest: (
                        "https://chromium.googlesource.com/external/github.com/"
                        + repo.removeprefix("https://github.com/")
                        + "@"
                        + "3" * 40
                    )
                    for _id, repo, _rev, dest in generator.VULKAN_DEPS_SUBPACKAGES
                },
                "engine/src/flutter/prebuilts/linux-arm64/dart-sdk": {
                    "dep_type": "cipd",
                    "packages": [{
                        "package": "flutter/dart-sdk/linux-arm64",
                        "version": f"git_revision:{dart_rev}",
                    }],
                    "condition": 'host_os == "linux" and download_dart_sdk',
                },
                "engine/src/flutter/prebuilts/linux-x64/dart-sdk": {
                    "dep_type": "cipd",
                    "packages": [{
                        "package": "flutter/dart-sdk/linux-amd64",
                        "version": f"git_revision:{dart_rev}",
                    }],
                    "condition": 'host_os == "linux" and download_dart_sdk',
                },
                "engine/src/flutter/buildtools/linux-x64/clang": {
                    "dep_type": "cipd",
                    "packages": [{
                        "package": "fuchsia/third_party/clang/linux-amd64",
                        "version": "git_revision:" + "4" * 40,
                    }],
                    "condition": 'host_os == "linux" or host_os == "mac"',
                },
                "engine/src/flutter/third_party/gn": {
                    "dep_type": "cipd",
                    "packages": [{
                        "package": "gn/gn/${{platform}}",
                        "version": "git_revision:" + "5" * 40,
                    }],
                },
                "third_party/ninja": {
                    "dep_type": "cipd",
                    "packages": [{
                        "package": "infra/3pp/tools/ninja/${{platform}}",
                        "version": "version:3@1.14.0",
                    }],
                },
                "engine/src/flutter/third_party/dart/third_party/devtools": {
                    "dep_type": "cipd",
                    "packages": [{
                        "package": "dart/third_party/flutter/devtools",
                        "version": f"git_revision:{devtools_rev}",
                    }],
                },
                "engine/src/flutter/third_party/vulkan-deps": (
                    "https://chromium.googlesource.com/vulkan-deps@" + "6" * 40
                ),
                # Upstream shaderc moved back to standard mirror on 3.51.0
                "engine/src/flutter/third_party/shaderc": (
                    "https://chromium.googlesource.com/external/"
                    "github.com/google/shaderc@" + "7" * 40
                ),
            },
        }
        # Normalize glslang test url
        deps["deps"][
            "engine/src/flutter/third_party/vulkan-deps/glslang/src"
        ] = (
            "https://chromium.googlesource.com/external/github.com/"
            "KhronosGroup/glslang@" + "8" * 40
        )

        with (
            mock.patch.object(generator, "FLUTTER_VERSION", "3.51.0"),
            mock.patch.object(generator, "DART_REVISION", dart_rev),
            mock.patch.object(generator, "load_deps", return_value=deps),
        ):
            rendered = generator.render(Path("unused"))
            self.assertIn("DEVTOOLS_SHARED_REV=", rendered)
            self.assertIn('SHADERC_REV="' + "7" * 40 + '"', rendered)

            # Now inject 3 simultaneous blockers: unmirrored repo,
            # unknown exclusion, and wrong prebuilt dart-sdk pin.
            deps["deps"]["engine/src/flutter/third_party/new_cipd"] = {
                "dep_type": "cipd",
                "packages": [{"package": "evil/pkg", "version": "version:1"}],
            }
            deps["deps"]["engine/src/flutter/third_party/unknown_git"] = (
                "https://unknown.example.invalid/repo@" + "9" * 40
            )
            deps["deps"]["engine/src/flutter/prebuilts/linux-x64/dart-sdk"][
                "packages"
            ][0]["version"] = "git_revision:" + "0" * 40

            with self.assertRaises(ValueError) as ctx:
                generator.render(Path("unused"))
            msg = str(ctx.exception)
            self.assertIn("3 DEPS generation blocker(s):", msg)
            self.assertIn("new_cipd", msg)
            self.assertIn("no stable archive mirror", msg)
            self.assertIn("linux-x64/dart-sdk", msg)


if __name__ == "__main__":
    unittest.main()
