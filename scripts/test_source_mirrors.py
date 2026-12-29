import base64
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest import mock

import check_flutter_engine_dart_pins as pin_check
import source_mirrors


class SourceMirrorsTest(unittest.TestCase):
    def test_abseil_and_icu_mirrors_preserve_legacy_and_avoid_collisions(self):
        abseil_upstream = (
            "https://chromium.googlesource.com/chromium/src/third_party/"
            "abseil-cpp"
        )
        self.assertEqual(
            source_mirrors.resolve_stable_github_repository(
                abseil_upstream, use_chromium_abseil_mirror=False
            ),
            "https://github.com/abseil/abseil-cpp",
        )
        modern_abseil = source_mirrors.resolve_stable_github_repository(
            abseil_upstream, use_chromium_abseil_mirror=True
        )
        self.assertEqual(
            modern_abseil,
            "https://github.com/chromium-full-mirror/"
            "chromium_src_third_party_abseil-cpp",
        )
        self.assertEqual(
            source_mirrors.collision_free_distfile_name(
                modern_abseil,
                "ABSEIL_CPP",
                "ff6e8ce3e932c16cebd1611c8fc42c45080a0e55",
                default_prefix="flutter-dep",
            ),
            "flutter-dep-chromium-abseil-cpp-ff6e8ce3.tar.gz",
        )

        icu_repo = source_mirrors.resolve_stable_github_repository(
            "https://chromium.googlesource.com/chromium/deps/icu"
        )
        for prefix in ("dart-dep", "flutter-dep"):
            self.assertEqual(
                source_mirrors.collision_free_distfile_name(
                    icu_repo,
                    "ICU",
                    "5aa526207171ecadf31597f0980a7b7ad8872f33",
                    default_prefix=prefix,
                ),
                "dart-dep-chromium-icu-5aa52620.tar.gz",
            )


class VerifyGitilesArchivesTreeTest(unittest.TestCase):
    def test_verify_gitiles_archives_verifies_tree_sha(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            repo = work / "upstream"
            repo.mkdir()
            (repo / "README.txt").write_text("base line\n")
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(
                ["git", "config", "user.email", "ci@example.com"],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "CI"],
                cwd=repo,
                check=True,
            )
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(
                ["git", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "base"],
                cwd=repo,
                check=True,
            )
            base_rev = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repo, text=True
            ).strip()

            (repo / "README.txt").write_text("base line\npatched line\n")
            subprocess.run(["git", "add", "."], cwd=repo, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "commit.gpgsign=false",
                    "commit",
                    "-q",
                    "-m",
                    "fork patch",
                ],
                cwd=repo,
                check=True,
            )
            patch_rev = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repo, text=True
            ).strip()
            tree_rev = subprocess.check_output(
                ["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True
            ).strip()
            patch_bytes = subprocess.check_output(
                ["git", "diff", f"{base_rev}..{patch_rev}"], cwd=repo
            )
            patch_b64 = base64.b64encode(patch_bytes)

            tar_buf = io.BytesIO()
            with tarfile.open(fileobj=tar_buf, mode="w:gz") as tf:
                base_blob = b"base line\n"
                info = tarfile.TarInfo(f"shaderc-{base_rev}/README.txt")
                info.size = len(base_blob)
                tf.addfile(info, io.BytesIO(base_blob))
            tar_bytes = tar_buf.getvalue()

            patch_url = (
                "https://flutter.googlesource.com/third_party/shaderc/+/"
                f"{patch_rev}%5E%21?format=TEXT"
            )
            json_url = (
                "https://flutter.googlesource.com/third_party/shaderc/+/"
                f"{patch_rev}?format=JSON"
            )
            tar_url = f"https://github.com/google/shaderc/archive/{base_rev}.tar.gz"
            metadata = (
                ")]}'\n"
                + json.dumps({
                    "commit": patch_rev,
                    "tree": tree_rev,
                    "parents": [base_rev],
                })
            ).encode("utf-8")

            rendered = (
                f'SHADERC_REV="{base_rev}"\n'
                f'SHADERC_PATCH_REV="{patch_rev}"\n'
                'SHADERC_GIT="https://flutter.googlesource.com/third_party/shaderc"\n'
                'SRC_URI="\n'
                f"\thttps://github.com/google/shaderc/archive/${{SHADERC_REV}}.tar.gz\n"
                f"\t\t-> flutter-dep-shaderc-{base_rev[:8]}.tar.gz\n"
                '\t${SHADERC_GIT}/+/${SHADERC_PATCH_REV}%5E%21?format=TEXT\n'
                f"\t\t-> flutter-dep-shaderc-{patch_rev[:8]}.patch.b64\n"
                '"\n'
            )

            responses = {
                tar_url: tar_bytes,
                patch_url: patch_b64,
                json_url: metadata,
            }

            with mock.patch.object(
                pin_check, "_download_with_retry", side_effect=lambda u: responses[u]
            ):
                verified = pin_check.verify_gitiles_archives(
                    rendered, "3.50.2", "a" * 40, work / "tmp1"
                )
            self.assertTrue(
                any(f"tree={tree_rev[:12]}" in item for item in verified)
            )

            # Tamper with metadata tree SHA and ensure fail-closed verification.
            bad_metadata = (
                ")]}'\n"
                + json.dumps({
                    "commit": patch_rev,
                    "tree": "0" * 40,
                    "parents": [base_rev],
                })
            ).encode("utf-8")
            responses[json_url] = bad_metadata
            with mock.patch.object(
                pin_check, "_download_with_retry", side_effect=lambda u: responses[u]
            ):
                with self.assertRaisesRegex(ValueError, "Gitiles tree mismatch"):
                    pin_check.verify_gitiles_archives(
                        rendered, "3.50.2", "a" * 40, work / "tmp2"
                    )

    def test_verify_gitiles_archives_handles_empty_submodule_gitlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            sub_rev = "1" * 40
            # Build a repo containing a 160000 submodule gitlink entry.
            repo = work / "sw_repo"
            repo.mkdir()
            (repo / "src.txt").write_text("base\n")
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(
                ["git", "config", "user.email", "ci@example.com"],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "CI"],
                cwd=repo,
                check=True,
            )
            subprocess.run(["git", "add", "src.txt"], cwd=repo, check=True)
            subprocess.run(
                [
                    "git",
                    "update-index",
                    "--add",
                    "--cacheinfo",
                    f"160000,{sub_rev},third_party/sub",
                ],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "base"],
                cwd=repo,
                check=True,
            )
            base_rev = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repo, text=True
            ).strip()

            (repo / "src.txt").write_text("base\npatched\n")
            subprocess.run(["git", "add", "src.txt"], cwd=repo, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "commit.gpgsign=false",
                    "commit",
                    "-q",
                    "-m",
                    "fork",
                ],
                cwd=repo,
                check=True,
            )
            patch_rev = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=repo, text=True
            ).strip()
            tree_rev = subprocess.check_output(
                ["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True
            ).strip()
            patch_bytes = subprocess.check_output(
                ["git", "diff", f"{base_rev}..{patch_rev}"], cwd=repo
            )
            patch_b64 = base64.b64encode(patch_bytes)

            tar_buf = io.BytesIO()
            with tarfile.open(fileobj=tar_buf, mode="w:gz") as tf:
                base_blob = b"base\n"
                info = tarfile.TarInfo(f"swiftshader-{base_rev}/src.txt")
                info.size = len(base_blob)
                tf.addfile(info, io.BytesIO(base_blob))
                dir_info = tarfile.TarInfo(
                    f"swiftshader-{base_rev}/third_party/sub"
                )
                dir_info.type = tarfile.DIRTYPE
                dir_info.mode = 0o755
                tf.addfile(dir_info)
            tar_bytes = tar_buf.getvalue()

            repo_url = "https://flutter.googlesource.com/third_party/swiftshader"
            patch_url = f"{repo_url}/+/{patch_rev}%5E%21?format=TEXT"
            json_url = f"{repo_url}/+/{patch_rev}?format=JSON"
            tp_tree_url = f"{repo_url}/+/{base_rev}/third_party/?format=JSON"
            tar_url = (
                f"https://github.com/google/swiftshader/archive/{base_rev}.tar.gz"
            )
            rendered = (
                f'SWIFTSHADER_REV="{base_rev}"\n'
                f'SWIFTSHADER_PATCH_REV="{patch_rev}"\n'
                f'SWIFTSHADER_GIT="{repo_url}"\n'
                'SRC_URI="\n'
                f"\thttps://github.com/google/swiftshader/archive/"
                "${SWIFTSHADER_REV}.tar.gz\n"
                f"\t\t-> flutter-dep-swiftshader-{base_rev[:8]}.tar.gz\n"
                '\t${SWIFTSHADER_GIT}/+/${SWIFTSHADER_PATCH_REV}%5E%21?format=TEXT\n'
                f"\t\t-> flutter-dep-swiftshader-{patch_rev[:8]}.patch.b64\n"
                '"\n'
            )
            responses = {
                tar_url: tar_bytes,
                patch_url: patch_b64,
                json_url: (
                    ")]}'\n"
                    + json.dumps({
                        "commit": patch_rev,
                        "tree": tree_rev,
                        "parents": [base_rev],
                    })
                ).encode("utf-8"),
                tp_tree_url: (
                    ")]}'\n"
                    + json.dumps({
                        "entries": [
                            {
                                "mode": 0o160000,
                                "type": "commit",
                                "id": sub_rev,
                                "name": "sub",
                            }
                        ]
                    })
                ).encode("utf-8"),
            }

            with mock.patch.object(
                pin_check, "_download_with_retry", side_effect=lambda u: responses[u]
            ):
                verified = pin_check.verify_gitiles_archives(
                    rendered, "3.50.2", "a" * 40, work / "tmp1"
                )
            self.assertTrue(
                any(f"tree={tree_rev[:12]}" in item for item in verified)
            )

            # Reject patches attempting to touch Subproject commits.
            bad_patch = base64.b64encode(
                b"diff --git a/third_party/sub b/third_party/sub\n"
                b"+Subproject commit " + b"2" * 40 + b"\n"
            )
            responses[patch_url] = bad_patch
            with mock.patch.object(
                pin_check, "_download_with_retry", side_effect=lambda u: responses[u]
            ):
                with self.assertRaisesRegex(
                    ValueError, "unsupported submodule change"
                ):
                    pin_check.verify_gitiles_archives(
                        rendered, "3.50.2", "a" * 40, work / "tmp2"
                    )


if __name__ == "__main__":
    unittest.main()
