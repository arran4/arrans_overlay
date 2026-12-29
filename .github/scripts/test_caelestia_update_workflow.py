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
assert workflow.count("isDraft") >= 4
assert 'gh auth setup-git' in workflow
assert "persist-credentials: false" in workflow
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

# Exercise the real checkout and pre-publication hold guards without networking.
import textwrap

def run_script(step_name):
    step = workflow.split(f"- name: {step_name}\n", 1)[1]
    return textwrap.dedent(step.split("run: |\n", 1)[1].split("\n      - name:", 1)[0].split("\n      #", 1)[0])

checkout_script = run_script("Check out persistent update branch")
publish_script = run_script("Commit and push update safely")
with tempfile.TemporaryDirectory() as tmp:
    output = Path(tmp) / "output"
    for draft, expected_skip in ((True, True), (False, False)):
        output.write_text("")
        stubs = f"""
        export GITHUB_OUTPUT={output}
        git() {{ :; }}
        gh() {{ printf '%s' '{{"number":1260,"isDraft":{str(draft).lower()}}}'; }}
        """
        result = subprocess.run(["bash", "-c", stubs + "\n" + checkout_script], capture_output=True, text=True, check=True)
        assert ("skip=true" in output.read_text()) == expected_skip
        assert ("pr=1260" in output.read_text()) != expected_skip
        assert ("on hold" in result.stdout) == expected_skip
    # PR can become draft while source files are being generated.
    stubs = """
    export EXPECTED_PR=1260
    git() {
        if [[ "$1" == diff ]]; then return 1; fi
        if [[ "$1" == add ]]; then return 0; fi
        echo "Unexpected git mutation: $*" >&2; return 99;
    }
    gh() { printf '%s' '{"number":1260,"isDraft":true}'; }
    """
    result = subprocess.run(["bash", "-c", stubs + "\n" + publish_script], capture_output=True, text=True, check=True)
    assert "no candidate was published" in result.stdout
