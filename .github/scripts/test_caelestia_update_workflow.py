#!/usr/bin/env python3
"""Regression checks for the Caelestia updater's branch and cache safeguards."""

from pathlib import Path

workflow = Path(".github/workflows/caelestia-stack-update.yaml").read_text(encoding="utf-8")

# Reuse the fixed branch even while its PR is open. Read current versions from
# that branch so a scheduled run does not regenerate it from main or drop fixes.
checkout = workflow.index("- name: Check out persistent update branch")
versions = workflow.index("- name: Get Latest Upstream Releases")
generate = workflow.index("- name: Update Ebuilds")
commit = workflow.index("- name: Commit and push update safely")
assert checkout < versions < generate < commit
assert 'git switch --create "$BRANCH" "origin/$BRANCH"' in workflow
assert 'git merge-base --is-ancestor HEAD origin/main' in workflow
assert 'git merge --ff-only origin/main' in workflow
assert "if: steps.branch.outputs.skip != 'true'" in workflow
assert "Preserve active Caelestia update PR" not in workflow

# A remote branch update must be a normal fast-forward push; another writer's
# intervening commits must cause a rejected push rather than lost history.
assert 'git push origin "HEAD:refs/heads/$BRANCH"' in workflow
assert "peter-evans/create-pull-request" not in workflow
assert "git push --force" not in workflow
assert "git push -f" not in workflow
assert "git reset --hard" not in workflow
assert "git diff --cached --quiet" in workflow
assert 'gh pr list --state open --head "$BRANCH" --base main' in workflow
assert 'gh pr create --head "$BRANCH" --base main' in workflow

# The generator must create new version files, not overwrite an existing ebuild
# that may have been adjusted while its PR was under review.
assert workflow.count('Refusing to overwrite existing ebuild') == 3

# g2's md5-dict is not an md5-cache file: multiline dependency fields copied
# verbatim into md5-cache caused g2 lint failures on the original update.
assert "cp metadata/md5-dict/" not in workflow
# Metadata unavailable on discovery runners must preserve cache, not hide other failures.
assert "g2 cache generate --skip-on-unavailable-metadata gui-apps/caelestia-shell" in workflow
assert "g2 cache generate --skip-on-unavailable-metadata dev-qt/m3shapes" in workflow
assert "cancel-in-progress: false" in workflow

print("Caelestia updater workflow checks passed")

# Exercise actual preflight behavior on two dependent patches, not merely
# checks for strings in YAML. The second patch only applies after the first.
import hashlib
import io
import subprocess
import tarfile
import tempfile

helper = Path(".github/scripts/verify_caelestia_patches.py").resolve()
with tempfile.TemporaryDirectory() as work:
    root = Path(work) / "caelestia-shell"
    files = root / "files"
    files.mkdir(parents=True)
    ebuild = root / "caelestia-shell-3.0.ebuild"
    ebuild.write_text('PATCHES=(\n\t"${FILESDIR}/${PN}-first.patch"\n\t"${FILESDIR}/${PN}-second.patch"\n)\n')
    archive = Path(work) / "upstream.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        payload = b"one\n"
        member = tarfile.TarInfo("shell-3.0/file.txt")
        member.size = len(payload)
        tar.addfile(member, io.BytesIO(payload))
    data = archive.read_bytes()
    manifest = root / "Manifest"
    manifest.write_text(
        f"DIST {ebuild.stem}.tar.gz {len(data)} BLAKE2B {hashlib.blake2b(data).hexdigest()} SHA512 {hashlib.sha512(data).hexdigest()}\n"
    )
    (files / "caelestia-shell-first.patch").write_text(
        "--- a/file.txt\n+++ b/file.txt\n@@ -1 +1 @@\n-one\n+two\n"
    )
    second = files / "caelestia-shell-second.patch"
    second.write_text("--- a/file.txt\n+++ b/file.txt\n@@ -1 +1 @@\n-two\n+three\n")
    command = ["python3", str(helper), str(ebuild), str(archive)]
    assert subprocess.run(command, capture_output=True).returncode == 0
    second.write_text("--- a/file.txt\n+++ b/file.txt\n@@ -1 +1 @@\n-stale\n+three\n")
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode != 0 and "second.patch no longer applies" in result.stderr
    archive.write_bytes(data + b"corruption")
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode != 0 and "does not match Manifest" in result.stderr

assert workflow.count("verify_candidate \"https://github.com/caelestia-dots/") == 2
assert "verify_caelestia_patches.py" in workflow
