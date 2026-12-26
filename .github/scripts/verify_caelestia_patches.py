#!/usr/bin/env python3
"""Verify the exact generated Caelestia archive and apply its downstream patches."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile


def patch_paths(ebuild: Path) -> list[Path]:
    """Read the literal PATCHES array used by the Caelestia ebuilds, not shell code."""
    content = ebuild.read_text()
    arrays = re.findall(r"^PATCHES=\(\n(.*?)^\)", content, re.MULTILINE | re.DOTALL)
    if len(arrays) != 1:
        raise ValueError(f"{ebuild}: expected one literal PATCHES array")
    paths = []
    for raw in arrays[0].splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r'"\${FILESDIR}/\${PN}(-[A-Za-z0-9_.-]+\.patch)"', line)
        if not match:
            raise ValueError(f"{ebuild}: unsupported PATCHES entry {line!r}")
        paths.append(ebuild.parent / "files" / (ebuild.parent.name + match.group(1)))
    if not paths:
        raise ValueError(f"{ebuild}: empty PATCHES array")
    return paths


def verify_archive(ebuild: Path, archive: Path) -> None:
    distfile = ebuild.stem + ".tar.gz"
    manifest = ebuild.parent / "Manifest"
    entries = [line.split() for line in manifest.read_text().splitlines()]
    matches = [entry for entry in entries if entry[:2] == ["DIST", distfile]]
    if len(matches) != 1:
        raise ValueError(f"{manifest}: expected one DIST entry for {distfile}")
    entry = matches[0]
    expected = dict(zip(entry[3::2], entry[4::2], strict=True))
    data = archive.read_bytes()
    if len(data) != int(entry[2]) or any(
        expected.get(name) != constructor(data).hexdigest()
        for name, constructor in (("SHA512", hashlib.sha512), ("BLAKE2B", hashlib.blake2b))
    ):
        raise ValueError(f"{distfile}: size or checksum does not match Manifest")


def verify_candidate(ebuild: Path, archive: Path) -> None:
    verify_archive(ebuild, archive)
    patches = patch_paths(ebuild)
    with tempfile.TemporaryDirectory(prefix="caelestia-patch-check-") as tmp:
        work = Path(tmp)
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(work, filter="data")
        roots = list(work.iterdir())
        if len(roots) != 1 or not roots[0].is_dir() or roots[0].is_symlink():
            raise ValueError(f"{archive}: expected one upstream source directory")
        for patch in patches:
            print(f"Checking {ebuild.name}: {patch.name}", flush=True)
            try:
                with patch.open("rb") as patch_file:
                    subprocess.run(
                        ["patch", "--batch", "--forward", "--fuzz=0", "-p1"],
                        cwd=roots[0],
                        stdin=patch_file,
                        check=True,
                    )
            except (OSError, subprocess.CalledProcessError) as exc:
                raise ValueError(
                    f"{ebuild.name}: {patch.name} no longer applies; "
                    "rebase the downstream patch before publishing this update"
                ) from exc


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ebuild", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        verify_candidate(args.ebuild.resolve(), args.archive.resolve())
    except (ValueError, OSError, tarfile.TarError) as exc:
        parser.exit(1, f"::error::{exc}\n")


if __name__ == "__main__":
    main()
