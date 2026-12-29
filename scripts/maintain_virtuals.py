#!/usr/bin/env python3
"""Keep Dart/Flutter virtuals tied to actually packaged, exact-version providers.

Called by source/binary release automation and both sides of scheduled dedupe.
Never asserts that an old SDK is compatible with a newer versioned virtual.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

PROVIDERS = {
    "dart": ("dev-lang/dart", "dev-lang/dart-bin"),
    "flutter": ("dev-lang/flutter", "dev-lang/flutter-bin"),
}
VERSION = re.compile(r"^(\d+(?:\.\d+){2,})(?:-r(\d+))?\.ebuild$")
PINNED_VIRTUAL = re.compile(
    r"(?<![<>!=~])(?:~|=)virtual/(dart|flutter)-(\d+(?:\.\d+){2,})(?:-r\d+)?"
)
BOUNDED_LOWER_VIRTUAL = re.compile(
    r">=\s*virtual/(dart|flutter)-(\d+(?:\.\d+){2,})(?:-r\d+)?(?::=)?"
)
BOUNDED_UPPER_VIRTUAL = re.compile(
    r"<\s*virtual/(dart|flutter)-(\d+(?:\.\d+){2,})(?:-r\d+)?"
)


def parsed_version(filename: str, package: str):
    prefix = package + "-"
    if not filename.startswith(prefix):
        return None
    match = VERSION.fullmatch(filename[len(prefix):])
    if not match:
        return None
    return match.group(1), int(match.group(2) or "0")


def version_key(version: str):
    return tuple(int(part) for part in version.split("."))


def matching_ebuilds(root: Path, package_dir: str, version: str):
    directory = root / package_dir
    name = directory.name
    return sorted(
        p for p in directory.glob("*.ebuild")
        if (parsed := parsed_version(p.name, name)) and parsed[0] == version
    )


def available_providers(root: Path, package: str, version: str):
    return [
        directory for directory in PROVIDERS[package]
        if matching_ebuilds(root, directory, version)
    ]


def provider_keywords(root: Path, providers: list[str], version: str):
    keywords = set()
    for directory in providers:
        for path in matching_ebuilds(root, directory, version):
            match = re.search(r'^KEYWORDS="([^"]+)"', path.read_text(), re.M)
            if match is None:
                raise ValueError(f"missing KEYWORDS in {path}")
            keywords.update(match.group(1).split())
    if not keywords:
        raise ValueError("no keyworded virtual providers")
    return " ".join(sorted(keywords))


def virtual_content(root: Path, package: str, version: str):
    providers = available_providers(root, package, version)
    if not providers:
        raise ValueError(f"no real provider for virtual/{package}-{version}")
    keywords = provider_keywords(root, providers, version)
    slot = '0/${PV}' if package == "dart" else "0"
    alternatives = "\n".join(
        f"\t~{directory}-{version}" for directory in providers
    )
    return (
        "# Copyright 2026 Gentoo Authors\n"
        "# Distributed under the terms of the GNU General Public License v2\n\n"
        "EAPI=8\n\n"
        f'DESCRIPTION="Virtual for the {package.title()} SDK"\n\n'
        f'SLOT="{slot}"\n'
        f'KEYWORDS="{keywords}"\n\n'
        f'RDEPEND="|| (\n{alternatives}\n)"\n'
    )


def ensure_virtual(root: Path, package: str, version: str):
    """Create/revise an exact-version virtual, retaining existing ebuild bytes."""
    if package not in PROVIDERS or not re.fullmatch(r"\d+(?:\.\d+){2,}", version):
        raise ValueError(f"invalid virtual target {package}-{version}")
    expected = virtual_content(root, package, version)
    directory = root / "virtual" / package
    directory.mkdir(parents=True, exist_ok=True)
    existing = matching_ebuilds(root, f"virtual/{package}", version)
    latest = max(existing, key=lambda p: parsed_version(p.name, package)[1], default=None)
    # Reusing an older identical recipe would downgrade the published
    # revision when the provider set reverts to a previous configuration.
    if latest is not None and latest.read_text() == expected:
        return None
    revision = parsed_version(latest.name, package)[1] + 1 if latest else 0
    suffix = "" if revision == 0 else f"-r{revision}"
    path = directory / f"{package}-{version}{suffix}.ebuild"
    if path.exists():
        raise ValueError(f"refusing to overwrite {path}")
    path.write_text(expected)
    return path


def all_versions(root: Path, package: str):
    versions = set()
    for directory in PROVIDERS[package]:
        name = directory.split("/")[-1]
        for path in (root / directory).glob("*.ebuild"):
            parsed = parsed_version(path.name, name)
            if parsed:
                versions.add(parsed[0])
    return sorted(versions, key=version_key)


def prepare(root: Path):
    """Publish a new virtual whenever at least one version-matched provider exists."""
    for package in PROVIDERS:
        versions = all_versions(root, package)
        if versions:
            ensure_virtual(root, package, versions[-1])


def pinned_virtual_consumers(
    root: Path,
    package: str,
    version: str,
    surviving_versions: set[str] | None = None,
):
    consumers = []
    surviving = surviving_versions if surviving_versions is not None else set()
    target_key = version_key(version)
    for path in root.glob("*/*/*.ebuild"):
        if path.parent == root / "virtual" / package:
            continue
        text = path.read_text()
        matched = False
        for match in PINNED_VIRTUAL.finditer(text):
            if match.group(1) == package and match.group(2) == version:
                matched = True
                break
        if not matched and surviving_versions is not None:
            lowers = [
                m.group(2) for m in BOUNDED_LOWER_VIRTUAL.finditer(text)
                if m.group(1) == package
            ]
            uppers = [
                m.group(2) for m in BOUNDED_UPPER_VIRTUAL.finditer(text)
                if m.group(1) == package
            ]
            if lowers:
                lower = max(lowers, key=version_key)
                upper = min(uppers, key=version_key) if uppers else None
                lower_key = version_key(lower)
                upper_key = version_key(upper) if upper else None
                target_ok = target_key >= lower_key and (
                    upper_key is None or target_key < upper_key
                )
                other_ok = any(
                    version_key(v) >= lower_key
                    and (upper_key is None or version_key(v) < upper_key)
                    for v in surviving
                )
                if target_ok and not other_ok:
                    matched = True
        if matched:
            consumers.append(str(path.relative_to(root)))
    return consumers


def cleanup(root: Path):
    """After dedupe, refresh outdated alternatives and retire orphaned virtuals.

    Orphan removal needs a newer viable virtual, and refuses exact-pinned users.
    A missing or unsupported provider never becomes an invented dependency.
    """
    for package in PROVIDERS:
        directory = root / "virtual" / package
        old = sorted(directory.glob("*.ebuild"))
        existing_versions = {
            parsed[0] for p in old
            if (parsed := parsed_version(p.name, package))
        }
        live_versions = set(all_versions(root, package))
        newest_live = max(live_versions, key=version_key) if live_versions else None
        if not newest_live:
            raise ValueError(f"no viable providers for virtual/{package}")
        # g2 may remove an older virtual ebuild even while a matching
        # source provider survives (e.g. Flutter 3.47.2 after deduping its
        # binary package). Reconcile every surviving provider version, not
        # only virtual versions which g2 happened to retain.
        ensure_virtual(root, package, newest_live)
        for version in sorted(existing_versions | live_versions, key=version_key):
            paths = matching_ebuilds(root, f"virtual/{package}", version)
            if version not in live_versions:
                if version_key(version) >= version_key(newest_live):
                    raise ValueError(f"no newer provider replaces virtual/{package}-{version}")
                consumers = pinned_virtual_consumers(
                    root, package, version, surviving_versions=live_versions
                )
                if consumers:
                    raise ValueError(
                        f"cannot retire pinned virtual/{package}-{version}: "
                        + ", ".join(consumers)
                    )
                for path in paths:
                    path.unlink()
                continue
            # A source-only or binary-only surviving version must not keep an
            # obsolete alternative in the active virtual revision.
            ensure_virtual(root, package, version)
            paths = matching_ebuilds(root, f"virtual/{package}", version)
            latest = max(paths, key=lambda p: parsed_version(p.name, package)[1])
            # Drop all older revisions, even when their bytes equal the
            # newest one. The snapshot restore can reintroduce duplicates.
            obsolete = [path for path in paths if path != latest]
            if obsolete:
                consumers = pinned_virtual_consumers(root, package, version)
                if consumers:
                    raise ValueError(
                        f"cannot revise pinned virtual/{package}-{version}: "
                        + ", ".join(consumers)
                    )
                for path in obsolete:
                    path.unlink()
        for path in directory.glob("*.ebuild"):
            parsed = parsed_version(path.name, package)
            if not parsed:
                raise ValueError(f"unrecognised virtual ebuild: {path}")
            if not available_providers(root, package, parsed[0]):
                raise ValueError(f"unsatisfied virtual left behind: {path}")



def check(root: Path, snapshot: Path | None = None):
    """Verify the actual candidate without mutating it, prior to publication."""
    for package in PROVIDERS:
        directory = root / "virtual" / package
        providers = set(all_versions(root, package))
        if not providers:
            raise ValueError(f"no viable providers for virtual/{package}")
        actual = {}
        for path in directory.glob("*.ebuild"):
            parsed = parsed_version(path.name, package)
            if not parsed:
                raise ValueError(f"unrecognised virtual ebuild: {path}")
            version, revision = parsed
            if version not in providers:
                raise ValueError(f"unsatisfied virtual: {path}")
            if version in actual:
                raise ValueError(f"duplicate virtual revisions for {package}-{version}")
            if path.read_text() != virtual_content(root, package, version):
                raise ValueError(f"stale provider metadata in {path}")
            actual[version] = revision
            if snapshot is not None:
                previous = snapshot / package
                if not previous.is_dir():
                    raise ValueError(f"missing virtual snapshot: {previous}")
                revisions = [
                    old_parsed[1] for old in previous.glob("*.ebuild")
                    if (old_parsed := parsed_version(old.name, package))
                    and old_parsed[0] == version
                ]
                old = previous / path.name
                if old.exists() and old.read_bytes() != path.read_bytes():
                    raise ValueError(f"in-place virtual revision change: {path}")
                if revisions and revision < max(revisions):
                    raise ValueError(f"virtual revision regressed: {path}")
        missing = providers - actual.keys()
        if missing:
            raise ValueError(f"missing exact-version virtual/{package}: {sorted(missing)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("ensure", "prepare", "cleanup", "check"))
    parser.add_argument("root", type=Path)
    parser.add_argument("package", nargs="?")
    parser.add_argument("version", nargs="?")
    parser.add_argument("--snapshot", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "ensure":
            if not args.package or not args.version:
                parser.error("ensure requires package and version")
            ensure_virtual(args.root, args.package, args.version)
        elif args.action == "prepare":
            prepare(args.root)
        elif args.action == "cleanup":
            cleanup(args.root)
        else:
            check(args.root, args.snapshot)
    except ValueError as error:
        print(f"virtual reconciliation refused: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
