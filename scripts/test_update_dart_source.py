import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import update_dart_source as updater


class DartUpdaterTest(unittest.TestCase):
    def metadata(self, payload, requested=None):
        response = MagicMock()
        response.read.return_value = json.dumps(payload).encode()
        with patch.object(updater.urllib.request, "urlopen") as open_url:
            open_url.return_value.__enter__.return_value = response
            return updater.get_dart_release(requested)

    def test_prepare_reviewed_3_14_bootstrap_ebuild_is_idempotent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "dev-lang" / "dart-bootstrap-bin"
            package.mkdir(parents=True)
            (package / "dart-bootstrap-bin-3.13.0_beta103_p1.ebuild").write_text(
                'BOOTSTRAP_VERSION="3.13.0-103.1.beta"\n'
                'SDK_URI="/channels/beta/release/"\n'
                'SLOT="3.13"\n'
            )
            target = updater.ensure_bootstrap_ebuild("3.14.0", root)
            self.assertEqual(target.name, "dart-bootstrap-bin-3.14.0_alpha226.ebuild")
            self.assertIn("3.14.0-226.0.dev", target.read_text())
            self.assertIn("/channels/dev/release/", target.read_text())
            self.assertIn('SLOT="3.14"', target.read_text())
            self.assertEqual(updater.ensure_bootstrap_ebuild("3.14.1", root), target)
            target.write_text("different content")
            with self.assertRaisesRegex(ValueError, "differs from reviewed"):
                updater.ensure_bootstrap_ebuild("3.14.0", root)

    def test_release_metadata_valid_requested_and_latest(self):
        self.assertEqual(self.metadata({"version": "3.14.0", "revision": "abc"}, "3.14.0")["revision"], "abc")
        self.assertEqual(self.metadata({"version": "3.14.1", "revision": "def"})["version"], "3.14.1")

    def test_release_metadata_rejects_bad_records(self):
        for payload, requested, message in (
            ({"version": "3.14.1", "revision": "a"}, "3.14.0", "Requested Dart version"),
            ({"version": "3.14.0"}, None, "missing revision"),
            ({"revision": "a"}, None, "parse version"),
        ):
            with self.subTest(payload=payload):
                with self.assertRaisesRegex(ValueError, message):
                    self.metadata(payload, requested)
        response = MagicMock()
        response.read.return_value = b"not-json"
        with patch.object(updater.urllib.request, "urlopen") as open_url:
            open_url.return_value.__enter__.return_value = response
            with self.assertRaises(ValueError):
                updater.get_dart_release()

    def test_explicit_ref_must_match_authoritative_dart_revision(self):
        with patch.object(updater, "get_dart_release", return_value={"version": "3.14.0", "revision": "authoritative"}), patch.object(sys, "argv", ["updater", "--version", "3.14.0", "--ref", "wrong"]):
            with self.assertRaises(SystemExit):
                updater.main()

    def test_open_pr_is_idempotent_and_stranded_branch_is_recovery_state(self):
        common = dict(get_dart_release=patch.object(updater, "get_dart_release", return_value={"version": "3.14.0", "revision": "r"}), ebuild_exists=patch.object(updater, "ebuild_exists", return_value=False))
        with common["get_dart_release"], common["ebuild_exists"], patch.object(updater, "check_branch_exists", return_value=False), patch.object(updater, "check_pr_exists", return_value=True), patch.object(sys, "argv", ["updater", "--dry-run"]):
            self.assertEqual(updater.main(), 0)
        with patch.object(updater, "get_dart_release", return_value={"version": "3.14.0", "revision": "r"}), patch.object(updater, "ebuild_exists", return_value=False), patch.object(updater, "check_branch_exists", return_value=True), patch.object(updater, "check_pr_exists", return_value=False), patch.object(sys, "argv", ["updater", "--dry-run"]):
            with self.assertRaises(SystemExit): updater.main()

    @patch.object(updater, "run_cmd")
    def test_branch_and_pr_lookup_fail_closed(self, run):
        run.return_value = subprocess.CompletedProcess([], 128, "")
        with self.assertRaises(SystemExit):
            updater.check_branch_exists("x")
        run.side_effect = subprocess.CalledProcessError(1, "gh")
        with self.assertRaises(subprocess.CalledProcessError):
            updater.check_pr_exists("x")

    @patch.object(updater, "run_cmd")
    def test_superseding_only_newer_blocks_and_only_older_closes(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, json.dumps([
            {"headRefName": "auto-update-dart-source-3.13.0", "url": "old"},
            {"headRefName": "auto-update-dart-source-3.15.0", "url": "new"},
            {"headRefName": "other", "url": "other"},
        ]))
        self.assertTrue(updater.check_superseding_release("dart-source", "3.14.0"))
        self.assertFalse(updater.check_superseding_release("dart-source", "3.16.0"))
        updater.close_superseding_releases("dart-source", "3.14.0")
        closes = [c.args[0] for c in run.call_args_list if c.args[0][:3] == ["gh", "pr", "close"]]
        self.assertEqual(closes, [["gh", "pr", "close", "auto-update-dart-source-3.13.0", "--comment", "Superseded by 3.14.0"]])

    def test_virtual_provider_policy_preserves_existing_constraints(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            virtual = root / "virtual/dart"
            virtual.mkdir(parents=True)
            existing = virtual / "dart-3.13.0.ebuild"
            existing.write_text('RDEPEND="|| ( =dev-lang/dart-bin-3.13.0 )"\n')
            source = root / "dev-lang/dart"
            source.mkdir(parents=True)
            (source / "dart-3.14.0.ebuild").write_text('EAPI=8\nKEYWORDS="~amd64"\n')
            updater.create_virtual_dart("3.14.0", root)
            self.assertIn("dart-bin-3.13.0", existing.read_text())
            generated = (virtual / "dart-3.14.0.ebuild").read_text()
            self.assertIn("~dev-lang/dart-3.14.0", generated)
            self.assertNotIn("dart-bin-3.13.0", generated)
            self.assertNotIn("dart-bin-3.14.0", generated)

    @patch.object(updater, "close_superseding_releases")
    @patch.object(updater, "run_cmd")
    def test_pr_creation_boundary_and_body(self, run, close):
        run.side_effect = lambda cmd, **kwargs: subprocess.CompletedProcess(
            cmd,
            1 if cmd[:3] == ["gh", "pr", "checks"] else 0,
            "M x\n" if cmd[:3] == ["git", "status", "--porcelain"] else "",
        )
        updater.commit_and_push(
            "branch", "3.13.3-r1", "3.14.0", "revision-14", False,
            ["dev-lang/dart/files/dart-3.14.0-helper.py"],
            ["dev-lang/dart/files/dart-fix-r1.patch"],
        )
        pr = next(c.args[0] for c in run.call_args_list if c.args[0][:3] == ["gh", "pr", "create"])
        body = pr[pr.index("--body") + 1]
        self.assertIn("Old Packaged Version:** 3.13.3-r1", body)
        self.assertIn("Authoritative Revision:** revision-14", body)
        self.assertIn("Virtual-provider decision", body)
        self.assertIn("Version-qualified non-patch FILESDIR carry-forward", body)
        self.assertIn("Inherited immutable patches", body)
        self.assertIn("dart-fix-r1.patch", body)
        # Newly created PRs must not close older viable PRs before checks pass.
        close.assert_not_called()

        # Once all required workflows + checks pass on head SHA, close runs.
        run.reset_mock()
        sha = "f" * 40
        def passing_cmd(cmd, **kwargs):
            if cmd[:3] == ["git", "ls-remote", "--heads"]:
                return subprocess.CompletedProcess(cmd, 0, f"{sha}\trefs/heads/auto-update-dart-source-3.14.0\n")
            if cmd[:3] == ["gh", "run", "list"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps([
                    {"headSha": sha, "status": "completed", "conclusion": "success"},
                ]))
            if cmd[:3] == ["gh", "pr", "checks"]:
                return subprocess.CompletedProcess(cmd, 0, json.dumps([
                    {"name": "build", "bucket": "pass", "state": "SUCCESS"},
                ]))
            return subprocess.CompletedProcess(cmd, 0, "")
        run.side_effect = passing_cmd
        with (
            patch.object(updater, "get_dart_release", return_value={"version": "3.14.0", "revision": "r"}),
            patch.object(updater, "check_branch_exists", return_value=True),
            patch.object(updater, "check_pr_exists", return_value=True),
            patch.object(updater, "trigger_release_validation") as trig,
            patch.object(sys, "argv", ["updater"]),
        ):
            self.assertEqual(updater.main(), 0)
        trig.assert_called_once()
        close.assert_called_once_with("dart-source", "3.14.0")

    @patch.object(updater, "run_cmd")
    def test_recoverable_validation_dispatch_is_idempotent(self, run):
        sha = "a" * 40
        def command(cmd, **kwargs):
            if cmd[:3] == ["git", "ls-remote", "--heads"]:
                return subprocess.CompletedProcess(cmd, 0, f"{sha}\trefs/heads/b\n")
            if cmd[:3] == ["gh", "run", "list"]:
                wf = cmd[cmd.index("--workflow") + 1]
                if wf == "dart-source-deps-validation.yaml":
                    return subprocess.CompletedProcess(cmd, 0, json.dumps([
                        {"headSha": sha, "status": "completed", "conclusion": "success"},
                    ]))
                return subprocess.CompletedProcess(cmd, 0, "[]")
            return subprocess.CompletedProcess(cmd, 0, "")
        run.side_effect = command
        dispatched = updater.trigger_release_validation("b", "3.14.2", force=False)
        self.assertEqual(dispatched, ["dev-lang-dart-source-test.yaml"])

    @patch.object(updater, "run_cmd")
    def test_pr_create_failure_after_push_is_fatal(self, run):
        def command(cmd, **kwargs):
            if cmd[:3] == ["git", "status", "--porcelain"]:
                return subprocess.CompletedProcess(cmd, 0, "M x\n")
            if cmd[:3] == ["gh", "pr", "create"]:
                raise subprocess.CalledProcessError(1, cmd)
            return subprocess.CompletedProcess(cmd, 0, "")
        run.side_effect = command
        with self.assertRaises(subprocess.CalledProcessError):
            updater.commit_and_push("branch", "3.13.3", "3.14.0", "r", False)
        self.assertTrue(any(c.args[0][:3] == ["git", "push", "origin"] for c in run.call_args_list))

    def make_repo(self, root):
        for directory, filename in (("dev-lang/dart", "dart-3.13.3.ebuild"), ("virtual/dart", "dart-3.13.3.ebuild")):
            path = root / directory
            path.mkdir(parents=True, exist_ok=True)
            (path / filename).write_text('EAPI=8\nKEYWORDS="~amd64"\nSRC_URI="https://example.invalid/source.tar.xz"\n')
        bootstrap_dir = root / "dev-lang/dart-bootstrap-bin"
        bootstrap_dir.mkdir(parents=True)
        (bootstrap_dir / "dart-bootstrap-bin-3.13.0_beta103_p1.ebuild").write_text(
            'BOOTSTRAP_VERSION="3.13.0-103.1.beta"\n'
            'SDK_URI="/channels/beta/release/"\n'
            'SLOT="3.13"\n'
        )
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        subprocess.run(["git", "add", "."], cwd=root, check=True)
        subprocess.run(["git", "-c", "commit.gpgsign=false", "-c", "user.email=t@example", "-c", "user.name=t", "commit", "-qm", "base"], cwd=root, check=True)

    def test_dry_run_real_git_repo_is_immutable_and_generates_isolated_tree(self):
        checkout_target = Path(updater.REPO_ROOT) / "dev-lang/dart/dart-3.14.0.ebuild"
        self.assertFalse(checkout_target.exists())
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.make_repo(root)
            staged, unstaged, untracked = root / "staged", root / "unstaged", root / "untracked"
            staged.write_text("staged\n"); subprocess.run(["git", "add", "staged"], cwd=root, check=True)
            unstaged.write_text("before\n"); subprocess.run(["git", "add", "unstaged"], cwd=root, check=True); unstaged.write_text("after\n")
            untracked.write_text("untracked\n")
            before_status = subprocess.check_output(["git", "status", "--porcelain=v1"], cwd=root)
            generated = []
            def command(cmd, **kwargs):
                if "generate_dart_ebuild.py" in " ".join(cmd):
                    target = Path(cmd[cmd.index("--ebuild") + 1]); target.write_text(target.read_text() + "# generated\n"); generated.append(target)
                if "verify_manifest.py" in " ".join(cmd):
                    target = Path(cmd[-1]); (target / "Manifest").write_text("DIST fixture 1 BLAKE2B dead SHA512 beef\n"); generated.append(target / "Manifest")
                return subprocess.CompletedProcess(cmd, 0, "")
            with patch.object(updater, "REPO_ROOT", root), patch.object(updater, "get_dart_release", return_value={"version": "3.14.0", "revision": "r"}), patch.object(updater, "check_branch_exists", return_value=False), patch.object(updater, "check_pr_exists", return_value=False), patch.object(updater, "check_superseding_release", return_value=False), patch.object(updater, "run_cmd", side_effect=command), patch.object(sys, "argv", ["updater", "--dry-run"]):
                self.assertEqual(updater.main(), 0)
            self.assertTrue(generated)
            self.assertEqual(subprocess.check_output(["git", "status", "--porcelain=v1"], cwd=root), before_status)
            self.assertEqual(staged.read_text(), "staged\n")
            self.assertEqual(unstaged.read_text(), "after\n")
            self.assertEqual(untracked.read_text(), "untracked\n")
        self.assertFalse(checkout_target.exists())

    def test_hypothetical_minor_reuses_reviewed_bootstrap_end_to_end(self):
        real_root = Path(__file__).resolve().parents[1]
        seed_314 = "version:3.14.0-226.0.dev"
        devtools_rev = "b" * 40
        binaryen_rev = "a" * 40
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.make_repo(root)
            (root / "scripts").mkdir()
            for helper in ("generate_dart_ebuild.py", "source_mirrors.py", "source_update_utils.py"):
                (root / "scripts" / helper).write_text(
                    (real_root / "scripts" / helper).read_text()
                )
            # Replace placeholder ebuild with realistic BDEPEND + src_prepare + generated markers.
            (root / "dev-lang/dart/dart-3.13.3.ebuild").write_text(
                'EAPI=8\nKEYWORDS="~amd64"\n'
                "# BEGIN GENERATED DART DEPS\n"
                "# old\n"
                "# END GENERATED DART DEPS\n"
                'BDEPEND="\n'
                '\t=dev-lang/dart-bootstrap-bin-3.13.0_beta103_p1-r0:3.13\n"\n'
                'src_prepare() {\n'
                '\tln -s "/opt/dart-bootstrap-3.13.0-103.1.beta" \\\n'
                '\t\ttools/sdks/dart-sdk || die\n'
                '}\n'
            )

            deps_fixture_dir = root / "sdk_fixture"
            deps_fixture_dir.mkdir()
            (deps_fixture_dir / "DEPS").write_text(
                "vars = {\n"
                f"    'sdk_tag': '{seed_314}',\n"
                f"    'devtools_rev': '{devtools_rev}',\n"
                "}\n"
                "deps = {\n"
                "    'sdk/tools/sdks/dart-sdk': {\n"
                "        'dep_type': 'cipd',\n"
                "        'packages': [{'package': 'dart/dart-sdk/${{platform}}', "
                f"'version': '{seed_314}'"
                "}],\n"
                "    },\n"
                "    'sdk/third_party/devtools': {\n"
                "        'dep_type': 'cipd',\n"
                "        'packages': [{'package': 'dart/third_party/flutter/devtools', "
                f"'version': 'git_revision:{devtools_rev}'"
                "}],\n"
                "    },\n"
                "    'sdk/third_party/binaryen/src': "
                "'https://chromium.googlesource.com/external/github.com/WebAssembly/binaryen@"
                f"{binaryen_rev}',\n"
                "}\n"
            )

            orig_run = subprocess.run
            observed = []

            def command(cmd, **kwargs):
                joined = " ".join(str(x) for x in cmd)
                if "generate_dart_ebuild.py" in joined:
                    real_cmd = [
                        str(cmd[0]),
                        str(root / "scripts" / "generate_dart_ebuild.py"),
                        *cmd[2:],
                        "--sdk-tree",
                        str(deps_fixture_dir),
                    ]
                    res = orig_run(real_cmd, check=True, text=True, capture_output=True)
                    ebuild_path = Path(cmd[cmd.index("--ebuild") + 1])
                    observed.append((ebuild_path.read_text(), (ebuild_path.parents[1] / "dart-bootstrap-bin" / "dart-bootstrap-bin-3.14.0_alpha226.ebuild").read_text(), (ebuild_path.parents[2] / "virtual" / "dart" / "dart-3.15.0.ebuild").read_text() if (ebuild_path.parents[2] / "virtual" / "dart" / "dart-3.15.0.ebuild").exists() else ""))
                    return res
                if "verify_manifest.py" in joined:
                    for directory in map(Path, cmd[2:]):
                        (directory / "Manifest").write_text("DIST fixture 1 BLAKE2B dead SHA512 beef\n")
                    return subprocess.CompletedProcess(cmd, 0, "")
                return subprocess.CompletedProcess(cmd, 0, "")

            with (
                patch.object(updater, "REPO_ROOT", root),
                patch.object(updater, "get_dart_release", return_value={"version": "3.15.0", "revision": "r" * 40}),
                patch.object(updater, "fetch_upstream_dart_sdk_tag", return_value=seed_314),
                patch.object(updater, "check_branch_exists", return_value=False),
                patch.object(updater, "check_pr_exists", return_value=False),
                patch.object(updater, "check_superseding_release", return_value=False),
                patch.object(updater, "run_cmd", side_effect=command),
                patch.object(sys, "argv", ["updater", "--dry-run"]),
            ):
                self.assertEqual(updater.main(), 0)

            self.assertEqual(len(observed), 2)
            ebuild_text, bootstrap_text, _ = observed[1]
            self.assertIn("=dev-lang/dart-bootstrap-bin-3.14.0_alpha226-r0:3.14", ebuild_text)
            self.assertIn('"/opt/dart-bootstrap-3.14.0-226.0.dev"', ebuild_text)
            self.assertIn(devtools_rev, ebuild_text)
            self.assertIn('SLOT="3.14"', bootstrap_text)

            # Unreviewed seed on hypothetical 3.15.0 must fail closed.
            with (
                patch.object(updater, "REPO_ROOT", root),
                patch.object(updater, "get_dart_release", return_value={"version": "3.15.0", "revision": "r" * 40}),
                patch.object(updater, "fetch_upstream_dart_sdk_tag", return_value="version:3.15.0-1.0.dev"),
                patch.object(updater, "check_branch_exists", return_value=False),
                patch.object(updater, "check_pr_exists", return_value=False),
                patch.object(updater, "check_superseding_release", return_value=False),
                patch.object(sys, "argv", ["updater", "--dry-run"]),
            ):
                self.assertEqual(updater.main(), 1)


if __name__ == "__main__":
    unittest.main()
