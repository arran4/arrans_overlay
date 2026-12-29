import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


GENERATOR = Path(__file__).with_name("generate_dart_ebuild.py")
# Select the currently maintained source ebuild, not a cleanup-prone -rN.
from maintain_virtuals import parsed_version, version_key

_dart_dir = Path(__file__).parents[1] / "dev-lang" / "dart"
EBUILD = max(
    _dart_dir.glob("dart-*.ebuild"),
    key=lambda path: (*version_key(parsed_version(path.name, "dart")[0]),
                      parsed_version(path.name, "dart")[1]),
)

SPEC = importlib.util.spec_from_file_location("dart_ebuild_generator", GENERATOR)
assert SPEC is not None and SPEC.loader is not None
generator = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = generator
SPEC.loader.exec_module(generator)


class ReviewedExclusionTest(unittest.TestCase):
    def test_current_ebuild_applies_binaryen_assert_compatibility_patch(self):
        content = EBUILD.read_text()
        self.assertIn("dart-binaryen-assert-unused-r1.patch", content)

    def test_unchanged_reviewed_exclusion_succeeds(self):
        dependency = {
            "packages": [
                {
                    "package": "dart/dart-sdk/${{platform}}",
                    "version": "version:3.13.0-103.1.beta",
                }
            ],
            "dep_type": "cipd",
        }

        reason = generator.validate_reviewed_exclusion(
            "sdk/tools/sdks/dart-sdk", dependency
        )

        self.assertEqual(reason, "provided by dev-lang/dart-bootstrap-bin")

    def test_reviewed_3_14_bootstrap_accepts_only_selected_seed(self):
        tag, pv, upstream, channel = generator.bootstrap_for_version("3.14.0")
        self.assertEqual(tag, "version:3.14.0-226.0.dev")
        self.assertEqual(pv, "3.14.0_alpha226")
        self.assertEqual(upstream, "3.14.0-226.0.dev")
        self.assertEqual(channel, "dev")
        reviews = generator.reviewed_exclusions_for_bootstrap("3.14.0")
        destination = "sdk/tools/sdks/dart-sdk"
        dependency = {
            "packages": [{
                "package": "dart/dart-sdk/${{platform}}",
                "version": tag,
            }],
            "dep_type": "cipd",
        }
        self.assertEqual(
            generator.validate_reviewed_exclusion(destination, dependency, reviews),
            "provided by dev-lang/dart-bootstrap-bin",
        )
        dependency["packages"][0]["version"] = "version:3.13.0-103.1.beta"
        with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
            generator.validate_reviewed_exclusion(destination, dependency, reviews)
        with self.assertRaisesRegex(ValueError, "unreviewed Dart bootstrap"):
            generator.bootstrap_for_version("3.15.0")

    def test_reduced_source_closure_exclusions_succeed(self):
        cases = [
            (
                "sdk/third_party/mdn/browser-compat-data/src",
                (
                    "https://chromium.googlesource.com/external/github.com/"
                    "mdn/browser-compat-data"
                    "@ac8cae697014da1ff7124fba33b0b4245cc6cd1b"
                ),
                "DOM generator tooling only; upstream CC0-1.0",
            ),
            (
                "sdk/third_party/emsdk",
                (
                    "https://dart.googlesource.com/external/github.com/"
                    "emscripten-core/emsdk.git"
                    "@e41b8c68a248da5f18ebd03bd0420953945d52ff"
                ),
                "dart2wasm tests only; download_emscripten=False",
            ),
            (
                "sdk/third_party/WebCore",
                (
                    "https://dart.googlesource.com/webcore.git"
                    "@bcb10901266c884e7b3740abc597ab95373ab55c"
                ),
                "legacy DOM generator only",
            ),
            (
                "sdk/third_party/cpu_features/src",
                (
                    "https://chromium.googlesource.com/external/github.com/"
                    "google/cpu_features.git"
                    "@936b9ab5515dead115606559502e3864958f7f6e"
                ),
                "Android NDK stubs only; amd64 VM uses inline CPUID",
            ),
        ]
        for destination, url, expected_reason in cases:
            with self.subTest(destination=destination):
                reason = generator.validate_reviewed_exclusion(destination, url)
                self.assertEqual(reason, expected_reason)

    def test_changed_cipd_version_fails(self):
        dependency = {
            "packages": [
                {
                    "package": "dart/dart-sdk/${{platform}}",
                    "version": "version:3.13.0-104.0.beta",
                }
            ],
            "dep_type": "cipd",
        }

        with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
            generator.validate_reviewed_exclusion(
                "sdk/tools/sdks/dart-sdk", dependency
            )

    def test_changed_cipd_package_fails(self):
        dependency = {
            "packages": [
                {
                    "package": "dart/different-sdk/${{platform}}",
                    "version": "version:3.13.0-103.1.beta",
                }
            ],
            "dep_type": "cipd",
        }

        with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
            generator.validate_reviewed_exclusion(
                "sdk/tools/sdks/dart-sdk", dependency
            )

    def test_changed_git_repository_or_revision_fails(self):
        destination = "sdk/third_party/libc"
        changed_repository = (
            "https://example.invalid/llvm-project/libc"
            "@5af39a19a1ad51ce93972cdab206dcd3ff9b6afa"
        )
        changed_revision = (
            "https://llvm.googlesource.com/llvm-project/libc"
            "@0000000000000000000000000000000000000000"
        )

        for dependency in (changed_repository, changed_revision):
            with self.subTest(dependency=dependency):
                with self.assertRaisesRegex(ValueError, "DEPS exclusion changed"):
                    generator.validate_reviewed_exclusion(
                        destination, dependency
                    )

    def test_unreviewed_exclusion_fails(self):
        dependency = {
            "packages": [
                {
                    "package": "dart/new-input/${{platform}}",
                    "version": "version:1",
                }
            ],
            "dep_type": "cipd",
        }

        with self.assertRaisesRegex(ValueError, "unreviewed DEPS exclusion"):
            generator.validate_reviewed_exclusion(
                "sdk/new/excluded-input", dependency
            )


class GeneratedRepresentationTest(unittest.TestCase):
    binaryen_revision = "a" * 40
    devtools_revision = "b" * 40
    devtools_dependency = {
        "packages": [
            {
                "package": "dart/third_party/flutter/devtools",
                "version": f"git_revision:{devtools_revision}",
            }
        ],
        "dep_type": "cipd",
    }

    def render_fixture(self):
        namespace = {
            "vars": {
                "sdk_tag": generator.BOOTSTRAP_SDK_TAG,
                "devtools_rev": self.devtools_revision,
            },
            "deps": {
                "sdk/third_party/binaryen/src": (
                    "https://chromium.googlesource.com/external/github.com/"
                    "WebAssembly/binaryen@"
                    f"{self.binaryen_revision}"
                ),
                "sdk/third_party/devtools": self.devtools_dependency,
            },
        }
        reviewed_exclusions = {
            "sdk/third_party/devtools": (
                generator.cipd_identity(
                    "dart/third_party/flutter/devtools",
                    f"git_revision:{self.devtools_revision}",
                ),
                "test fixture",
            )
        }
        with (
            mock.patch.object(generator, "load_deps", return_value=namespace),
            mock.patch.object(
                generator, "REVIEWED_EXCLUSIONS", reviewed_exclusions
            ),
        ):
            return generator.render(Path("unused"))

    def test_each_dependency_mapping_is_one_array_entry(self):
        rendered = self.render_fixture()
        self.assertNotIn("DART_DEPENDENCY_ARCHIVES", rendered)
        block = rendered.split("DART_DEPENDENCY_TREES=(\n", 1)[1].split(
            "\n)\n", 1
        )[0]
        entries = [line.strip().strip('"') for line in block.splitlines()]

        self.assertEqual(len(entries), 2)
        self.assertTrue(all(entry.count("|") == 1 for entry in entries))

    def test_normal_archive_root_maps_to_dart_destination(self):
        rendered = self.render_fixture()
        self.assertIn(
            '"binaryen-${BINARYEN_REV}|third_party/binaryen/src"',
            rendered,
        )

    def test_devtools_subtree_maps_to_dart_destination(self):
        rendered = self.render_fixture()
        self.assertIn(
            'DEVTOOLS_SHARED_SRC="devtools-${DEVTOOLS_SHARED_REV}/packages/devtools_shared"',
            rendered,
        )
        self.assertIn(
            '"${DEVTOOLS_SHARED_SRC}|third_party/devtools/devtools_shared"',
            rendered,
        )

    def test_rendered_lines_do_not_exceed_80_columns(self):
        rendered = self.render_fixture()
        for index, line in enumerate(rendered.splitlines(), 1):
            with self.subTest(line_index=index, line=line):
                self.assertLessEqual(
                    len(line.expandtabs(4)),
                    80,
                    f"line {index} exceeds 80 columns: {line}",
                )

    def test_ebuild_generated_block_does_not_exceed_80_columns(self):
        ebuild = EBUILD.read_text()
        block = ebuild.split(f"{generator.BEGIN}\n", 1)[1].split(
            f"\n{generator.END}", 1
        )[0]
        for index, line in enumerate(block.splitlines(), 1):
            with self.subTest(line_index=index, line=line):
                self.assertLessEqual(
                    len(line.expandtabs(4)),
                    80,
                    f"generated block line {index} exceeds 80 columns: {line}",
                )

    def test_long_repositories_use_named_git_variables(self):
        ebuild = EBUILD.read_text()
        self.assertIn(
            'WEBKIT_GIT="https://github.com/google/webkit_inspection_protocol.dart"',
            ebuild,
        )
        self.assertIn(
            'ZLIB_GIT="https://github.com/gsource-mirror/chromium-src-third_party-zlib"',
            ebuild,
        )
        self.assertIn(
            "\t${WEBKIT_GIT}/archive/${WEBKIT_PROTOCOL_REV}.tar.gz\n",
            ebuild,
        )
        self.assertIn(
            "\t${ZLIB_GIT}/archive/${ZLIB_REV}.tar.gz\n",
            ebuild,
        )

    def test_long_mappings_use_named_src_variables(self):
        ebuild = EBUILD.read_text()
        self.assertIn(
            'DEVTOOLS_SHARED_SRC="devtools-${DEVTOOLS_SHARED_REV}/packages/devtools_shared"',
            ebuild,
        )
        self.assertIn(
            'WEBKIT_SRC="webkit_inspection_protocol.dart-${WEBKIT_PROTOCOL_REV}"',
            ebuild,
        )
        self.assertIn(
            '\t"${DEVTOOLS_SHARED_SRC}|third_party/devtools/devtools_shared"',
            ebuild,
        )
        self.assertIn(
            '\t"${WEBKIT_SRC}|third_party/pkg/webkit_inspection_protocol"',
            ebuild,
        )

    def test_chromium_icu_mirror_uses_collision_free_distfile_and_repo_var(self):
        dep = (
            "https://chromium.googlesource.com/chromium/deps/icu.git"
            "@d578f2e8b7bd5938e21cfb6bf15c079e0aa5b738"
        )
        source = generator.git_source("sdk/third_party/icu", dep)
        self.assertEqual(
            source.repository,
            "https://github.com/chromium-full-mirror/chromium_deps_icu",
        )
        self.assertEqual(source.filename, "dart-dep-chromium-icu-d578f2e8.tar.gz")
        self.assertEqual(source.unpacked_source(), "chromium_deps_icu-${ICU_REV}")
        namespace = {
            "vars": {
                "sdk_tag": generator.BOOTSTRAP_SDK_TAG,
            },
            "deps": {
                "sdk/third_party/icu": dep,
            },
        }
        with (
            mock.patch.object(generator, "load_deps", return_value=namespace),
            mock.patch.object(generator, "REVIEWED_EXCLUSIONS", {}),
        ):
            rendered = generator.render(Path("unused"))
        self.assertIn(
            'ICU_GIT="https://github.com/chromium-full-mirror/chromium_deps_icu"',
            rendered,
        )
        self.assertIn(
            '\t"chromium_deps_icu-${ICU_REV}|third_party/icu"',
            rendered,
        )
        self.assertIn("\t${ICU_GIT}/archive/${ICU_REV}.tar.gz\n", rendered)
        self.assertIn("\t\t-> dart-dep-chromium-icu-d578f2e8.tar.gz", rendered)
        for line in rendered.splitlines():
            self.assertLessEqual(len(line.expandtabs(4)), 80, line)

    def test_rendering_and_rewriting_are_byte_stable(self):
        first = self.render_fixture()
        second = self.render_fixture()
        self.assertEqual(first, second)

        with tempfile.TemporaryDirectory() as temporary:
            ebuild = Path(temporary) / "dart.ebuild"
            ebuild.write_text(
                f"prefix\n{generator.BEGIN}\nold\n{generator.END}\nsuffix\n"
            )
            with mock.patch.object(generator, "EBUILD", ebuild):
                self.assertEqual(generator.update_ebuild(first, check=False), 0)
                after_first = ebuild.read_bytes()
                self.assertEqual(generator.update_ebuild(first, check=False), 0)
                self.assertEqual(ebuild.read_bytes(), after_first)

    def test_updating_3_14_source_rewrites_bootstrap_atom_and_symlink(self):
        seed = generator.bootstrap_for_version("3.14.0")[0]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dart-3.14.0.ebuild"
            old = (
                f"{generator.BEGIN}\nold\n{generator.END}\n"
                'BDEPEND="\n\t=dev-lang/dart-bootstrap-bin-'
                '3.13.0_beta103_p1-r0:3.13\n"\n'
                'src_prepare() {\n\tln -s '
                '"/opt/dart-bootstrap-3.13.0-103.1.beta" \\\n'
                '\t\ttools/sdks/dart-sdk || die\n}\n'
            )
            path.write_text(old)
            generated = f"{generator.BEGIN}\nnew\n{generator.END}"
            with (
                mock.patch.object(generator, "EBUILD", path),
                mock.patch.object(generator, "DART_VERSION", "3.14.0"),
                mock.patch.object(generator, "BOOTSTRAP_SDK_TAG", seed),
            ):
                self.assertEqual(generator.update_ebuild(generated, False), 0)
                content = path.read_text()
                self.assertIn(
                    "=dev-lang/dart-bootstrap-bin-3.14.0_alpha226-r0:3.14",
                    content,
                )
                self.assertIn(
                    '"/opt/dart-bootstrap-3.14.0-226.0.dev"',
                    content,
                )
                self.assertEqual(generator.update_ebuild(generated, True), 0)

    def test_ebuild_uses_normal_unpacking(self):
        ebuild = EBUILD.read_text()
        self.assertIn("DART_DEPENDENCY_TREES=(\n", ebuild)
        self.assertIn("src_unpack() {\n\tdefault\n", ebuild)
        self.assertNotIn("tar -", ebuild)

    def test_excluded_dependencies_not_materialized(self):
        ebuild = EBUILD.read_text()
        for excluded in (
            "browser-compat-data",
            "BROWSER_DATA",
            "emsdk",
            "EMSDK",
            "cpu_features",
            "CPU_FEATURES",
            "webcore",
            "WEBCORE",
        ):
            self.assertNotIn(excluded, ebuild)

    def test_future_patch_reuses_bootstrap_and_aggregates_blockers(self):
        seed_314 = generator.bootstrap_for_version("3.14.2")[0]
        devtools_rev = "c" * 40
        namespace = {
            "vars": {
                "sdk_tag": seed_314,
                "devtools_rev": devtools_rev,
            },
            "deps": {
                "sdk/tools/sdks/dart-sdk": {
                    "dep_type": "cipd",
                    "packages": [{
                        "package": "dart/dart-sdk/${{platform}}",
                        "version": seed_314,
                    }],
                },
                "sdk/buildtools/linux-x64/clang": {
                    "dep_type": "cipd",
                    "packages": [{
                        "package": "fuchsia/third_party/clang/linux-amd64",
                        "version": "git_revision:" + "d" * 40,
                    }],
                },
                "sdk/third_party/devtools": {
                    "dep_type": "cipd",
                    "packages": [{
                        "package": "dart/third_party/flutter/devtools",
                        "version": f"git_revision:{devtools_rev}",
                    }],
                },
                "sdk/third_party/binaryen/src": (
                    "https://chromium.googlesource.com/external/github.com/"
                    "WebAssembly/binaryen@" + "e" * 40
                ),
            },
        }
        with (
            mock.patch.object(generator, "DART_VERSION", "3.15.0"),
            mock.patch.object(generator, "BOOTSTRAP_SDK_TAG", seed_314),
            mock.patch.object(generator, "load_deps", return_value=namespace),
        ):
            rendered = generator.render(Path("unused"))
            self.assertIn(devtools_rev, rendered)
            slot, _ = generator.bootstrap_slot_and_entry("3.15.0", seed_314)
            self.assertEqual(slot, "3.14")

            # Introduce 3 simultaneous blockers: unreviewed sdk_tag,
            # changed repo for libc exclusion, and unknown unmirrored git repo.
            namespace["vars"]["sdk_tag"] = "version:3.15.0-1.0.dev"
            namespace["deps"]["sdk/third_party/libc"] = (
                "https://example.invalid/libc@" + "f" * 40
            )
            namespace["deps"]["sdk/third_party/unknown"] = (
                "https://unknown.example.invalid/foo@" + "1" * 40
            )
            with self.assertRaises(ValueError) as ctx:
                generator.render(Path("unused"))
            msg = str(ctx.exception)
            self.assertIn("deps generation blocker(s)".lower(), msg.lower())
            self.assertIn("unreviewed Dart bootstrap", msg)
            self.assertIn("sdk/third_party/libc", msg)
            self.assertIn("no stable archive mirror", msg)


if __name__ == "__main__":
    unittest.main()
