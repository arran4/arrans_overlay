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
helper_text = Path(".github/scripts/caelestia_publication.sh").read_text()
assert "git merge --ff-only origin/main" in helper_text
assert "resume_head" in workflow
assert "if:" not in workflow[versions:workflow.index("id: versions", versions)]
assert "git push --force-with-lease=" in helper_text
assert "git merge-base --is-ancestor" in helper_text
assert "git add -A" not in helper_text
assert "gh pr edit" not in helper_text
assert "persist-credentials: false" in workflow
assert "gh pr comment" in helper_text
assert "gh pr create" in helper_text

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

# The body helper is exercised with both new and legacy PR descriptions.
body_helper = Path(".github/scripts/caelestia_pr_body.py").resolve()
with tempfile.TemporaryDirectory() as tmp:
    body = Path(tmp) / "body.md"
    body.write_text("Maintainer notes: hold until fixed.\n")
    command = ["python3", str(body_helper), str(body), "a"*40, "2.7.0", "2.0.0", "b"*40, "c"*40]
    rendered = subprocess.check_output(command, text=True)
    assert rendered.startswith("Maintainer notes: hold until fixed.\n")
    assert "Shell: `v2.7.0`" in rendered and "CLI: `v2.0.0`" in rendered
    body.write_text(rendered + "\nMore maintainer notes.\n")
    command[3] = "d"*40
    updated = subprocess.check_output(command, text=True)
    assert updated.count("caelestia-updater:begin") == 1
    assert "a"*40 not in updated and "d"*40 in updated
    assert updated.endswith("More maintainer notes.\n")
    body.write_text("Human text\n<!-- caelestia-updater:end -->")
    assert subprocess.run(command, capture_output=True).returncode != 0

# Test the actual helper against a disposable native Git remote. No GitHub
# credentials, network or production refs are used.
import os
import json
helper = Path(".github/scripts/caelestia_publication.sh").resolve()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    repo = root / "repo"
    remote = root / "remote.git"
    def git(*args, cwd=repo):
        return subprocess.check_output(["git", *args], cwd=cwd, text=True, stderr=subprocess.PIPE).strip()
    git("init", "--bare", str(remote), cwd=root)
    repo.mkdir()
    git("init", "-b", "main")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@example.test")
    (repo / "README").write_text("fixture")
    git("add", "README")
    git("commit", "-m", "base")
    git("remote", "add", "origin", str(remote))
    git("push", "origin", "main", "main:refs/heads/update-caelestia-stack")
    sha = git("rev-parse", "HEAD")
    shim = root / "gh"
    shim.write_text("#!/bin/sh\ncase \"$1 $2\" in 'pr list') printf '%s' \"$FIXTURE_PR\";; 'auth setup-git'|'pr comment'|'pr create') :;; *) exit 2;; esac\n")
    shim.chmod(0o700)
    output = root / "output"
    env = dict(os.environ, PATH=str(root)+":"+os.environ["PATH"], GITHUB_OUTPUT=str(output), RUNNER_TEMP=str(root), SHELL_VER="2.7", CLI_VER="2.0", M3_PIN="a"*40, QS_PIN="b"*40)
    import shutil
    shutil.copy(body_helper, root/"caelestia_pr_body.py")
    def run(mode, **extra):
        return subprocess.run(["bash", str(helper), mode], cwd=repo, env=env|extra, capture_output=True, text=True)
    for draft, resume, skip in ((True, "", True), (False, "", True), (True, sha, True), (False, sha, False)):
        output.write_text("")
        git("switch", "main")
        if git("branch", "--list", "update-caelestia-stack"):
            git("branch", "-D", "update-caelestia-stack")
        pr = json.dumps([{"number":1260,"isDraft":draft,"headRefOid":sha}])
        result = run("prepare", FIXTURE_PR=pr, RESUME_HEAD=resume)
        assert result.returncode == 0, result.stderr
        assert ("skip=true" in output.read_text()) == skip
        assert "remote="+sha in output.read_text()
    env.update(FIXTURE_PR=pr, EXPECTED_REMOTE=sha, EXPECTED_LOCAL=sha, EXPECTED_PR="1260")
    (repo/"README").write_text("unrelated change")
    result = run("publish")
    assert result.returncode != 0 and "Unexpected" in result.stdout
    assert git("diff", "--cached", "--name-only") == ""
    git("restore", "README")
    candidate = repo/"gui-apps/caelestia-shell/caelestia-shell-2.7.ebuild"
    candidate.parent.mkdir(parents=True)
    candidate.write_text("EAPI=8\n")
    result = run("publish")
    assert result.returncode == 0, result.stdout+result.stderr
    new = git("rev-parse", "HEAD")
    assert new != sha and git("rev-parse", "HEAD^") == sha
    assert git("ls-remote", "origin", "refs/heads/update-caelestia-stack").split()[0] == new
    assert git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD") == str(candidate.relative_to(repo))
print("Native disposable publication and draft/ready resume guards passed")
