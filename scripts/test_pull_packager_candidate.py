#!/usr/bin/env python3
"""Exercise the receiver's cache-only path without a live overlay or credentials."""

import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("test-pull-packager-candidate.sh").resolve()
PACKAGE = Path("app-misc/demo")
RECIPE = PACKAGE / "demo-1.0.ebuild"
MANIFEST = PACKAGE / "Manifest"
CACHE = Path("metadata/md5-cache/app-misc/demo-1.0")
BODY = b'EAPI=8\nDESCRIPTION="Test recipe"\nSLOT=0\n'


class CandidateCacheTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.base = self.root / "overlay"
        self.candidate = self.root / "candidate"
        self.base.mkdir()
        self.candidate.mkdir()
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q")
        self.write(self.base, Path("metadata/layout.conf"), b"cache-formats = md5-dict\n")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.base, env=self.env)

    def write(self, root, relative, body):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)

    def base_commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=test", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")

    def package(self, root):
        self.write(root, RECIPE, BODY)
        self.write(root, MANIFEST, b"DIST artifact 1 SHA256 " + b"a" * 64 + b"\n")

    def cache(self, body=BODY, extra=b""):
        digest = hashlib.md5(body, usedforsecurity=False).hexdigest().encode()
        self.write(self.candidate, CACHE, b"DEFINED_PHASES=-\n_md5_=" + digest + b"\n" + extra)

    def apply(self, require_cache, ok):
        result = subprocess.run(
            ["bash", str(SCRIPT), str(self.candidate), "--apply-only", str(require_cache).lower()],
            cwd=self.base, env=self.env, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        if not ok:
            self.assertEqual(self.git("status", "--porcelain"), b"")

    def test_legacy_without_cache_remains_valid(self):
        self.base_commit()
        self.package(self.candidate)
        self.apply(False, True)
        self.assertEqual(self.git("diff", "--cached", "--name-only").decode().splitlines(),
                         [str(MANIFEST), str(RECIPE)])

    def test_required_cache_missing_fails_without_staging(self):
        self.base_commit()
        self.package(self.candidate)
        self.apply(True, False)

    def test_native_new_recipe_and_cache(self):
        self.base_commit()
        self.package(self.candidate)
        self.cache()
        self.apply(True, True)
        self.assertEqual(self.git("diff", "--cached", "--name-only").decode().splitlines(),
                         [str(MANIFEST), str(RECIPE), str(CACHE)])
        self.assertEqual((self.base / CACHE).read_bytes(), (self.candidate / CACHE).read_bytes())

    def test_cache_only_repair(self):
        self.package(self.base)
        self.base_commit()
        self.package(self.candidate)
        self.cache()
        self.apply(True, True)
        self.assertEqual(self.git("diff", "--cached", "--name-only"), (str(CACHE) + "\n").encode())

    def test_cache_without_opt_in_is_rejected(self):
        self.base_commit()
        self.package(self.candidate)
        self.cache()
        self.apply(False, False)

    def test_cache_without_exact_staged_recipe_is_rejected(self):
        self.package(self.base)
        self.base_commit()
        self.cache()
        self.apply(True, False)

    def test_cache_with_wrong_digest_is_rejected(self):
        self.base_commit()
        self.package(self.candidate)
        self.cache(b"wrong")
        self.apply(True, False)

    def test_cache_with_duplicate_phase_field_is_rejected(self):
        self.base_commit()
        self.package(self.candidate)
        self.cache(extra=b"DEFINED_PHASES=install\n")
        self.apply(True, False)


if __name__ == "__main__":
    unittest.main()
