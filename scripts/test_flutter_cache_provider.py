"""Exercise the installed wrapper scripts with two tiny, distinguishable SDKs.

This test substitutes only ebuild install-time variables and the fixed /opt path;
both shells execute the production launchers, not a copy of their logic.
"""

import argparse
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
WRAPPERS = {
    "source": ROOT / "dev-lang/flutter/files/flutter-wrapper-cache-v2",
    "binary": ROOT / "dev-lang/flutter-bin/files/flutter-bin-wrapper-cache-v2",
}
VERSION = "3.47.8"


class FlutterCacheTest(unittest.TestCase):
    def test_source_ebuilds_install_provider_specific_wrapper(self):
        ebuilds = sorted((ROOT / "dev-lang/flutter").glob("*.ebuild"))
        self.assertTrue(ebuilds)
        for ebuild in ebuilds:
            with self.subTest(ebuild=ebuild.name):
                self.assertIn('${FILESDIR}/flutter-wrapper-cache-v2"', ebuild.read_text())

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.cache = self.root / "xdg cache"
        self.pub = self.root / "explicit pub cache"
        self.pub.mkdir()
        self.canary = self.pub / "unrelated.txt"
        self.canary.write_text("caller data")
        self.canary.chmod(0o400)
        self.launchers = {provider: self.make_bundle(provider) for provider in WRAPPERS}

    def make_bundle(self, provider):
        sdk = self.root / provider
        bin_dir = sdk / "bin"
        cache = bin_dir / "cache"
        cache.mkdir(parents=True)
        (cache / "provider").write_text(provider)
        (cache / f"{provider}-only").write_text("seed")
        # Historical source ships this expanded seed. The canary belongs to the
        # caller, not the simulated package. Do not allow the seed to chmod it.
        if provider == "source":
            (sdk / ".pub-cache").mkdir()
            (sdk / ".pub-cache" / "package-seed").write_text("bundled")
        flutter = bin_dir / "flutter"
        flutter.write_text(
            '#!/bin/sh\nset -eu\n'
            'printf "%s\\n" "$FLUTTER_CACHE_DIR" "$PUB_CACHE"\n'
            'cat "$FLUTTER_CACHE_DIR/provider"\n'
        )
        flutter.chmod(0o755)
        launcher = self.root / f"launch-{provider}"
        rendered = (
            WRAPPERS[provider].read_text()
            .replace("/opt/flutter", str(sdk))
            .replace("@PV@", VERSION)
            .replace("@PVR@", VERSION)
        )
        launcher.write_text(rendered)
        launcher.chmod(0o755)
        return launcher

    def invoke(self, provider, *, explicit=None):
        env = {
            "PATH": os.environ["PATH"],
            "HOME": str(self.root),
            "XDG_CACHE_HOME": str(self.cache),
            "PUB_CACHE": str(self.pub),
        }
        if explicit is not None:
            env["FLUTTER_CACHE_DIR"] = str(explicit)
        return subprocess.run(
            [self.launchers[provider], "--version"], env=env, text=True, capture_output=True
        )
    def launch(self, provider, *, explicit=None):
        result = self.invoke(provider, explicit=explicit)
        self.assertEqual(result.returncode, 0, result.stderr)
        cache, pub, actual = result.stdout.splitlines()
        self.assertEqual(Path(pub), self.pub)
        self.assertEqual(actual, provider)
        return Path(cache)

    def check_switch(self, first, second):
        first_cache = self.launch(first)
        second_cache = self.launch(second)
        self.assertNotEqual(first_cache, second_cache)
        self.assertTrue((first_cache / f"{first}-only").is_file())
        self.assertFalse((second_cache / f"{first}-only").exists())
        replay = first_cache / f"{first}-only"
        replay.write_text("user changed")
        self.assertEqual(self.launch(first), first_cache)
        self.assertEqual(replay.read_text(), "user changed")

    def test_source_then_binary_at_same_version(self):
        self.check_switch("source", "binary")

    def test_binary_then_source_at_same_version(self):
        self.check_switch("binary", "source")

    def test_explicit_cache_rejects_another_provider_without_mutation(self):
        for first, second in (("source", "binary"), ("binary", "source")):
            with self.subTest(first=first):
                explicit = self.root / f"explicit-{first}"
                self.assertEqual(self.launch(first, explicit=explicit), explicit)
                result = self.invoke(second, explicit=explicit)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("choose a fresh FLUTTER_CACHE_DIR", result.stderr)
                self.assertEqual((explicit / "provider").read_text(), first)
                self.assertFalse((explicit / f"{second}-only").exists())
                self.assertEqual(self.launch(first, explicit=explicit), explicit)

    def test_explicit_cache_rejects_preexisting_sdk_filename(self):
        explicit = self.root / "conflicting cache"
        explicit.mkdir()
        canary = explicit / "provider"
        canary.write_text("caller file blocking seed")
        canary.chmod(0o400)
        result = self.invoke("source", explicit=explicit)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already contains provider", result.stderr)
        self.assertEqual(canary.read_text(), "caller file blocking seed")
        self.assertEqual(canary.stat().st_mode & 0o777, 0o400)
        self.assertFalse((explicit / "source-only").exists())
        self.assertFalse((explicit / ".gentoo-sdk-identity").exists())

    def test_explicit_paths_preserve_user_data_and_modes(self):
        explicit = self.root / "explicit artifacts"
        explicit.mkdir()
        for provider in WRAPPERS:
            with self.subTest(provider=provider):
                provider_dir = explicit / provider
                provider_dir.mkdir()
                canary = provider_dir / "my-data.txt"
                canary.write_text("custom")
                canary.chmod(0o400)
                self.assertEqual(self.launch(provider, explicit=provider_dir), provider_dir)
                self.assertEqual(self.launch(provider, explicit=provider_dir), provider_dir)
                self.assertEqual(canary.read_text(), "custom")
                self.assertEqual(canary.stat().st_mode & 0o777, 0o400)
                self.assertEqual(self.canary.read_text(), "caller data")
                self.assertEqual(self.canary.stat().st_mode & 0o777, 0o400)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for provider, default in WRAPPERS.items():
        parser.add_argument(f"--{provider}", type=Path, default=default)
    args, unittest_args = parser.parse_known_args()
    WRAPPERS.update(vars(args))
    unittest.main(argv=[__file__, *unittest_args])
