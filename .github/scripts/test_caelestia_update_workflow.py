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

# Test the actual helper against a disposable native Git remote. No GitHub
# credentials, network or production refs are used.
import os
import json
import subprocess
import tempfile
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
    # A wrong explicit resume cannot select a different candidate.
    git("switch", "main")
    git("branch", "-D", "update-caelestia-stack")
    assert run("prepare", FIXTURE_PR=pr, RESUME_HEAD="f"*40).returncode != 0
    env.update(FIXTURE_PR=pr, EXPECTED_REMOTE=sha, EXPECTED_LOCAL=sha, EXPECTED_PR="1260")
    (repo/"README").write_text("unrelated change")
    result = run("publish")
    assert result.returncode != 0 and "Unexpected" in result.stdout
    assert git("diff", "--cached", "--name-only") == ""
    git("restore", "README")
    candidate = repo/"gui-apps/caelestia-shell/caelestia-shell-2.7.ebuild"
    candidate.parent.mkdir(parents=True)
    candidate.write_text("EAPI=8\n")
    # A maintainer placing the PR on hold while generation was running wins.
    draft_pr = json.dumps([{"number":1260,"isDraft":True,"headRefOid":sha}])
    result = run("publish", FIXTURE_PR=draft_pr)
    assert result.returncode == 0 and "no candidate was published" in result.stdout
    assert git("ls-remote", "origin", "refs/heads/update-caelestia-stack").split()[0] == sha
    # A concurrent remote update during publication must fail the actual lease.
    rival = git("commit-tree", git("rev-parse", "HEAD^{tree}"), "-p", sha, "-m", "concurrent maintainer")
    git("push", "origin", rival+":refs/heads/fixture-rival")
    original_shim = shim.read_text()
    shim.write_text(original_shim.replace("'auth setup-git'|'pr comment'|'pr create') :;;", "'auth setup-git') git --git-dir=\"$FIXTURE_REMOTE\" update-ref refs/heads/update-caelestia-stack \"$FIXTURE_RIVAL\" \"$EXPECTED_REMOTE\";; 'pr comment'|'pr create') :;;"))
    result = run("publish", FIXTURE_REMOTE=str(remote), FIXTURE_RIVAL=rival)
    assert result.returncode != 0, result.stdout+result.stderr
    assert git("ls-remote", "origin", "refs/heads/update-caelestia-stack").split()[0] == rival
    # Reset disposable test fixture only, then exercise ordinary successful push.
    git("update-ref", "refs/heads/update-caelestia-stack", sha, rival, cwd=remote)
    git("reset", "--mixed", sha)
    shim.write_text(original_shim)
    result = run("publish")
    assert result.returncode == 0, result.stdout+result.stderr
    new = git("rev-parse", "HEAD")
    assert new != sha and git("rev-parse", "HEAD^") == sha
    assert git("ls-remote", "origin", "refs/heads/update-caelestia-stack").split()[0] == new
    assert git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD") == str(candidate.relative_to(repo))
print("Native disposable publication and draft/ready resume guards passed")
