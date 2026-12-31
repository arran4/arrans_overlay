"""Offline fixtures exercise the real snapshot and transport entry points."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
GIT = shutil.which("git")
URLS = {
    "guru": "https://github.com/gentoo-mirror/guru.git",
    "hyproverlay": "https://codeberg.org/hyproverlay/hyproverlay.git",
}


class MasterSnapshotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.bin = self.path / "bin"
        self.bin.mkdir()
        self.env = os.environ.copy()
        self.env.update(PATH=f"{self.bin}:{self.env['PATH']}", GIT_CONFIG_NOSYSTEM="1",
                        GIT_CONFIG_GLOBAL="/dev/null", REAL_GIT=GIT,
                        CLONE_LOG=str(self.path / "attempts"))
        for var in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_CONFIG_COUNT"):
            self.env.pop(var, None)
        self.pins = {}
        for name in URLS:
            repo = self.path / name
            repo.mkdir()
            self.git(repo, "init", "-q")
            self.git(repo, "config", "user.email", "fixture@example.invalid")
            self.git(repo, "config", "user.name", "Fixture")
            (repo / "metadata").mkdir()
            (repo / "metadata/layout.conf").write_text("masters = gentoo\n")
            (repo / "content").write_text(f"master: {name}\n")
            (repo / "link").symlink_to("content")
            (repo / "executable").write_text("#!/bin/sh\n")
            (repo / "executable").chmod(0o755)
            self.git(repo, "add", ".")
            self.git(repo, "commit", "-qm", "fixture")
            self.pins[name] = self.git(repo, "rev-parse", "HEAD").strip()
        # Rewrite only the fixed test URLs to local repositories, leaving the
        # actual configured remote URL and all Git object checks intact.
        for i, (name, url) in enumerate(URLS.items()):
            self.env[f"GIT_CONFIG_KEY_{i}"] = f"url.{(self.path / name).as_uri()}.insteadOf"
            self.env[f"GIT_CONFIG_VALUE_{i}"] = url
        self.env.update(GIT_CONFIG_COUNT="3", GIT_CONFIG_KEY_2="protocol.file.allow",
                        GIT_CONFIG_VALUE_2="always")
        self.wrapper("sleep", "#!/bin/bash\nexit 0\n")
        self.wrapper("git", """#!/bin/bash
if [[ $1 == clone ]]; then
    echo "$*" >> "$CLONE_LOG"
    # Fail only hyproverlay, to expose required-master behavior.
    if [[ "$*" == *codeberg.org* && -n ${FAIL_MODE:-} ]]; then
        count=$(grep -c codeberg.org "$CLONE_LOG")
        if [[ $FAIL_MODE == transient && $count == 1 ]]; then
            echo "fatal: expected flush after ref listing" >&2
            exit 128
        elif [[ $FAIL_MODE == permanent ]]; then
            echo "fatal: repository access HTTP 504" >&2
            exit 128
        elif [[ $FAIL_MODE == limit ]]; then
            echo "fatal: unable to access: HTTP 429" >&2
            exit 128
        elif [[ $FAIL_MODE == missing ]]; then
            echo "fatal: repository not found" >&2
            exit 128
        fi
    fi
fi
exec "$REAL_GIT" "$@"
""")

    def wrapper(self, name, body):
        path = self.bin / name
        path.write_text(body)
        path.chmod(0o755)

    def git(self, repo, *args):
        return subprocess.run([GIT, "-C", str(repo), *args], env=self.env,
                              check=True, capture_output=True, text=True).stdout

    def invoke(self, mode, archive, checkout, *extra):
        return subprocess.run(["bash", str(ROOT / "scripts/gentoo-master-snapshot.sh"), mode,
                               str(archive), str(checkout), *extra],
                              env=self.env, capture_output=True, text=True)

    def counts(self):
        text = (self.path / "attempts").read_text()
        return text.count("github.com"), text.count("codeberg.org")

    def test_create_once_and_reuse_exact_bytes_without_network(self):
        self.env["FAIL_MODE"] = "transient"
        archive, checkout = self.path / "masters.tar.gz", self.path / "first"
        result = self.invoke("create", archive, checkout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.counts(), (1, 2))
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        # A second extraction must not fetch even when the upstream is blocked.
        self.env["FAIL_MODE"] = "limit"
        for name in ("matrix-one", "matrix-two"):
            dest = self.path / name
            result = self.invoke("extract", archive, dest, digest)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            for master in URLS:
                self.assertEqual(self.git(dest / master, "rev-parse", "HEAD").strip(), self.pins[master])
                self.assertTrue((dest / master / "link").is_symlink())
                self.assertTrue(os.access(dest / master / "executable", os.X_OK))
        self.assertEqual(self.counts(), (1, 2))

    def test_required_master_rate_limit_no_retry_no_snapshot(self):
        self.env["FAIL_MODE"] = "limit"
        archive, checkout = self.path / "masters.tar.gz", self.path / "first"
        result = self.invoke("create", archive, checkout)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("rate limited; no further attempts", result.stderr)
        self.assertEqual(self.counts(), (1, 1))
        self.assertFalse(archive.exists())
        self.assertFalse(checkout.exists())

    def test_required_master_transient_budget_exhaustion_no_snapshot(self):
        self.env["FAIL_MODE"] = "permanent"
        archive, checkout = self.path / "masters.tar.gz", self.path / "first"
        result = self.invoke("create", archive, checkout)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("retry budget exhausted", result.stderr)
        self.assertEqual(self.counts(), (1, 3))
        self.assertFalse(archive.exists())
        self.assertFalse(checkout.exists())

    def test_nontransient_error_no_retry(self):
        self.env["FAIL_MODE"] = "missing"
        archive, checkout = self.path / "masters.tar.gz", self.path / "first"
        result = self.invoke("create", archive, checkout)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("non-transient", result.stderr)
        self.assertEqual(self.counts(), (1, 1))

    def test_corrupt_archive_fails_before_extraction(self):
        archive, checkout = self.path / "masters.tar.gz", self.path / "first"
        result = self.invoke("create", archive, checkout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        with archive.open("ab") as out:
            out.write(b"modified")
        dest = self.path / "second"
        result = self.invoke("extract", archive, dest, digest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("digest mismatch", result.stderr)
        self.assertFalse(dest.exists())

    def test_digest_valid_but_provenance_mismatched_fails(self):
        archive, checkout = self.path / "masters.tar.gz", self.path / "first"
        result = self.invoke("create", archive, checkout)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        # Repack valid bytes with a deliberately invalid recorded commit.
        provenance = checkout / "provenance.tsv"
        provenance.write_text(provenance.read_text().replace(self.pins["guru"], "0" * 40))
        subprocess.run(["tar", "-C", str(checkout), "-czf", str(archive),
                        "guru", "hyproverlay", "provenance.tsv"], check=True)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        dest = self.path / "second"
        result = self.invoke("extract", archive, dest, digest)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("provenance mismatch", result.stderr)
        self.assertFalse(dest.exists())

    def test_exact_pinned_commit_is_not_moved_head(self):
        for name in URLS:
            path = self.path / name
            (path / "content").write_text("new tip\n")
            self.git(path, "add", "content")
            self.git(path, "commit", "-qm", "new tip")
        archive, checkout = self.path / "masters.tar.gz", self.path / "first"
        result = self.invoke("create", archive, checkout, self.pins["guru"], self.pins["hyproverlay"])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name in URLS:
            self.assertEqual(self.git(checkout / name, "rev-parse", "HEAD").strip(), self.pins[name])


if __name__ == "__main__":
    unittest.main()
