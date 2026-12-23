#!/usr/bin/env python3

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from determine_packages import DEDICATED_RELATED_PACKAGES


HELPER = Path(__file__).resolve().with_name("determine_packages.py")


def run_helper(paths, source_paths=None, existing_paths=(), deleted_paths=()):
    env = os.environ.copy()
    env["CHANGED_FILES"] = "\n".join(paths)
    env["SOURCE_FILES"] = "\n".join(paths if source_paths is None else source_paths)
    with tempfile.TemporaryDirectory() as tmp:
        for path in set(paths) | set(existing_paths):
            if not path.endswith(".ebuild") or path in deleted_paths:
                continue
            file = Path(tmp) / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.touch()
        result = subprocess.run(
            ["python3", str(HELPER)],
            cwd=tmp,
            check=True,
            capture_output=True,
            text=True,
            env=env,
        )
    matrix = json.loads(result.stdout)
    assert all(
        set(entry) in (
            {"group", "package", "source_target", "cache_id", "cache_lineage"},
            {"group", "package", "source_target", "cache_id", "cache_lineage", "step_timeout"},
        )
        for entry in matrix
    )
    assert all(entry["cache_id"] for entry in matrix)
    return matrix


generic = run_helper(["app-misc/example/example-1.0.ebuild"])
assert generic == [{
    "group": "generic",
    "package": "=app-misc/example-1.0",
    "source_target": True,
    "cache_id": generic[0]["cache_id"],
    "cache_lineage": f"generic-{generic[0]['cache_id']}",
}]

python = run_helper(["dev-python/materialyoucolor/materialyoucolor-3.0.4.ebuild"])
assert python[0]["group"] == "caelestia-python"

fonts = run_helper(["media-fonts/rubik/rubik-1.0-r1.ebuild"])
assert fonts[0]["group"] == "caelestia-fonts"

mixed = run_helper([
    "app-misc/example/example-1.0.ebuild",
    "gui-apps/caelestia-shell/caelestia-shell-2.3.0.ebuild",
    "dev-python/materialyoucolor/materialyoucolor-3.0.4.ebuild",
    "media-fonts/material-symbols-variable/material-symbols-variable-0_p20260724.ebuild",
])
assert [item["group"] for item in mixed] == [
    "caelestia-core", "caelestia-python", "caelestia-fonts", "generic"
]

workflow_only = run_helper([
    ".github/workflows/gentoo-pkg-test.yml",
    ".github/scripts/determine_packages.py",
], source_paths=[])
assert workflow_only == []

workflow_with_changed_target = run_helper([
    ".github/workflows/gentoo-pkg-test.yml",
    "gui-apps/caelestia-shell/caelestia-shell-2.3.0.ebuild",
])
assert [item["package"] for item in workflow_with_changed_target] == [
    "=gui-apps/caelestia-shell-2.3.0",
]
assert workflow_with_changed_target[0]["source_target"] is True

prefixed = run_helper(["./app-misc/example/example-1.0.ebuild"])
assert prefixed == generic

duplicated = run_helper([
    "app-misc/example/example-1.0.ebuild",
    "./app-misc/example/example-1.0.ebuild",
])
assert duplicated == generic

generic_paths = [f"app-misc/package-{index:02d}/package-{index:02d}-1.ebuild" for index in range(23)]
independent = run_helper(list(reversed(generic_paths)))
assert [item["group"] for item in independent] == ["generic"] * 23
assert [item["package"] for item in independent] == sorted(item["package"] for item in independent)
assert independent == run_helper(generic_paths)

complete_core = run_helper([
    "gui-apps/caelestia-meta/caelestia-meta-1.ebuild",
    "gui-apps/caelestia-cli/caelestia-cli-1.1.2.ebuild",
    "gui-apps/caelestia-shell/caelestia-shell-2.3.0.ebuild",
])
assert [item["package"] for item in complete_core] == [
    "=gui-apps/caelestia-shell-2.3.0",
    "=gui-apps/caelestia-cli-1.1.2",
    "=gui-apps/caelestia-meta-1",
]

same_set_a = run_helper(generic_paths[:2])
same_set_b = run_helper(list(reversed(generic_paths[:2])))
different_set = run_helper(generic_paths[1:3])
assert same_set_a == same_set_b
assert len({item["cache_id"] for item in same_set_a}) == len(same_set_a)
assert same_set_a[1]["cache_id"] == different_set[0]["cache_id"]

# A logical group containing multiple changed packages retains its group
# identity but expands to independent, deduplicated execution jobs.
multi_font = run_helper([
    "media-fonts/rubik/rubik-1.0-r1.ebuild",
    "media-fonts/material-symbols-variable/material-symbols-variable-1.ebuild",
    "./media-fonts/rubik/rubik-1.0-r1.ebuild",
])
assert [item["group"] for item in multi_font] == ["caelestia-fonts"] * 2
assert [item["package"] for item in multi_font] == [
    "=media-fonts/material-symbols-variable-1",
    "=media-fonts/rubik-1.0-r1",
]
assert len({item["cache_id"] for item in multi_font}) == 2

# A related edit selects only surviving versions of the same package.
existing = [
    "app-misc/example/example-1.0.ebuild",
    "app-misc/example/example-2.0-r1.ebuild",
    "app-misc/unrelated/unrelated-1.0.ebuild",
]
for related in ("Manifest", "metadata.xml", "files/config.patch", "files/nested/old.patch"):
    matrix = run_helper([f"app-misc/example/{related}"], existing_paths=existing)
    assert [item["package"] for item in matrix] == [
        "=app-misc/example-1.0", "=app-misc/example-2.0-r1"
    ]
    assert all(item["source_target"] == (related != "metadata.xml") for item in matrix)

# Normal ebuild+Manifest updates retain exactly the directly changed target,
# whereas changing a shared FILESDIR asset may affect retained recipes.
matrix = run_helper([
    existing[1], "app-misc/example/Manifest", "app-misc/example/metadata.xml",
], existing_paths=existing)
assert [item["package"] for item in matrix] == ["=app-misc/example-2.0-r1"]
assert matrix[0]["source_target"] is True
matrix = run_helper([existing[1], "app-misc/example/files/config.patch"], existing_paths=existing)
assert len(matrix) == 2 and all(item["source_target"] for item in matrix)

# Delete-only recipes (including their accompanying Manifest cleanup) must
# not enqueue a nonexistent atom. A deleted auxiliary file is still tested.
assert run_helper([existing[0]], deleted_paths=[existing[0]]) == []
assert run_helper([existing[0], "app-misc/example/Manifest"], existing_paths=existing, deleted_paths=[existing[0]]) == []
assert run_helper(["app-misc/deleted/Manifest"]) == []
assert run_helper(["metadata/md5-cache/app-misc/example-1.0", "Manifest"], existing_paths=existing) == []
matrix = run_helper([
    existing[0], "app-misc/example/files/deleted.patch",
], existing_paths=existing, deleted_paths=[existing[0]])
assert [item["package"] for item in matrix] == ["=app-misc/example-2.0-r1"]

# Related paths in the Dart/Flutter graphs are covered by the dedicated
# integration workflows. Keep direct ebuild selection unchanged.
dart = "dev-lang/dart/dart-3.14.0.ebuild"
assert run_helper(["dev-lang/dart/files/shared.patch"], existing_paths=[dart]) == []
assert [item["package"] for item in run_helper([dart, "dev-lang/dart/files/shared.patch"])] == ["=dev-lang/dart-3.14.0"]
assert run_helper(["dev-lang/flutter-bin/Manifest"], existing_paths=["dev-lang/flutter-bin/flutter-bin-3.50.0.ebuild"]) == []

# Every exclusion must remain covered by a dedicated integration PR trigger.
dedicated_workflows = (
    "dev-lang-dart-source-test.yaml",
    "dev-lang-flutter-source-test.yaml",
    "dev-lang-flutter-bin-test.yaml",
    "dev-libs-flutter-engine-source-test.yaml",
)
dedicated_paths = "\n".join(
    (Path(".github/workflows") / name).read_text() for name in dedicated_workflows
)
for package in DEDICATED_RELATED_PACKAGES:
    assert f"- '{package}/**'" in dedicated_paths, f"Missing dedicated path trigger: {package}"

# The workflow prefers binaries globally while forcing only directly changed
# targets to source, retaining normal fallback and targeted autounmasking.
with open(".github/workflows/gentoo-pkg-test.yml", encoding="utf-8") as workflow_file:
    workflow = workflow_file.read()
assert 'CP=$(python3 -c "import portage; print(portage.dep.Atom(\\"$PKG\\").cp)")' in workflow
assert 'PACKAGE="${{ matrix.package }}"' in workflow
assert 'SOURCE_TARGET="${{ matrix.source_target }}"' in workflow
assert "matrix.packages" not in workflow
assert "for PKG in $PACKAGES" not in workflow
assert "--getbinpkg-exclude" not in workflow
assert "--buildpkg-exclude" not in workflow
assert "--usepkgonly" not in workflow
assert "--binpkg-respect-use=n" not in workflow
assert "--binpkg-changed-deps=n" not in workflow
assert "--ignore-built-slot-operator-deps" not in workflow
assert "--with-bdeps=y" not in workflow
assert "--useoldpkg-atoms" not in workflow
assert "--ignore-world" not in workflow
assert "--onlydeps" not in workflow
assert "\n            etc-update " not in workflow
package_emerge = re.search(r'if ! run_emerge build-first -v "\$\{EMERGE_MODE\[@\]\}" \\\n(?P<options>.*?)"\$PKG"; then', workflow, re.DOTALL)
assert package_emerge is not None
# Keep all Portage diagnostics without flooding Actions console output.
assert "set -euxo pipefail" not in workflow
assert "set -euo pipefail" in workflow
assert 'emerge "$@" >"$log_file" 2>&1 || rc=$?' in workflow
assert workflow.count("run_emerge ") == 10
assert "gentoo_emerge_progress.py" in workflow
assert '--label "$label" --log "$log_file" --done "$done_file"' in workflow
assert 'wait "$progress_pid"' in workflow
assert 'tail -n 80 "$log_file"' in workflow
assert '--volume "$RUNNER_TEMP/gentoo-build-logs:/ci-logs:rw"' in workflow
assert "docker cp gentoo:/var/log/portage" in workflow
assert "docker cp gentoo:/var/log/emerge.log" in workflow
assert "name: gentoo-build-logs-${{ matrix.cache_id }}" in workflow
assert "retention-days: 1" in workflow
assert "actions/upload-artifact@v4" in workflow
assert 'flutter_pvr=${PKG#=virtual/flutter-}' in workflow
assert 'flutter_version=${flutter_pvr%-r[0-9]*}' in workflow
assert 'compgen -G "${flutter_bin_dir}/flutter-bin-${flutter_version}-r[0-9]*.ebuild"' in workflow
assert 'CI_GRAPH_PREREQUISITES+=("~dev-lang/flutter-bin-${flutter_version}")' in workflow
assert "VIRTUAL_FLUTTER_SOURCE_ONLY=true" in workflow
assert "EMERGE_MODE+=(--pretend)" in workflow
assert "--autounmask-only=y --backtrack=50" in workflow
assert "--autounmask-write=y --autounmask-continue=y" in workflow
assert "~dev-lang/flutter-bin-3.47.2" not in workflow
package_emerge_options = package_emerge.group("options")
for option in (
    "--usepkg",
    "--getbinpkg",
    "--binpkg-changed-deps=y",
    "--autounmask=y",
    "--autounmask-write=y",
    "--autounmask-continue=y",
    "--backtrack=50",
):
    assert option in package_emerge_options
assert 'EMERGE_DEFAULT_OPTS="${EMERGE_DEFAULT_OPTS} --usepkg --getbinpkg"' in workflow
assert "timeout-minutes: 360" in workflow
assert "timeout-minutes: ${{ matrix.step_timeout || 240 }}" in workflow
assert "\n  schedule:\n" not in workflow
assert workflow.count("- '**/*.ebuild'") == 2
for related_path in ("**/Manifest", "**/metadata.xml", "**/files/**"):
    assert workflow.count(f"- '{related_path}'") == 2
assert workflow.count("--no-renames --diff-filter=ACMD --name-only") == 3
assert "- '.github/workflows/gentoo-pkg-test.yml'" not in workflow
assert "- '.github/scripts/determine_packages.py'" not in workflow
assert workflow.count("actions/cache/restore@v5") == 1
assert workflow.count("actions/cache/save@v5") == 1
assert "if: always()\n        uses: actions/cache/save@v5" in workflow
assert 'sudo chown -R "$(id -u):$(id -g)" /var/cache/distfiles /var/cache/binpkgs' in workflow
assert "sudo chmod 777 /var/cache/distfiles /var/cache/binpkgs" not in workflow
assert "gentoo-binpkgs-restore-v6-${{ steps.gentoo-environment.outputs.cache_id }}-${{ github.run_id }}-${{ matrix.cache_id }}" in workflow
assert "gentoo-binpkgs-v6-${{ steps.gentoo-environment.outputs.cache_id }}-${{ matrix.cache_lineage }}-${{ matrix.cache_id }}-${{ github.run_id }}-${{ github.run_attempt }}" in workflow
assert """restore-keys: |
            gentoo-binpkgs-v6-${{ steps.gentoo-environment.outputs.cache_id }}-${{ matrix.cache_lineage }}-
            gentoo-binpkgs-v5-${{ steps.gentoo-environment.outputs.cache_id }}-${{ matrix.cache_lineage }}-
            flutter-binpkgs-v1-
            flutter-engine-binpkgs-v1-
            gentoo-binpkgs-v4-${{ steps.gentoo-environment.outputs.cache_id }}-${{ matrix.cache_id }}-
            gentoo-binpkgs-v5-${{ steps.gentoo-environment.outputs.cache_id }}-${{ matrix.group }}-
            gentoo-binpkgs-v5-${{ steps.gentoo-environment.outputs.cache_id }}-
            gentoo-binpkgs-v4-${{ steps.gentoo-environment.outputs.cache_id }}-
""" in workflow
assert "            gentoo-binpkgs-v5-\n" not in workflow
assert "            gentoo-binpkgs-v4-\n" not in workflow
assert "gentoo-binpkgs-v3-" not in workflow
assert "dev-qt/* opengl vulkan" not in workflow
assert '"dev-qt/qtbase opengl"' in workflow
assert '"dev-qt/qtdeclarative opengl"' in workflow
assert '"media-libs/freetype harfbuzz"' in workflow
assert '"media-libs/libglvnd X"' in workflow
assert '"x11-libs/cairo X"' in workflow
assert '"media-sound/pulseaudio-daemon -webrtc-aec"' in workflow
assert "dev-qt/qtbase opengl vulkan" not in workflow
assert "TARGET_BINARY_OPTIONS+=(--usepkg-exclude \"$CP\")" in workflow
assert "TARGET_BINARY_OPTIONS+=(--usepkg-exclude \"$PKG\")" not in workflow
assert '"$PACKAGE" "$SOURCE_TARGET"' in workflow
assert "binary_excludes" not in workflow
assert 'CONFIG_PROTECT_MASK="${CONFIG_PROTECT_MASK} /etc/portage/package.accept_keywords /etc/portage/package.use /etc/portage/package.unmask"' in workflow
assert 'target_keywords="~amd64"' in workflow
assert 'target_keywords="**"' in workflow
assert 'printf "%s %s\\n" "$PKG" "$target_keywords"' in workflow
assert 'printf "%s ~amd64\\n" "$PKG"' not in workflow
assert 'if [[ "$PKG" == *"kmagmux-9999"* ]]; then' not in workflow

# Execute the Bash version matcher embedded in the workflow: exact live
# versions and their revisions are allowed; releases and lookalikes are not.
live_keyword_rule = re.search(r'^          if \[\[ "\$PKG" =~ (.+?) \]\]; then$', workflow, re.MULTILINE)
assert live_keyword_rule is not None
live_keyword_pattern = live_keyword_rule.group(1)
for atom, expected_keyword in (
    ("=net-im/msm-9999", "**"),
    ("=net-misc/kmagmux-9999", "**"),
    ("=net-im/msm-9999-r1", "**"),
    ("=net-im/msm-9999::arrans-overlay", "**"),
    ("=net-im/msm-0.1.0", "~amd64"),
    ("=net-im/msm-19999", "~amd64"),
    ("=net-im/msm-9999-extra", "~amd64"),
):
    output = subprocess.run(
        [
            "bash", "-c",
            f'if [[ "$1" =~ {live_keyword_pattern} ]]; then printf "**"; else printf "~amd64"; fi',
            "--", atom,
        ],
        check=True, text=True, capture_output=True,
    ).stdout
    assert output == expected_keyword, (atom, output, expected_keyword)
assert '("dev-lang/perl", "5.44")' in workflow
assert '("dev-libs/wayland", "1.26")' in workflow
# KLookup's KF6 Wayland graph needs scanner 1.26, but unrelated stage3 jobs
# retain the protective mask. Also keep required USE consistent.
assert 'if cp == "dev-libs/wayland" and "app-misc/klookup-" in os.environ.get("PKG", ""):' in workflow
assert '"app-text/xmlto text"' in workflow
# QtTools built without OpenGL encodes qtbase[-opengl] and cannot be used
# with Qt Wayland. Set the compatible flag before resolving binpkg choices.
assert '"dev-qt/qttools opengl"' in workflow
# A restored git3-src clone must be writable by git-r3's portage user.
# Restrict ownership changes to KLookup, not the entire distfiles cache.
assert 'install -d -o portage -g portage -m 0755 /var/cache/distfiles/git3-src' in workflow
assert 'klookup_git_cache=/var/cache/distfiles/git3-src/arran4_klookup.git' in workflow
assert 'chown -R portage:portage "$klookup_git_cache"' in workflow
assert 'TARGET_BINARY_OPTIONS+=(--binpkg-respect-use=y)' in workflow
import hashlib
from pathlib import Path
klookup_ebuild = Path('app-misc/klookup/klookup-9999.ebuild').read_bytes()
klookup_cache = Path('metadata/md5-cache/app-misc/klookup-9999').read_text()
assert b'\tsys-libs/zlib\n' in klookup_ebuild
assert ' sys-libs/zlib\n' in klookup_cache
assert '_md5_=' + hashlib.md5(klookup_ebuild).hexdigest() in klookup_cache
assert '=dev-libs/wayland-1.25.0 ~amd64' in workflow
assert '<dev-libs/wayland-1.25.0' in workflow
assert "> /etc/portage/package.mask/ci-stage3-compat" in workflow
assert "--autounmask-keep-masks=y" in package_emerge_options
assert "CI_GRAPH_PREREQUISITES=(dev-util/vulkan-headers)" in workflow
assert 'ACCEPT_KEYWORDS="~amd64"' not in workflow
assert "*/* ~amd64" not in workflow
assert "=net-misc/kmagmux-9999" not in workflow
assert "dev-qt/qtbase icu test" in workflow
assert "dev-qt/qt5compat icu" in workflow
assert 'echo "=dev-util/wayland-scanner-1.25.0 ~amd64" >> /etc/portage/package.accept_keywords/ci' in workflow
assert "CI_GRAPH_PREREQUISITES+=('=dev-util/wayland-scanner-1.25.0' '=dev-cpp/glaze-7.0.2::hyproverlay')" in workflow
assert 'echo ">=dev-util/wayland-scanner-1.26.0" >> /etc/portage/package.unmask/ci' not in workflow
# A retained source-only virtual must not require a deduped-away binary SDK.
assert "CI_GRAPH_PREREQUISITES+=('~dev-lang/flutter-bin-3.47.2')" not in workflow
assert "CI_GRAPH_PREREQUISITES+=(\"~dev-lang/flutter-bin-${flutter_version}\")" in workflow
assert '${PKG} == "=dev-lang/flutter-"*' in workflow

# Extract and test the embedded virtual/flutter binary provider selector
flutter_virtual_block_match = re.search(
    r'(          VIRTUAL_FLUTTER_SOURCE_ONLY=false\n'
    r'          if \[\[ "\$PKG" == "=virtual/flutter-"\* \]\]; then\n'
    r'.*?\n'
    r'          fi)',
    workflow,
    re.DOTALL,
)
assert flutter_virtual_block_match is not None
flutter_virtual_block = flutter_virtual_block_match.group(1)

def evaluate_virtual_flutter_prereq(pkg_atom, overlay_dir):
    script = f"""
    PKG="{pkg_atom}"
    OVERLAY_DIR="{overlay_dir}"
    CI_GRAPH_PREREQUISITES=()
{flutter_virtual_block}
    echo -n "${{CI_GRAPH_PREREQUISITES[*]}}:${{VIRTUAL_FLUTTER_SOURCE_ONLY}}"
    """
    res = subprocess.run(["bash", "-c", script], check=True, text=True, capture_output=True)
    last_line = res.stdout.strip().splitlines()[-1]
    prereq, _, source_only = last_line.partition(":")
    return prereq, (source_only == "true")

# Exercise provider selection independently of daily dedupe's working tree.
import tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as tmp_dir:
    bin_dir = Path(tmp_dir) / "dev-lang" / "flutter-bin"
    bin_dir.mkdir(parents=True)
    (bin_dir / "flutter-bin-3.47.2-r1.ebuild").touch()
    (bin_dir / "flutter-bin-3.47.8.ebuild").touch()
    (bin_dir / "flutter-bin-3.50.0.ebuild").touch()
    (bin_dir / "flutter-bin-4.0.0-r1.ebuild").touch()

    for version in ("3.47.2", "3.47.2-r1", "3.47.8", "3.47.8-r1",
                    "3.47.8-r2::arrans-overlay", "3.50.0", "4.0.0"):
        base_version = version.split("-r", 1)[0]
        assert evaluate_virtual_flutter_prereq(
            f"=virtual/flutter-{version}", tmp_dir
        ) == (f"~dev-lang/flutter-bin-{base_version}", False)

    # A surviving source-only virtual is not tied to a retired binary version.
    (bin_dir / "flutter-bin-3.47.2-r1.ebuild").unlink()
    assert evaluate_virtual_flutter_prereq("=virtual/flutter-3.47.2", tmp_dir) == ("", True)
    assert evaluate_virtual_flutter_prereq("=virtual/flutter-3.47.2-r1", tmp_dir) == ("", True)
    assert evaluate_virtual_flutter_prereq("=virtual/flutter-3.47.80", tmp_dir) == ("", True)
    assert evaluate_virtual_flutter_prereq("=virtual/flutter-4.1.0", tmp_dir) == ("", True)
    assert evaluate_virtual_flutter_prereq("=dev-lang/flutter-3.47.8", tmp_dir) == ("", False)

# Regression coverage: Flutter source targets receive extended timeout and
# share the 'flutter' cache lineage, while virtual/flutter and binary flutter
# preserve appropriate standard defaults.
flutter_entries = run_helper([
    "dev-lang/flutter/flutter-3.47.2-r1.ebuild",
    "virtual/flutter/flutter-3.47.2.ebuild",
    "dev-lang/flutter-bin/flutter-bin-3.47.2-r1.ebuild",
])
flutter_source = next(item for item in flutter_entries if item["package"] == "=dev-lang/flutter-3.47.2-r1")
assert flutter_source["cache_lineage"] == "flutter"
assert flutter_source["step_timeout"] == 350
assert flutter_source["source_target"] is True

virtual_flutter = next(item for item in flutter_entries if item["package"] == "=virtual/flutter-3.47.2")
assert virtual_flutter["cache_lineage"] == "flutter"
assert "step_timeout" not in virtual_flutter

flutter_bin = next(item for item in flutter_entries if item["package"] == "=dev-lang/flutter-bin-3.47.2-r1")
assert flutter_bin["cache_lineage"] == f"generic-{flutter_bin['cache_id']}"
assert "step_timeout" not in flutter_bin

print("determine_packages tests passed")
