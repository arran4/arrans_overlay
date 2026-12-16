#!/usr/bin/env python3
"""Check selected Flutter Engine DEPS pins without building or publishing an SDK.

This is a release-provenance and generator regression check, not an assertion
that unrelated upstream DEPS exclusion changes have been reviewed.
"""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

import generate_flutter_engine_ebuild as generator
import verify_manifest

RELEASES_URL = (
    "https://storage.googleapis.com/flutter_infra_release/releases/"
    "releases_linux.json"
)
FLUTTER_RAW = "https://raw.githubusercontent.com/flutter/flutter"
BASE_ENGINE_REVISION = "a804b261645ef8c13eb3d5c44a5c2fb0340c5539"
BASE_DART_REVISION = "60a57cd42d64dc03e9f07aa60a2e250755c1ef28"
# Known regression case, not a substitute for checking upstream release data.
KNOWN_RELEASE_PINS = {
    "3.47.7": "04bcd1036cdc799ac6564988f159ee454d42c822",
    "3.47.8": "416e33b0ffaef062a60ec966bb8c82ed2b83f128",
}
DART_PREBUILTS = (
    "engine/src/flutter/prebuilts/linux-arm64/dart-sdk",
    "engine/src/flutter/prebuilts/linux-x64/dart-sdk",
)
SHA = re.compile(r"[0-9a-f]{40}\Z")


def read_url(url: str) -> str:
    with urllib.request.urlopen(url, timeout=45) as response:
        return response.read().decode("utf-8")


def checked_sha(value: str, label: str) -> str:
    if not SHA.fullmatch(value):
        raise ValueError(f"invalid {label}: {value!r}")
    return value


def resolve_stable_release(version: str) -> tuple[str, str]:
    metadata = json.loads(read_url(RELEASES_URL))
    if version == "latest":
        stable_hash = metadata.get("current_release", {}).get("stable")
        if not stable_hash:
            raise ValueError("missing current_release.stable in Flutter metadata")
        matches = [
            release for release in metadata.get("releases", [])
            if release.get("hash") == stable_hash
            and release.get("channel") == "stable"
        ]
        if len(matches) != 1 or not matches[0].get("version"):
            raise ValueError(
                f"cannot resolve latest stable Flutter release for hash {stable_hash}"
            )
        return str(matches[0]["version"]), checked_sha(
            stable_hash, "Flutter release hash"
        )
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"invalid stable Flutter version {version!r}")
    matches = [
        release for release in metadata.get("releases", [])
        if release.get("version") == version
        and release.get("channel") == "stable"
    ]
    if len(matches) != 1:
        raise ValueError(
            f"expected exactly one authoritative stable release {version}; "
            f"got {len(matches)}"
        )
    return version, checked_sha(matches[0]["hash"], "Flutter release hash")


def stable_release(version: str) -> str:
    return resolve_stable_release(version)[1]


def require_revision(namespace: dict, expected: str, origin: str) -> None:
    variables = namespace["vars"]
    actual = variables.get("dart_revision")
    if actual != expected:
        raise ValueError(
            f"{origin} Dart pin differs from authoritative expectation: "
            f"expected {expected}, got {actual!r}"
        )


def validate_target_prebuilts(deps_path: Path, dart_revision: str) -> None:
    namespace = generator.load_deps(deps_path)
    require_revision(namespace, dart_revision, str(deps_path))
    active = dict(generator.active_dependencies(namespace))
    reviews = generator.reviewed_exclusions_for_dart_revision(dart_revision)

    for destination in DART_PREBUILTS:
        if destination not in active:
            raise ValueError(f"target Dart SDK prebuilt missing: {destination}")
        dependency = active[destination]
        generator.validate_reviewed_exclusion(destination, dependency, reviews)
        identity = generator.dependency_identity(destination, dependency)
        assert len(identity.packages) == 1
        if identity.packages[0][1] != f"git_revision:{dart_revision}":
            raise ValueError(f"wrong Dart prebuilt pin: {destination}")

        for wrong in (
            {"package": "unreviewed/dart-sdk"},
            {"version": "git_revision:" + "0" * 40},
            {"condition": "changed_condition"},
        ):
            tampered = dict(dependency)
            if "condition" in wrong:
                tampered["condition"] = wrong["condition"]
            else:
                package = dict(dependency["packages"][0])
                package.update(wrong)
                tampered["packages"] = [package]
            try:
                generator.validate_reviewed_exclusion(
                    destination, tampered, reviews
                )
            except ValueError as exc:
                if "DEPS exclusion changed" not in str(exc):
                    raise
            else:
                raise ValueError(
                    f"tampered Dart prebuilt incorrectly accepted: {destination}"
                )


def ebuild_assignment(text: str, name: str) -> str:
    match = re.search(rf'^{re.escape(name)}="([^"]+)"$', text, re.MULTILINE)
    if not match:
        raise ValueError(f"missing {name} assignment")
    return match.group(1)


def validate_generated_ebuilds(
    flutter_ebuild: Path,
    version: str,
    framework_revision: str,
    engine_revision: str,
    dart_revision: str,
    dart_sdk_version: str,
) -> None:
    """Check generated fields that are intentionally outside DEPS/pub blocks."""
    flutter_text = flutter_ebuild.read_text()
    if ebuild_assignment(flutter_text, "FLUTTER_GIT_COMMIT") != framework_revision:
        raise ValueError("Flutter ebuild has a stale framework revision")
    if ebuild_assignment(flutter_text, "FLUTTER_ENGINE_REV") != engine_revision:
        raise ValueError("Flutter ebuild has a stale Engine revision")
    if ebuild_assignment(
        flutter_text, "FLUTTER_DART_SDK_VERSION",
    ) != dart_sdk_version:
        raise ValueError("Flutter ebuild has a stale Dart SDK version")
    base_version = version.split("-r")[0]
    if f"\t~dev-libs/flutter-engine-{base_version}" not in flutter_text:
        raise ValueError("Flutter ebuild has a stale Flutter Engine dependency")
    if f"\t>=virtual/dart-{dart_sdk_version}" in flutter_text:
        if not re.search(rf"^\t<virtual/dart-\d+\.\d+\.\d+$", flutter_text, re.MULTILINE):
            raise ValueError(
                "Flutter ebuild has >=virtual/dart without exclusive upper bound"
            )
    if '"dartSdkVersion": "${FLUTTER_DART_SDK_VERSION}"' not in flutter_text:
        raise ValueError("Flutter ebuild does not use the generated Dart SDK version")
    if '"frameworkCommitDate": "${FLUTTER_FRAMEWORK_COMMIT_DATE}"' not in flutter_text:
        raise ValueError("Flutter ebuild does not use FLUTTER_FRAMEWORK_COMMIT_DATE")
    if '"engineCommitDate": "${FLUTTER_ENGINE_COMMIT_DATE}"' not in flutter_text:
        raise ValueError("Flutter ebuild does not use FLUTTER_ENGINE_COMMIT_DATE")
    if '"engineContentHash"' in flutter_text:
        raise ValueError("Flutter ebuild retains fabricated engineContentHash")

    engine_dir = flutter_ebuild.parents[2] / "dev-libs" / "flutter-engine"
    candidates = []
    for candidate in engine_dir.glob(f"flutter-engine-{base_version}*.ebuild"):
        m = re.fullmatch(rf"flutter-engine-({re.escape(base_version)}(?:-r\d+)?)\.ebuild", candidate.name)
        if m:
            candidates.append(candidate)
    if not candidates:
        raise ValueError(f"missing matching Flutter Engine ebuild in {engine_dir} for {base_version}")

    def sort_key(p: Path):
        m = re.match(r"^flutter-engine-(.*)\.ebuild$", p.name)
        if m:
            match = re.match(r"^(\d+(?:\.\d+)*)(?:-r(\d+))?$", m.group(1))
            if match:
                return ([int(x) for x in match.group(1).split(".")], int(match.group(2)) if match.group(2) else 0)
        return ([0], 0)

    engine_ebuild = sorted(candidates, key=sort_key)[-1]
    engine_text = engine_ebuild.read_text()
    if ebuild_assignment(engine_text, "FLUTTER_ENGINE_REV") != engine_revision:
        raise ValueError("Flutter Engine ebuild has a stale Engine revision")
    if f'SDK_REV="{dart_revision}"' not in engine_text:
        raise ValueError("Flutter Engine ebuild has a stale Dart source revision")


@contextmanager
def selected_generator_pin(pin: str):
    original = generator.DART_REVISION
    generator.DART_REVISION = pin
    try:
        yield
    finally:
        generator.DART_REVISION = original


@contextmanager
def selected_generator_release(version: str, engine_rev: str, dart_pin: str):
    orig_version = generator.FLUTTER_VERSION
    orig_engine = generator.FLUTTER_ENGINE_REV
    orig_dart = generator.DART_REVISION
    generator.FLUTTER_VERSION = version
    generator.FLUTTER_ENGINE_REV = engine_rev
    generator.DART_REVISION = dart_pin
    try:
        yield
    finally:
        generator.FLUTTER_VERSION = orig_version
        generator.FLUTTER_ENGINE_REV = orig_engine
        generator.DART_REVISION = orig_dart


def _download_with_retry(url: str) -> bytes:
    backoffs = (5, 10, 20)
    for attempt in range(len(backoffs) + 1):
        try:
            with urllib.request.urlopen(url, timeout=90) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if exc.code in {429, 500, 502, 503, 504} and attempt < len(backoffs):
                time.sleep(backoffs[attempt])
                continue
            raise ValueError(f"failed to download {url}: {exc}") from exc
        except urllib.error.URLError as exc:
            if attempt < len(backoffs):
                time.sleep(backoffs[attempt])
                continue
            raise ValueError(f"failed to download {url}: {exc}") from exc
    raise ValueError(f"failed to download {url}")


def _parse_gitiles_json(payload: bytes, url: str) -> dict[str, object]:
    text = payload.decode("utf-8")
    if text.startswith(")]}'"):
        _prefix, _, text = text.partition("\n")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError(f"unexpected Gitiles JSON payload at {url}")
    return data


def _extract_archive_root(archive_path: Path, unpack_dir: Path) -> Path:
    unpack_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["tar", "-xzf", str(archive_path), "-C", str(unpack_dir)],
        check=True,
    )
    roots = [entry for entry in unpack_dir.iterdir() if entry.is_dir()]
    if len(roots) == 1:
        return roots[0]
    return unpack_dir


def _stage_empty_gitlinks(
    unpack_root: Path, patch_repo: str, base_rev: str
) -> None:
    """Restore empty tarball submodule directories from base Gitiles gitlinks."""
    empty_by_parent: dict[str, set[str]] = {}
    for root_str, dirnames, filenames in os.walk(unpack_root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        root_path = Path(root_str)
        if root_path != unpack_root and not dirnames and not filenames:
            rel = root_path.relative_to(unpack_root).as_posix()
            parent, _, name = rel.rpartition("/")
            empty_by_parent.setdefault(parent, set()).add(name)
    if not empty_by_parent:
        return

    for parent, names in sorted(empty_by_parent.items()):
        suffix = f"{parent}/" if parent else ""
        tree_url = f"{patch_repo}/+/{base_rev}/{suffix}?format=JSON"
        tree_data = _parse_gitiles_json(_download_with_retry(tree_url), tree_url)
        entries = tree_data.get("entries")
        if not isinstance(entries, list):
            raise ValueError(f"missing entries in Gitiles tree {tree_url}")
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            name = entry.get("name")
            if (
                name in names
                and entry.get("type") == "commit"
                and entry.get("mode") == 0o160000
            ):
                commit_id = entry.get("id")
                if not isinstance(commit_id, str) or not SHA.match(commit_id):
                    raise ValueError(
                        f"invalid gitlink SHA for {parent}/{name} in {tree_url}"
                    )
                rel_path = f"{parent}/{name}" if parent else name
                subprocess.run(
                    [
                        "git",
                        "update-index",
                        "--add",
                        "--cacheinfo",
                        f"160000,{commit_id},{rel_path}",
                    ],
                    cwd=unpack_root,
                    check=True,
                )


def verify_gitiles_archives(
    rendered: str, version: str, engine_rev: str, tmp_dir: Path,
) -> list[str]:
    """Verify deterministic Gitiles patches, parent archives, and tree SHAs."""
    content = f'FLUTTER_ENGINE_REV="{engine_rev}"\n{rendered}'
    variables = verify_manifest.parse_ebuild_variables(
        f"flutter-engine-{version}.ebuild", content
    )
    if not variables:
        raise ValueError(f"cannot parse rendered variables for {version}")
    uris = verify_manifest.extract_uris(content, variables)
    non_deterministic = [(u, fn) for u, fn in uris if "/+archive/" in u]
    if non_deterministic:
        raise ValueError(
            "non-deterministic Gitiles +archive URI found: "
            + non_deterministic[0][0]
        )
    patch_uris = [(u, fn) for u, fn in uris if "%5E%21?format=TEXT" in u]
    parent_prefixes = (
        "flutter-dep-shaderc-",
        "flutter-dep-swiftshader-",
        "flutter-dep-vk-glslang-",
    )
    tar_uris = [
        (u, fn) for u, fn in uris
        if fn.endswith(".tar.gz") and fn.startswith(parent_prefixes)
    ]
    tar_by_label: dict[str, tuple[str, str, Path]] = {}
    verified: list[str] = []
    tmp_dir.mkdir(parents=True, exist_ok=True)
    for url, filename in tar_uris:
        archive_path = tmp_dir / filename
        archive_path.write_bytes(_download_with_retry(url))
        subprocess.run(["gzip", "-t", str(archive_path)], check=True)
        listing = subprocess.check_output(
            ["tar", "-tzf", str(archive_path)], text=True
        )
        entries = [line for line in listing.splitlines() if line.strip()]
        if not entries:
            raise ValueError(f"empty parent archive: {url}")
        label = filename.rsplit("-", 1)[0]
        tar_by_label[label] = (url, filename, archive_path)
        verified.append(f"{filename} ({len(entries)} entries)")

    for url, filename in patch_uris:
        first = _download_with_retry(url)
        second = _download_with_retry(url)
        if first != second:
            raise ValueError(f"non-deterministic Gitiles patch: {url}")
        decoded = base64.b64decode(first, validate=True).decode("utf-8")
        if "diff --git " not in decoded:
            raise ValueError(f"unexpected Gitiles patch payload: {url}")
        if "Subproject commit " in decoded:
            raise ValueError(
                f"unsupported submodule change in Gitiles patch: {url}"
            )

        label = filename.rsplit("-", 1)[0]
        parent_info = tar_by_label.get(label)
        if parent_info is None:
            raise ValueError(
                f"missing parent archive for Gitiles patch: {filename}"
            )
        tar_url, _tar_filename, archive_path = parent_info
        patch_repo, patch_rest = url.split("/+/", 1)
        patch_rev = patch_rest.split("%5E", 1)[0].split("?", 1)[0]
        base_rev = tar_url.rsplit("/archive/", 1)[1].removesuffix(".tar.gz")

        json_url = f"{patch_repo}/+/{patch_rev}?format=JSON"
        metadata = _parse_gitiles_json(_download_with_retry(json_url), json_url)
        if metadata.get("commit") != patch_rev:
            raise ValueError(
                f"Gitiles commit mismatch for {json_url}: "
                f"expected {patch_rev}, got {metadata.get('commit')!r}"
            )
        if metadata.get("parents") != [base_rev]:
            raise ValueError(
                f"Gitiles parent mismatch for {json_url}: "
                f"expected {[base_rev]!r}, got {metadata.get('parents')!r}"
            )
        expected_tree = metadata.get("tree")
        if not isinstance(expected_tree, str) or not SHA.match(expected_tree):
            raise ValueError(f"invalid Gitiles tree SHA in {json_url}")

        unpack_root = _extract_archive_root(
            archive_path, tmp_dir / f"reconstruct-{label}"
        )
        subprocess.run(
            ["git", "apply", "-"],
            input=decoded.encode("utf-8"),
            cwd=unpack_root,
            check=True,
        )
        subprocess.run(["git", "init", "-q"], cwd=unpack_root, check=True)
        subprocess.run(
            [
                "git",
                "-c",
                "core.autocrlf=false",
                "-c",
                "core.safecrlf=false",
                "add",
                "-f",
                "-A",
            ],
            cwd=unpack_root,
            check=True,
        )
        _stage_empty_gitlinks(unpack_root, patch_repo, base_rev)
        actual_tree = subprocess.check_output(
            ["git", "write-tree"], cwd=unpack_root, text=True
        ).strip()
        if actual_tree != expected_tree:
            raise ValueError(
                f"Gitiles tree mismatch for {filename}: "
                f"expected {expected_tree}, got {actual_tree}"
            )
        verified.append(
            f"{filename} ({len(first)} bytes, tree={actual_tree[:12]})"
        )
    return verified


def check_sequential_renders(baseline_path: Path, target_pin: str) -> None:
    """Render old -> new -> old in the same interpreter, checking isolation.

    Change only the Dart variable in an otherwise known-reviewed baseline
    DEPS graph, so the check isolates pin handling from other release changes.
    """
    baseline_text = baseline_path.read_text()
    old_declaration = f"'dart_revision': '{BASE_DART_REVISION}'"
    if baseline_text.count(old_declaration) != 1:
        raise ValueError("baseline DEPS has an unexpected Dart declaration")

    with tempfile.TemporaryDirectory(prefix="engine-dart-pin-sequence-") as tmp:
        target_fixture = Path(tmp) / "modified.DEPS"
        target_fixture.write_text(
            baseline_text.replace(
                old_declaration, f"'dart_revision': '{target_pin}'", 1
            )
        )
        original_exclusions = generator.REVIEWED_EXCLUSIONS.copy()
        with selected_generator_pin(BASE_DART_REVISION):
            baseline_result = generator.render(baseline_path)

        with selected_generator_pin(target_pin):
            validate_target_prebuilts(target_fixture, target_pin)
            target_result = generator.render(target_fixture)
            # The generated source graph may contain revision references;
            # it need not be identical to the baseline rendered graph.
            if target_pin != BASE_DART_REVISION and (
                target_result == baseline_result
            ):
                raise ValueError(
                    "changing the Dart revision had no effect on render"
                )

        with selected_generator_pin(BASE_DART_REVISION):
            if generator.render(baseline_path) != baseline_result:
                raise ValueError("cross-release generator state contamination")
        if generator.REVIEWED_EXCLUSIONS != original_exclusions:
            raise ValueError("reviewed exclusions mutated across renders")


def report(message: str) -> None:
    print(message, flush=True)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(message + "\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--version", help="Upstream Flutter stable version"
    )
    parser.add_argument(
        "--ebuild", type=Path,
        help="Flutter ebuild whose release version and generated identities to audit",
    )
    parser.add_argument(
        "--expected-dart-revision",
        help="Optional additional reviewed pin check"
    )
    parser.add_argument(
        "--full-render", action="store_true",
        help="Fail if the complete selected Engine DEPS graph cannot render"
    )
    parser.add_argument(
        "--verify-gitiles", action="store_true",
        help="Download and unpack-check all Gitiles +archive tarballs"
    )
    args = parser.parse_args()
    try:
        version = args.version
        if args.ebuild:
            match = re.fullmatch(r"flutter-(\d+\.\d+\.\d+(?:-r\d+)?)\.ebuild",
                                 args.ebuild.name)
            if not match:
                raise ValueError(f"invalid Flutter ebuild name: {args.ebuild}")
            ebuild_version = match.group(1)
            ebuild_base_version = ebuild_version.split("-r")[0]
            if version and version != "latest" and version.split("-r")[0] != ebuild_base_version:
                raise ValueError("--version disagrees with --ebuild")
            version = ebuild_base_version
        if not version:
            raise ValueError("provide --version or --ebuild")
        version, release_ref = resolve_stable_release(version)
        base_text = read_url(
            f"{FLUTTER_RAW}/{BASE_ENGINE_REVISION}/DEPS"
        )
        target_engine_ref = checked_sha(
            read_url(
                f"{FLUTTER_RAW}/{release_ref}/bin/internal/engine.version"
            ).strip(),
            "Flutter Engine revision",
        )
        flutter_deps_text = read_url(f"{FLUTTER_RAW}/{release_ref}/DEPS")
        engine_deps_text = read_url(
            f"{FLUTTER_RAW}/{target_engine_ref}/DEPS"
        )

        with tempfile.TemporaryDirectory(prefix="flutter-engine-pin-audit-") as tmp:
            paths = {
                "baseline": Path(tmp) / "baseline.DEPS",
                "flutter": Path(tmp) / "flutter.DEPS",
                "engine": Path(tmp) / "engine.DEPS",
            }
            for label, content in (
                ("baseline", base_text),
                ("flutter", flutter_deps_text),
                ("engine", engine_deps_text),
            ):
                paths[label].write_text(content)

            flutter_namespace = generator.load_deps(paths["flutter"])
            dart_pin = checked_sha(
                flutter_namespace["vars"]["dart_revision"], "Flutter Dart pin"
            )
            require_revision(
                generator.load_deps(paths["engine"]),
                dart_pin, "Flutter Engine"
            )
            known = KNOWN_RELEASE_PINS.get(version)
            if known and dart_pin != known:
                raise ValueError(
                    f"regression release {version} Dart pin changed "
                    f"from {known} to {dart_pin}"
                )
            if args.expected_dart_revision and (
                dart_pin != checked_sha(
                    args.expected_dart_revision, "expected Dart pin"
                )
            ):
                raise ValueError(
                    "authoritative Flutter Dart pin differs from "
                    "the expected Dart revision"
                )

            validate_target_prebuilts(paths["engine"], dart_pin)
            check_sequential_renders(paths["baseline"], dart_pin)
            if args.ebuild:
                metadata = json.loads(read_url(RELEASES_URL))
                release = next(
                    item for item in metadata["releases"]
                    if item.get("version") == version
                    and item.get("channel") == "stable"
                    and item.get("hash") == release_ref
                )
                validate_generated_ebuilds(
                    args.ebuild, version, release_ref, target_engine_ref,
                    dart_pin, str(release["dart_sdk_version"]),
                )
            report(
                f"PASS: Flutter {version} (release {release_ref}, "
                f"Engine {target_engine_ref}) pins Dart {dart_pin}; "
                "both real upstream prebuilt exclusions match. "
                "Old/new/old rendering is isolated and fail-closed."
            )
            if args.full_render or args.verify_gitiles:
                with selected_generator_release(
                    version, target_engine_ref, dart_pin
                ):
                    # Failing here is intentional when unrelated DEPS
                    # identities changed without independent review.
                    rendered = generator.render(paths["engine"])
                    if "# BEGIN GENERATED FLUTTER ENGINE DEPS" not in rendered:
                        raise ValueError("no generated Engine DEPS block")
                report(
                    "PASS: the complete selected upstream Engine DEPS "
                    "graph rendered without unreviewed exclusions."
                )
                if args.verify_gitiles:
                    verified = verify_gitiles_archives(
                        rendered, version, target_engine_ref, Path(tmp)
                    )
                    report(
                        "PASS: verified Gitiles archives: "
                        + (", ".join(verified) if verified else "none")
                    )
            else:
                report(
                    "Full selected-release rendering NOT certified: "
                    "run the optional strict full-render audit."
                )
        return 0
    except (
        ValueError, KeyError, AssertionError, OSError,
        subprocess.CalledProcessError,
    ) as exc:
        report(f"FAIL: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
