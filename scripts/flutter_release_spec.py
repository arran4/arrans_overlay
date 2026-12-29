#!/usr/bin/env python3
"""Validated identity shared by the Flutter and Engine source generators."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re


SHA = re.compile(r"[0-9a-f]{40}\Z")
VERSION = re.compile(r"\d+\.\d+\.\d+(-r\d+)?\Z")
BASE_VERSION = re.compile(r"\d+\.\d+\.\d+\Z")


def _semver_tuple(version: str) -> tuple[int, int, int]:
    if not BASE_VERSION.fullmatch(version):
        raise ValueError(f"invalid semantic version: {version!r}")
    major, minor, patch = version.split(".")
    return (int(major), int(minor), int(patch))


def dart_compatibility_bounds(
    dart_sdk_version: str, host_dart_constraint: str,
) -> tuple[str, str]:
    """Return Portage inclusive lower and exclusive upper Dart bounds.

    Upstream ``packages/flutter_tools/pubspec.yaml`` limits major upgrades
    (e.g. ``^3.13.0-0`` -> ``<4.0.0``), while Dart VM kernel/snapshot ABI
    versions bump per minor release (e.g. 3.13=138, 3.14=141). Bind
    Portage dependencies to ``[pinned_sdk, min(next_minor, constraint_upper))``.
    """
    sdk = _semver_tuple(dart_sdk_version)
    constraint = host_dart_constraint.strip()
    if constraint.startswith("^"):
        base = constraint[1:].split("-", 1)[0]
        lower = _semver_tuple(base)
        upper = (lower[0] + 1, 0, 0)
    else:
        match = re.fullmatch(
            r">=\s*(\d+\.\d+\.\d+)(?:-[^\s<]+)?\s+<\s*(\d+\.\d+\.\d+)(?:-[^\s]+)?",
            constraint,
        )
        if not match:
            raise ValueError(
                f"unsupported Flutter host Dart constraint: {host_dart_constraint!r}"
            )
        lower = _semver_tuple(match.group(1))
        upper = _semver_tuple(match.group(2))

    if sdk < lower or sdk >= upper:
        raise ValueError(
            f"pinned Dart SDK {dart_sdk_version} does not satisfy "
            f"host constraint {host_dart_constraint!r}"
        )

    abi_upper = (sdk[0], sdk[1] + 1, 0)
    effective_upper = min(abi_upper, upper)
    upper_str = ".".join(str(part) for part in effective_upper)
    return dart_sdk_version, upper_str


@dataclass(frozen=True)
class FlutterReleaseSpec:
    """Everything which identifies one reviewed Flutter source release."""

    version: str
    framework_revision: str
    engine_revision: str
    dart_revision: str
    dart_sdk_version: str
    material_fonts_revision: str
    gradle_wrapper_revision: str
    release_date: str
    host_dart_constraint: str
    framework_commit_date: str = ""
    engine_commit_date: str = ""

    @property
    def base_version(self) -> str:
        return self.version.split("-r")[0]

    def validate(self) -> None:
        if not VERSION.fullmatch(self.version):
            raise ValueError(f"invalid Flutter version: {self.version!r}")
        if not BASE_VERSION.fullmatch(self.dart_sdk_version):
            raise ValueError(
                f"invalid Flutter Dart SDK version: {self.dart_sdk_version!r}"
            )
        dart_compatibility_bounds(
            self.dart_sdk_version, self.host_dart_constraint
        )
        for field in (
            "framework_revision", "engine_revision", "dart_revision",
            "material_fonts_revision", "gradle_wrapper_revision",
        ):
            value = getattr(self, field)
            if not SHA.fullmatch(value):
                raise ValueError(f"invalid {field}: {value!r}")
        if not self.release_date:
            raise ValueError("Flutter release date is missing")
        if not self.host_dart_constraint:
            raise ValueError("Flutter host Dart constraint is missing")

    @classmethod
    def from_dict(cls, source: dict[str, object]) -> "FlutterReleaseSpec":
        fields = {}
        for field in cls.__dataclass_fields__:
            val = source.get(field)
            if val is None and field in ("framework_commit_date", "engine_commit_date"):
                val = ""
            fields[field] = val
        if any(not isinstance(value, str) for value in fields.values()):
            raise ValueError("release spec is missing a required string field")
        result = cls(**fields)  # type: ignore[arg-type]
        result.validate()
        return result

    @classmethod
    def read(cls, path: Path) -> "FlutterReleaseSpec":
        try:
            source = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"cannot read release spec {path}: {exc}") from exc
        if not isinstance(source, dict):
            raise ValueError("release spec must be a JSON object")
        return cls.from_dict(source)

    def write(self, path: Path) -> None:
        self.validate()
        path.write_text(
            json.dumps(asdict(self), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
