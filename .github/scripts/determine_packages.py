#!/usr/bin/env python3

import hashlib
import json
import os
import re
from pathlib import Path


CORE_PACKAGES = (
    "gui-apps/quickshell",
    "gui-apps/caelestia-shell",
    "gui-apps/caelestia-cli",
    "gui-apps/caelestia-meta",
)
PYTHON_PACKAGES = {"dev-python/materialyoucolor"}
FONT_PACKAGES = {
    "media-fonts/material-symbols-variable",
    "media-fonts/rubik",
}
FLUTTER_PACKAGES = {
    "dev-lang/flutter",
    "virtual/flutter",
    "dev-libs/flutter-engine",
    "dev-lang/dart",
    "virtual/dart",
}
EXPENSIVE_SOURCE_PACKAGES = {
    # Epic DEB requires an unusually slow WebKitGTK dependency source build.
    "games-util/epic-games-launcher",
    "dev-lang/flutter",
    "dev-libs/flutter-engine",
}
EXPENSIVE_STEP_TIMEOUT = 350


def normalize_path(path):
    while path.startswith("./"):
        path = path[2:]
    return path


def atom_from_path(path):
    parts = Path(normalize_path(path)).parts
    if len(parts) != 3 or not parts[2].endswith(".ebuild"):
        return None
    return f"={parts[0]}/{parts[2][:-7]}"


def cp_from_atom(atom):
    package_or_cpv = atom.removeprefix("=")
    category, package_version = package_or_cpv.split("/", 1)
    m = re.match(r"^(.+?)-[0-9]+", package_version)
    if m:
        return f"{category}/{m.group(1)}"
    return f"{category}/{package_version}"


def cache_id(group, package):
    canonical = f"{group}\n{package}".encode()
    return hashlib.sha256(canonical).hexdigest()[:16]


def matrix_entry(group, package, source_target):
    cp = cp_from_atom(package)
    if cp in FLUTTER_PACKAGES:
        cache_lineage = "flutter"
    elif group.startswith("caelestia-"):
        cache_lineage = group
    else:
        cache_lineage = f"{group}-{cache_id(group, package)}"

    entry = {
        "group": group,
        "package": package,
        "source_target": source_target,
        "cache_id": cache_id(group, package),
        "cache_lineage": cache_lineage,
    }
    if source_target and cp in EXPENSIVE_SOURCE_PACKAGES:
        entry["step_timeout"] = EXPENSIVE_STEP_TIMEOUT
    return entry


def build_matrix(changed_files, source_files=()):
    normalized_files = {normalize_path(path) for path in changed_files}
    source_atoms = {
        atom
        for path in source_files
        if (atom := atom_from_path(path)) is not None
    }
    grouped = {
        "caelestia-core": set(),
        "caelestia-python": set(),
        "caelestia-fonts": set(),
        "generic": set(),
    }

    for path in normalized_files:
        atom = atom_from_path(path)
        if atom is None:
            continue
        package = cp_from_atom(atom)
        if package in CORE_PACKAGES:
            grouped["caelestia-core"].add(atom)
        elif package in PYTHON_PACKAGES:
            grouped["caelestia-python"].add(atom)
        elif package in FONT_PACKAGES:
            grouped["caelestia-fonts"].add(atom)
        else:
            grouped["generic"].add(atom)

    matrix = []
    core_atoms = grouped["caelestia-core"]
    if core_atoms:
        ordered_core = []
        for package in CORE_PACKAGES:
            package_atoms = sorted(atom for atom in core_atoms if cp_from_atom(atom) == package)
            ordered_core.extend(package_atoms)
        matrix.extend(
            matrix_entry("caelestia-core", package, package in source_atoms)
            for package in ordered_core
        )

    for group in ("caelestia-python", "caelestia-fonts"):
        matrix.extend(
            matrix_entry(group, package, package in source_atoms)
            for package in sorted(grouped[group])
        )

    matrix.extend(
        matrix_entry("generic", package, package in source_atoms)
        for package in sorted(grouped["generic"])
    )

    return matrix


if __name__ == "__main__":
    print(json.dumps(build_matrix(
        os.environ.get("CHANGED_FILES", "").split(),
        os.environ.get("SOURCE_FILES", "").split(),
    )))
