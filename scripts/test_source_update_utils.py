import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from ebuild_test_support import latest_versioned_ebuild

from source_update_utils import (
    _patch_references,
    carry_forward_versioned_files,
    drop_inherited_patch_reference,
    inherit_previous_patch_files,
    parse_patch_filename,
    pr_checks_all_passed,
    refresh_inherited_patch_reference,
)


class SourceUpdateUtilsTest(unittest.TestCase):
    def make_package(self, root: Path, package: str, ebuild_name: str, body: str) -> Path:
        package_dir = root / package
        (package_dir / "files").mkdir(parents=True)
        ebuild = package_dir / ebuild_name
        ebuild.write_text(body)
        return ebuild

    def test_carries_only_referenced_versioned_non_patch_assets(self):
        with tempfile.TemporaryDirectory() as source_td, tempfile.TemporaryDirectory() as work_td:
            source = Path(source_td)
            work = Path(work_td)
            previous = self.make_package(
                source,
                "dev-lang/dart",
                "dart-3.13.3-r2.ebuild",
                'PATCHES=(\n'
                '  "${FILESDIR}/dart-fix-r1.patch"\n'
                '  "${FILESDIR}/shared.patch"\n'
                ')\n',
            )
            files = source / "dev-lang/dart/files"
            (files / "dart-fix-r1.patch").write_text("patch\n")
            (files / "shared.patch").write_text("shared\n")

            carried = carry_forward_versioned_files(
                previous, "3.14.0", source, work, "dev-lang/dart"
            )

            self.assertFalse((work / "dev-lang/dart/files/dart-fix-r1.patch").exists())
            self.assertFalse((work / "dev-lang/dart/files/shared.patch").exists())
            self.assertEqual(
                carried,
                [],
            )

    def test_carries_pv_helpers_and_pf_revision_references(self):
        with tempfile.TemporaryDirectory() as source_td, tempfile.TemporaryDirectory() as work_td:
            source = Path(source_td)
            work = Path(work_td)
            previous = self.make_package(
                source,
                "dev-libs/flutter-engine",
                "flutter-engine-3.47.2-r1.ebuild",
                'PATCHES=( "${FILESDIR}/flutter-engine-fix-r1.patch" )\n'
                'HELPER="${FILESDIR}/${PF}-helper.py"\n',
            )
            files = source / "dev-libs/flutter-engine/files"
            (files / "flutter-engine-fix-r1.patch").write_text("patch\n")
            (files / "flutter-engine-3.47.2-r1-helper.py").write_text("helper\n")

            carried = carry_forward_versioned_files(
                previous, "3.48.0", source, work, "dev-libs/flutter-engine"
            )

            self.assertFalse((work / "dev-libs/flutter-engine/files/flutter-engine-fix-r1.patch").exists())
            self.assertEqual(
                (work / "dev-libs/flutter-engine/files/flutter-engine-3.48.0-helper.py").read_text(),
                "helper\n",
            )
            self.assertEqual(len(carried), 1)

    def test_missing_referenced_asset_fails_closed(self):
        with tempfile.TemporaryDirectory() as source_td, tempfile.TemporaryDirectory() as work_td:
            source = Path(source_td)
            work = Path(work_td)
            previous = self.make_package(
                source,
                "dev-lang/dart",
                "dart-3.13.3.ebuild",
                'HELPER="${FILESDIR}/${P}-missing.py"\n',
            )

            with self.assertRaises(FileNotFoundError):
                carry_forward_versioned_files(
                    previous, "3.14.0", source, work, "dev-lang/dart"
                )

    def test_differing_existing_destination_fails_closed(self):
        with tempfile.TemporaryDirectory() as source_td, tempfile.TemporaryDirectory() as work_td:
            source = Path(source_td)
            work = Path(work_td)
            previous = self.make_package(
                source,
                "dev-lang/dart",
                "dart-3.13.3.ebuild",
                'HELPER="${FILESDIR}/${P}-fix.py"\n',
            )
            source_file = source / "dev-lang/dart/files/dart-3.13.3-fix.py"
            source_file.write_text("old\n")
            destination = work / "dev-lang/dart/files/dart-3.14.0-fix.py"
            destination.parent.mkdir(parents=True)
            destination.write_text("different\n")

            with self.assertRaises(FileExistsError):
                carry_forward_versioned_files(
                    previous, "3.14.0", source, work, "dev-lang/dart"
                )

    def test_parses_immutable_patch_names_and_optional_series(self):
        plain = parse_patch_filename("foo-r1.patch")
        self.assertEqual((plain.family, plain.series, plain.revision), ("foo", None, 1))
        self.assertEqual(parse_patch_filename("foo-r12.patch").revision, 12)
        package = parse_patch_filename("dart-binaryen-assert-unused-r1.patch", "dart")
        self.assertEqual(package.family, "dart-binaryen-assert-unused")
        series = parse_patch_filename(
            "flutter-engine-3.47-gcc-climits-r2.patch", "flutter-engine"
        )
        self.assertEqual(
            (series.family, series.series, series.revision, series.canonical_filename()),
            ("flutter-engine-gcc-climits", "3.47", 2, "flutter-engine-3.47-gcc-climits-r2.patch"),
        )

    def test_rejects_malformed_names_and_accepts_legacy_for_migration(self):
        for name in ("foo.patch.bak", "foo-r0.patch", "foo-r.patch", "-r1.patch"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    parse_patch_filename(name)
        legacy = parse_patch_filename("dart-3.13.3-fix.patch", "dart")
        self.assertTrue(legacy.is_legacy)
        self.assertEqual(legacy.canonical_filename(), "dart-3.13.3-fix-r1.patch")

    def test_inherits_exact_previous_patch_family_without_scanning_files(self):
        with tempfile.TemporaryDirectory() as source_td, tempfile.TemporaryDirectory() as work_td:
            source, work = Path(source_td), Path(work_td)
            previous = self.make_package(
                source,
                "dev-lang/dart",
                "dart-3.13.3-r6.ebuild",
                'PATCHES=(\n  "${FILESDIR}/dart-foo-r1.patch"\n)\n',
            )
            new = work / "dev-lang/dart/dart-99.0.0.ebuild"
            new.parent.mkdir(parents=True)
            new.write_text(previous.read_text())
            files = source / "dev-lang/dart/files"
            (files / "dart-foo-r1.patch").write_text("old patch\n")
            (files / "dart-foo-r2.patch").write_text("unrelated refresh\n")
            (files / "dart-unrelated-r9.patch").write_text("unrelated family\n")

            inherited = inherit_previous_patch_files(
                previous, new, source, work, "dev-lang/dart"
            )

            self.assertEqual(inherited, ["dev-lang/dart/files/dart-foo-r1.patch"])
            self.assertIn('"${FILESDIR}/dart-foo-r1.patch"', new.read_text())
            self.assertNotIn("dart-foo-r2.patch", new.read_text())
            self.assertEqual(
                (work / "dev-lang/dart/files/dart-foo-r1.patch").read_text(),
                "old patch\n",
            )
            self.assertFalse((work / "dev-lang/dart/files/dart-foo-r2.patch").exists())
            self.assertEqual((files / "dart-foo-r1.patch").read_text(), "old patch\n")

    def test_migrates_legacy_patch_once_and_keeps_old_ebuild_unchanged(self):
        with tempfile.TemporaryDirectory() as source_td, tempfile.TemporaryDirectory() as work_td:
            source, work = Path(source_td), Path(work_td)
            previous = self.make_package(
                source,
                "dev-lang/dart",
                "dart-3.13.3-r6.ebuild",
                'PATCHES=( "${FILESDIR}/${P}-fix.patch" )\n',
            )
            (source / "dev-lang/dart/files/dart-3.13.3-fix.patch").write_text("legacy\n")
            new = work / "dev-lang/dart/dart-99.0.0.ebuild"
            new.parent.mkdir(parents=True)
            new.write_text(previous.read_text())

            inherited = inherit_previous_patch_files(
                previous, new, source, work, "dev-lang/dart"
            )

            self.assertEqual(inherited, ["dev-lang/dart/files/dart-3.13.3-fix-r1.patch"])
            self.assertIn("dart-3.13.3-fix-r1.patch", new.read_text())
            self.assertIn("${P}-fix.patch", previous.read_text())
            self.assertEqual(
                (work / "dev-lang/dart/files/dart-3.13.3-fix-r1.patch").read_text(),
                "legacy\n",
            )

    def test_refresh_and_drop_change_only_the_new_ebuild(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            old = root / "dart-3.13.3.ebuild"
            new = root / "dart-99.0.0.ebuild"
            old.write_text('PATCHES=( "${FILESDIR}/dart-foo-r1.patch" )\n')
            new.write_text(old.read_text())

            refresh_inherited_patch_reference(new, "dart-foo-r1.patch", "dart-foo-r2.patch")
            self.assertIn("dart-foo-r2.patch", new.read_text())
            self.assertIn("dart-foo-r1.patch", old.read_text())
            with self.assertRaises(ValueError):
                refresh_inherited_patch_reference(
                    new, "dart-foo-r2.patch", "dart-other-r3.patch"
                )

            drop_inherited_patch_reference(new, "dart-foo-r2.patch")
            self.assertNotIn("dart-foo-r2.patch", new.read_text())
            self.assertIn("dart-foo-r1.patch", old.read_text())

    def test_latest_ebuild_selection_before_and_after_dedupe(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td) / "flutter-engine"
            directory.mkdir()
            with self.assertRaises(FileNotFoundError):
                latest_versioned_ebuild(directory)

            for filename in (
                "flutter-engine-3.47.2-r1.ebuild",
                "flutter-engine-3.47.8.ebuild",
                "flutter-engine-3.47.8-r2.ebuild",
                "flutter-engine-3.47.10.ebuild",
            ):
                (directory / filename).write_text("EAPI=8\n")
            (directory / "flutter-engine-9999.ebuild").write_text("EAPI=8\n")

            self.assertEqual(
                latest_versioned_ebuild(directory).name,
                "flutter-engine-3.47.10.ebuild",
            )
            (directory / "flutter-engine-3.47.10.ebuild").unlink()
            self.assertEqual(
                latest_versioned_ebuild(directory).name,
                "flutter-engine-3.47.8-r2.ebuild",
            )
            (directory / "flutter-engine-3.47.8-r2.ebuild").unlink()
            self.assertEqual(
                latest_versioned_ebuild(directory).name,
                "flutter-engine-3.47.8.ebuild",
            )

    def test_real_future_version_reuses_patches_and_copies_only_engine_helper(self):
        repo = Path(__file__).parents[1]
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            # Use the latest packaged source rather than a version pruned by dedupe.
            dart_dir = repo / "dev-lang/dart"
            dart_old = latest_versioned_ebuild(dart_dir)
            dart_new = work / "dev-lang/dart/dart-99.0.0.ebuild"
            dart_new.parent.mkdir(parents=True)
            dart_new.write_text(dart_old.read_text())
            inherited = inherit_previous_patch_files(
                dart_old, dart_new, repo, work, "dev-lang/dart"
            )
            self.assertEqual(len(inherited), 3)
            self.assertNotIn("99.0.0", dart_new.read_text())
            self.assertFalse(
                (repo / "dev-lang/dart/files/dart-99.0.0-binaryen-assert-unused.patch").exists()
            )

            engine_old = latest_versioned_ebuild(repo / "dev-libs/flutter-engine")
            engine_new = work / "dev-libs/flutter-engine/flutter-engine-99.0.0.ebuild"
            engine_new.parent.mkdir(parents=True)
            engine_new.write_text(engine_old.read_text())
            engine_patches = inherit_previous_patch_files(
                engine_old, engine_new, repo, work, "dev-libs/flutter-engine"
            )
            carried = carry_forward_versioned_files(
                engine_old, "99.0.0", repo, work, "dev-libs/flutter-engine"
            )
            self.assertTrue(engine_patches)
            self.assertEqual(len(engine_patches), len(_patch_references(engine_old)))
            self.assertEqual(
                carried,
                ["dev-libs/flutter-engine/files/flutter-engine-99.0.0-package-config.py"],
            )
            self.assertFalse(
                (repo / "dev-libs/flutter-engine/files/flutter-engine-99.0.0-gcc-climits.patch").exists()
            )

    def test_patch_references_supports_array_append_and_multiple_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            ebuild = Path(td) / "test-1.0.ebuild"
            ebuild.write_text(
                'PATCHES=(\n'
                '  "${FILESDIR}/first-r1.patch"\n'
                ')\n'
                'if use foo; then\n'
                '  PATCHES+=(\n'
                '    "${FILESDIR}/second-r1.patch"\n'
                '  )\n'
                'fi\n'
                'PATCHES+=( "${FILESDIR}/third-r1.patch" ) # inline comment\n'
            )
            refs = _patch_references(ebuild)
            self.assertEqual(
                refs,
                ["first-r1.patch", "second-r1.patch", "third-r1.patch"],
            )

    def test_patch_references_fails_closed_on_unsupported_syntax(self):
        cases = [
            (
                "scalar assignment",
                'PATCHES="${FILESDIR}/foo-r1.patch"\n',
                ValueError,
                "Unsupported scalar PATCHES syntax",
            ),
            (
                "scalar append",
                'PATCHES+="${FILESDIR}/foo-r1.patch"\n',
                ValueError,
                "Unsupported scalar PATCHES syntax",
            ),
            (
                "direct eapply",
                'src_prepare() {\n  eapply "${FILESDIR}/foo-r1.patch"\n}\n',
                ValueError,
                "Unsupported direct patch command",
            ),
            (
                "direct epatch",
                'src_prepare() {\n  epatch "${FILESDIR}/foo-r1.patch"\n}\n',
                ValueError,
                "Unsupported direct patch command",
            ),
            (
                "non-FILESDIR patch in array",
                'PATCHES=(\n  "${DISTDIR}/foo-r1.patch"\n)\n',
                ValueError,
                "does not reference ${FILESDIR}",
            ),
            (
                "bare patch filename in array",
                'PATCHES=(\n  "foo-r1.patch"\n)\n',
                ValueError,
                "does not reference ${FILESDIR}",
            ),
            (
                "unhandled patch outside PATCHES array",
                'EXTRA_PATCHES=( "${FILESDIR}/extra-r1.patch" )\n',
                ValueError,
                "outside supported PATCHES array",
            ),
            (
                "unclosed PATCHES array",
                'PATCHES=(\n  "${FILESDIR}/foo-r1.patch"\n',
                ValueError,
                "Unclosed PATCHES array",
            ),
        ]
        with tempfile.TemporaryDirectory() as td:
            for label, body, exc_type, match_str in cases:
                with self.subTest(label=label):
                    ebuild = Path(td) / "test-1.0.ebuild"
                    ebuild.write_text(body)
                    with self.assertRaises(exc_type) as ctx:
                        _patch_references(ebuild)
                    self.assertIn(match_str, str(ctx.exception))

    def test_legacy_patch_canonicalisation_preserves_version_as_series_conservatively(self):
        parsed = parse_patch_filename("dart-3.13.3-fix.patch", "dart")
        self.assertTrue(parsed.is_legacy)
        self.assertEqual(parsed.series, "3.13.3")
        self.assertEqual(parsed.family, "dart-fix")
        self.assertEqual(parsed.canonical_filename(), "dart-3.13.3-fix-r1.patch")

        engine = parse_patch_filename("flutter-engine-3.47-gcc-climits.patch", "flutter-engine")
        self.assertTrue(engine.is_legacy)
        self.assertEqual(engine.series, "3.47")
        self.assertEqual(engine.canonical_filename(), "flutter-engine-3.47-gcc-climits-r1.patch")

    def test_pr_checks_all_passed_requires_head_sha_and_expected_workflows(self):
        head = "a" * 40
        old = "b" * 40
        required = ("wf-a.yaml", "wf-b.yaml")

        def make_runner(runs_by_wf, pr_checks):
            def run_cmd(cmd, **kwargs):
                if cmd[:3] == ["git", "ls-remote", "--heads"]:
                    return subprocess.CompletedProcess(cmd, 0, f"{head}\trefs/heads/pr-branch\n")
                if cmd[:3] == ["gh", "run", "list"]:
                    wf = cmd[cmd.index("--workflow") + 1]
                    return subprocess.CompletedProcess(cmd, 0, json.dumps(runs_by_wf.get(wf, [])))
                if cmd[:3] == ["gh", "pr", "checks"]:
                    return subprocess.CompletedProcess(cmd, 0, json.dumps(pr_checks))
                return subprocess.CompletedProcess(cmd, 0, "")
            return run_cmd

        ok_pr = [{"name": "lint", "bucket": "pass", "state": "SUCCESS"}]

        # Missing required workflow -> False even when pr checks has a green entry.
        self.assertFalse(pr_checks_all_passed(
            make_runner({
                "wf-a.yaml": [{"headSha": head, "status": "completed", "conclusion": "success"}],
                "wf-b.yaml": [],
            }, ok_pr),
            "pr-branch",
            required_workflows=required,
        ))

        # Stale SHA pass -> False.
        self.assertFalse(pr_checks_all_passed(
            make_runner({
                "wf-a.yaml": [{"headSha": head, "status": "completed", "conclusion": "success"}],
                "wf-b.yaml": [{"headSha": old, "status": "completed", "conclusion": "success"}],
            }, ok_pr),
            "pr-branch",
            required_workflows=required,
        ))

        # Still running or cancelled on head SHA -> False.
        for bad_run in (
            {"headSha": head, "status": "in_progress", "conclusion": None},
            {"headSha": head, "status": "completed", "conclusion": "cancelled"},
            {"headSha": head, "status": "completed", "conclusion": "failure"},
        ):
            self.assertFalse(pr_checks_all_passed(
                make_runner({
                    "wf-a.yaml": [{"headSha": head, "status": "completed", "conclusion": "success"}],
                    "wf-b.yaml": [bad_run],
                }, ok_pr),
                "pr-branch",
                required_workflows=required,
            ))

        # Latest run on head SHA overrides earlier failure by createdAt -> True.
        self.assertTrue(pr_checks_all_passed(
            make_runner({
                "wf-a.yaml": [{"headSha": head, "status": "completed", "conclusion": "success", "createdAt": "2026-12-08T01:00:00Z"}],
                "wf-b.yaml": [
                    {"headSha": head, "status": "completed", "conclusion": "failure", "createdAt": "2026-12-08T00:00:00Z"},
                    {"headSha": head, "status": "completed", "conclusion": "success", "createdAt": "2026-12-08T02:00:00Z"},
                ],
            }, ok_pr),
            "pr-branch",
            required_workflows=required,
        ))


if __name__ == "__main__":
    unittest.main()
