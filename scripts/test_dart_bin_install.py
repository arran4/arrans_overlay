from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github/workflows/dev-lang-dart-bin-update.yaml"
VERSION = "99.2.3"


class DartBinaryInstallTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        shutil.copy(ROOT / "scripts/maintain_virtuals.py", scripts)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        self.env = {
            **os.environ,
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "ebuild_category": "dev-lang",
            "ebuild_name": "dart-bin",
            "description": "Dart SDK",
            "homepage": "https://dart.dev/",
        }

    def run_bash(self, command, *args):
        result = subprocess.run(
            ["bash", "-euo", "pipefail", "-c", command, "test", *map(str, args)],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def command_fixture(self, name, body):
        path = self.root / "bin" / name
        path.write_text(f"#!/bin/sh\n{body}\n")
        path.chmod(0o755)

    def generate(self, has_x86):
        self.command_fixture("curl", "printf '%s\\n' '{\"version\":\"" + VERSION + "\"}'")
        self.command_fixture("wget", f"exit {0 if has_x86 else 1}")
        self.command_fixture("g2", 'test "$1 $2" = "manifest upsert-from-url"')
        step = WORKFLOW.read_text().split("        id: process_releases\n        run: |\n", 1)[1]
        self.run_bash(textwrap.dedent(step.split("\n      - name:", 1)[0]))
        return self.root / f"dev-lang/dart-bin/dart-bin-{VERSION}.ebuild"

    def check_install(self, ebuild):
        work_dir = self.root / "dist archive"
        sdk = work_dir / "dart-sdk"
        for path in ("bin/utils", "lib", "tool dir"):
            (sdk / path).mkdir(parents=True)
        for path in ("bin/dart", "bin/utils/tool", "tool dir/another tool"):
            file = sdk / path
            file.write_text("#!/bin/sh\nprintf '%s\\n' 'sdk launcher'\n")
            file.chmod(0o755)
        (sdk / "lib/object.json").write_text("{}\n")
        (sdk / "bin/dartaotruntime").symlink_to("dart")
        image = self.root / "package image"
        image.mkdir()
        helpers = ROOT / "scripts/testdata/dart-bin-install/gentoo-helpers.bash"
        self.run_bash(
            'WORKDIR=$1 ED=$2 T=$3 PV=$4 P=dart-bin-$4; source "$5"; source "$6"; src_install',
            work_dir, image, self.root, VERSION, helpers, ebuild,
        )
        installed = image / "opt/dart-sdk"
        self.assertTrue(sdk.is_dir(), "src_install moved or removed the unpacked SDK")
        for path in ("bin/dart", "bin/utils/tool", "tool dir/another tool"):
            self.assertEqual((installed / path).stat().st_mode & 0o777, 0o755)
        self.assertEqual((installed / "lib/object.json").stat().st_mode & 0o777, 0o644)
        self.assertEqual((installed / "lib/object.json").read_text(), "{}\n")
        self.assertEqual(os.readlink(installed / "bin/dartaotruntime"), "dart")
        launcher = image / "opt/bin/dart"
        self.assertEqual(os.readlink(launcher), "../dart-sdk/bin/dart")
        self.assertEqual(subprocess.check_output([launcher], text=True), "sdk launcher\n")

    def test_future_release_without_ia32_archive(self):
        ebuild = self.generate(has_x86=False)
        self.assertNotIn("~x86", ebuild.read_text())
        self.check_install(ebuild)

    def test_future_release_with_ia32_archive(self):
        ebuild = self.generate(has_x86=True)
        self.assertIn("~x86", ebuild.read_text())
        self.assertIn("dartsdk-linux-ia32-release.zip", ebuild.read_text())
        self.check_install(ebuild)

    def test_current_packaged_revision(self):
        ebuilds = list((ROOT / "dev-lang/dart-bin").glob("dart-bin-*.ebuild"))
        latest = subprocess.check_output(
            ["sort", "-V"], input="\n".join(map(str, ebuilds)), text=True
        ).splitlines()[-1]
        self.check_install(latest)


if __name__ == "__main__":
    unittest.main()
