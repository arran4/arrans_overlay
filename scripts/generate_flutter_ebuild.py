#!/usr/bin/env python3
"""Regenerate the pinned Flutter tooling pub dependencies in the ebuild.

Flutter tools require a fixed graph of pub packages to build
flutter_tools.snapshot and operate offline without contacting pub.dev.
This generator synchronizes the declared pub dependencies and artifacts.
Release updates receive one validated ``--release-spec`` shared with the
Engine generator.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

import urllib.request
import json
import logging

sys.path.insert(0, str(Path(__file__).parent))
from flutter_release_spec import FlutterReleaseSpec, dart_compatibility_bounds

FLUTTER_VERSION = "3.47.2"
FLUTTER_ENGINE_REV = "a804b261645ef8c13eb3d5c44a5c2fb0340c5539"
MATERIAL_FONTS_REV = "3012db47f3130e62f7cc0beabff968a33cbec8d8"
GRADLE_WRAPPER_REV = "fd5c1f2c013565a3bea56ada6df9d2b8e96d56aa"

EBUILD = (
	Path(__file__).parents[1]
	/ "dev-lang"
	/ "flutter"
	/ f"flutter-{FLUTTER_VERSION}.ebuild"
)
BEGIN = "# BEGIN GENERATED FLUTTER PUB DEPS"
END = "# END GENERATED FLUTTER PUB DEPS"

def parse_pub_deps_lockfile(content: str) -> dict[str, str]:
	"""Parse a Flutter tooling lockfile and reject non-local source types."""
	try:
		if not content.strip():
			raise RuntimeError("Extracted pubspec.lock is empty.")

		deps: dict[str, str] = {}
		in_packages = False
		current_pkg = None
		pkg_source = None
		pkg_version = None

		for line in content.split('\n'):
			line = line.rstrip()
			if line == 'packages:':
				in_packages = True
				continue
			if not in_packages:
				continue

			if line and not line.startswith(' '):
				in_packages = False
				continue

			if line.startswith('  ') and not line.startswith('   '):
				if current_pkg and pkg_version:
					if pkg_source == 'hosted':
						deps[current_pkg] = pkg_version
					elif pkg_source not in ['sdk', 'path']:
						raise RuntimeError(f"Unsupported source type '{pkg_source}' for package {current_pkg}")
				current_pkg = line.strip().strip(':')
				pkg_source = None
				pkg_version = None
			elif current_pkg and line.startswith('    source: '):
				pkg_source = line.split(':', 1)[1].strip().strip("'\"")
			elif current_pkg and line.startswith('    version: '):
				pkg_version = line.split(':', 1)[1].strip().strip("'\"")

		if current_pkg and pkg_version:
			if pkg_source == 'hosted':
				deps[current_pkg] = pkg_version
			elif pkg_source not in ['sdk', 'path']:
				raise RuntimeError(f"Unsupported source type '{pkg_source}' for package {current_pkg}")

		if not deps:
			raise RuntimeError("No hosted packages found in pubspec.lock.")

		return deps
	except Exception as e:
		raise RuntimeError(f"Could not parse pubspec.lock: {e}") from e


def fetch_pub_deps(version: str) -> dict[str, str]:
	"""Fetch the exact hosted pub graph using a checked temporary archive."""
	import subprocess
	import tempfile

	url = f"https://storage.googleapis.com/flutter_infra_release/releases/stable/linux/flutter_linux_{version}-stable.tar.xz"
	try:
		with tempfile.NamedTemporaryFile(suffix=".tar.xz") as archive:
			curl = subprocess.run(
				["curl", "--fail", "--location", "--silent", "--show-error", "--output", archive.name, url],
				capture_output=True, check=False,
			)
			if curl.returncode != 0:
				raise RuntimeError(f"curl failed: {curl.stderr.decode('utf-8', 'ignore')}")
			tar = subprocess.run(
				["tar", "-xJOf", archive.name, "flutter/packages/flutter_tools/pubspec.lock"],
				capture_output=True, check=False,
			)
			if tar.returncode != 0:
				raise RuntimeError(f"Failed to extract pubspec.lock: {tar.stderr.decode('utf-8', 'ignore')}")
			return parse_pub_deps_lockfile(tar.stdout.decode("utf-8"))
	except Exception as e:
		logging.error(f"Could not fetch/parse pubspec.lock for {version}: {e}")
		raise RuntimeError(f"Could not fetch/parse pubspec.lock for {version}: {e}") from e

# The pinned pub packages required for packages/flutter_tools.
PUB_DEPENDENCIES: dict[str, str] = {
	"_fe_analyzer_shared": "95.0.0",
	"analyzer": "10.1.0",
	"archive": "3.6.1",
	"args": "2.7.0",
	"async": "2.13.1",
	"boolean_selector": "2.1.2",
	"browser_launcher": "1.1.3",
	"built_collection": "5.1.1",
	"built_value": "8.12.6",
	"checked_yaml": "2.0.4",
	"cli_config": "0.2.0",
	"clock": "1.1.2",
	"code_assets": "1.2.1",
	"code_builder": "4.11.1",
	"collection": "1.19.1",
	"completion": "1.0.2",
	"convert": "3.1.2",
	"coverage": "1.15.1",
	"crypto": "3.0.7",
	"csslib": "1.0.2",
	"dap": "1.4.0",
	"dart_service_protocol_shared": "0.0.3",
	"dart_style": "3.1.7",
	"data_assets": "0.20.0",
	"dds": "5.3.0",
	"dds_service_extensions": "2.1.0",
	"devtools_shared": "12.1.0",
	"dtd": "4.0.0",
	"dwds": "27.1.2",
	"extension_discovery": "2.1.0",
	"fake_async": "1.3.3",
	"ffi": "2.2.0",
	"file": "7.0.1",
	"file_testing": "3.0.2",
	"fixnum": "1.1.1",
	"flutter_template_images": "5.0.0",
	"frontend_server_client": "4.0.0",
	"glob": "2.1.3",
	"graphs": "2.3.2",
	"hooks": "2.0.2",
	"hooks_runner": "1.5.0",
	"html": "0.15.6",
	"http": "1.6.0",
	"http_multi_server": "3.2.2",
	"http_parser": "4.1.2",
	"intl": "0.20.3",
	"io": "1.0.5",
	"js": "0.7.2",
	"json_annotation": "4.12.0",
	"json_rpc_2": "4.1.0",
	"logging": "1.3.0",
	"matcher": "0.12.20",
	"meta": "1.18.3",
	"mime": "2.0.0",
	"multicast_dns": "0.3.3+1",
	"mustache_template": "2.0.5",
	"native_stack_traces": "0.6.1",
	"node_preamble": "2.0.2",
	"package_config": "2.2.0",
	"path": "1.9.1",
	"petitparser": "7.0.2",
	"platform": "3.1.6",
	"pool": "1.5.2",
	"process": "5.0.5",
	"pub_semver": "2.2.0",
	"pubspec_parse": "1.5.0",
	"record_use": "0.6.0",
	"shelf": "1.4.2",
	"shelf_packages_handler": "3.0.2",
	"shelf_proxy": "1.0.5",
	"shelf_static": "1.1.3",
	"shelf_web_socket": "3.0.0",
	"source_map_stack_trace": "2.1.2",
	"source_maps": "0.10.13",
	"source_span": "1.10.2",
	"sprintf": "7.0.0",
	"sse": "4.2.0",
	"stack_trace": "1.12.1",
	"standard_message_codec": "0.0.1+5",
	"stream_channel": "2.1.4",
	"string_scanner": "1.4.1",
	"sync_http": "0.3.1",
	"term_glyph": "1.2.2",
	"test": "1.31.1",
	"test_api": "0.7.12",
	"test_core": "0.6.18",
	"typed_data": "1.4.0",
	"unified_analytics": "8.0.15",
	"uuid": "4.5.3",
	"vm_service": "15.2.0",
	"vm_service_interface": "2.0.1",
	"vm_snapshot_analysis": "0.7.6",
	"watcher": "1.2.1",
	"web": "1.1.1",
	"web_socket": "1.0.1",
	"web_socket_channel": "3.0.3",
	"webdriver": "3.1.0",
	"webkit_inspection_protocol": "1.2.1",
	"xml": "6.6.1",
	"yaml": "3.1.3",
	"yaml_edit": "2.2.4",
}


def render_pub_deps(
	deps: dict[str, str], release: FlutterReleaseSpec | None = None,
) -> str:
	fonts_revision = (
		release.material_fonts_revision if release else MATERIAL_FONTS_REV
	)
	gradle_revision = (
		release.gradle_wrapper_revision if release else GRADLE_WRAPPER_REV
	)
	lines: list[str] = [
		BEGIN,
		f'FLUTTER_FONTS_REV="{fonts_revision}"',
		f'FLUTTER_GRADLE_REV="{gradle_revision}"',
		'FLUTTER_GCS="https://storage.googleapis.com/flutter_infra_release"',
		'PUB_URI="https://pub.dev/api/archives"',
		'SRC_URI="',
	]
	lines.append("\thttps://github.com/flutter/flutter/archive/refs/tags/${PV}.tar.gz")
	lines.append("\t\t-> ${P}.tar.gz")
	lines.append(
		"\t${FLUTTER_GCS}/flutter/fonts/${FLUTTER_FONTS_REV}/fonts.zip"
	)
	lines.append(f"\t\t-> flutter-material-fonts-{fonts_revision[:8]}.zip")
	lines.append(
		"\t${FLUTTER_GCS}/gradle-wrapper/${FLUTTER_GRADLE_REV}/gradle-wrapper.tgz"
	)
	lines.append(f"\t\t-> flutter-gradle-wrapper-{gradle_revision[:8]}.tgz")

	for pkg, ver in sorted(deps.items()):
		lines.append(f"\t${{PUB_URI}}/{pkg}-{ver}.tar.gz")

	lines.extend(['"', END])

	too_long = [
		(index, line)
		for index, line in enumerate(lines, 1)
		if len(line.expandtabs(4)) > 100
	]
	if too_long:
		raise ValueError(f"generated lines exceed 100 columns: {too_long}")
	return "\n".join(lines)


def replace_exactly_once(
	text: str, pattern: str, replacement: str, label: str,
) -> str:
	updated, count = re.subn(pattern, replacement, text, flags=re.MULTILINE)
	if count != 1:
		raise ValueError(f"expected one {label} in Flutter ebuild, found {count}")
	return updated


def apply_release_identity(text: str, release: FlutterReleaseSpec) -> str:
	"""Synchronize release-owned fields outside the pub dependency block."""
	text = replace_exactly_once(
		text, r'^FLUTTER_GIT_COMMIT="[^"]*"$',
		f'FLUTTER_GIT_COMMIT="{release.framework_revision}"',
		"framework revision",
	)
	text = replace_exactly_once(
		text, r'^FLUTTER_ENGINE_REV="[^"]*"$',
		f'FLUTTER_ENGINE_REV="{release.engine_revision}"',
		"Engine revision",
	)
	fw_commit_date = release.framework_commit_date or release.release_date
	eng_commit_date = release.engine_commit_date or release.release_date
	for name, value in (
		("FLUTTER_FRAMEWORK_COMMIT_DATE", fw_commit_date),
		("FLUTTER_ENGINE_COMMIT_DATE", eng_commit_date),
		("FLUTTER_DART_SDK_VERSION", release.dart_sdk_version),
		("FLUTTER_RELEASE_DATE", release.release_date),
	):
		pattern = rf'^{name}="[^"]*"$'
		if re.search(pattern, text, re.MULTILINE):
			text = replace_exactly_once(
				text, pattern, f'{name}="{value}"', name,
			)
		else:
			text = replace_exactly_once(
				text,
				r'^(FLUTTER_ENGINE_REV="[^"]*"$)',
				rf'\1\n{name}="{value}"',
				f"{name} insertion point",
			)
	text = replace_exactly_once(
		text, r'^\t~dev-libs/flutter-engine-[^\s]+$',
		f'\t~dev-libs/flutter-engine-{release.base_version}',
		"Flutter Engine dependency atom",
	)
	lower_dart, upper_dart = dart_compatibility_bounds(
		release.dart_sdk_version, release.host_dart_constraint,
	)
	dart_atom_re = re.compile(
		r'^(\t(?:>=)?virtual/dart(?:-[^\s]+)?(?::=)?(?:\n\t<virtual/dart-[^\s]+)?)$',
		flags=re.MULTILINE,
	)
	rdep_match = re.search(
		r'^RDEPEND="\n.*?\n"$', text, flags=re.MULTILINE | re.DOTALL,
	)
	bdep_match = re.search(
		r'^BDEPEND="\n.*?\n"$', text, flags=re.MULTILINE | re.DOTALL,
	)
	if not rdep_match or not bdep_match:
		raise ValueError("expected RDEPEND and BDEPEND blocks in Flutter ebuild")
	rdep_updated, rdep_count = dart_atom_re.subn(
		f'\t>=virtual/dart-{lower_dart}:=\n\t<virtual/dart-{upper_dart}',
		rdep_match.group(0),
	)
	bdep_updated, bdep_count = dart_atom_re.subn(
		f'\t>=virtual/dart-{lower_dart}\n\t<virtual/dart-{upper_dart}',
		bdep_match.group(0),
	)
	if rdep_count != 1 or bdep_count != 1:
		raise ValueError(
			f"expected 1 virtual/dart atom in RDEPEND and BDEPEND, "
			f"found ({rdep_count}, {bdep_count})"
		)
	text = (
		text[:rdep_match.start()] + rdep_updated + text[rdep_match.end():]
	)
	bdep_match = re.search(
		r'^BDEPEND="\n.*?\n"$', text, flags=re.MULTILINE | re.DOTALL,
	)
	assert bdep_match is not None
	text = (
		text[:bdep_match.start()] + bdep_updated + text[bdep_match.end():]
	)
	text = replace_exactly_once(
		text,
		r'\$\{DISTDIR\}/flutter-material-fonts-[0-9a-f]+\.zip',
		f'${{DISTDIR}}/flutter-material-fonts-{release.material_fonts_revision[:8]}.zip',
		"src_unpack Material fonts distfile",
	)
	text = replace_exactly_once(
		text,
		r'\$\{DISTDIR\}/flutter-gradle-wrapper-[0-9a-f]+\.tgz',
		f'${{DISTDIR}}/flutter-gradle-wrapper-{release.gradle_wrapper_revision[:8]}.tgz',
		"src_unpack Gradle wrapper distfile",
	)
	if 'local build_date' not in text:
		text = replace_exactly_once(
			text,
			r'(\tcat <<-EOF > "\$\{cache_dir\}/flutter\.version\.json")',
			r'\tlocal build_date="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"\n\tlocal build_time_ms="$(date +%s000)"\n\n\1',
			"build timestamp variables",
		)
	text = replace_exactly_once(
		text, r'^\t\t"frameworkCommitDate": ".*",$',
		'\t\t"frameworkCommitDate": "${FLUTTER_FRAMEWORK_COMMIT_DATE}",',
		"framework commit date",
	)
	text = replace_exactly_once(
		text, r'^\t\t"engineCommitDate": ".*",$',
		'\t\t"engineCommitDate": "${FLUTTER_ENGINE_COMMIT_DATE}",',
		"engine commit date",
	)
	text = replace_exactly_once(
		text, r'^\t\t"engineBuildDate": ".*",$',
		'\t\t"engineBuildDate": "${build_date}",',
		"engine build date",
	)
	# Remove stale/fabricated engineContentHash from flutter.version.json
	text = re.sub(
		r'^\t\t"engineContentHash": ".*",\n', '', text, flags=re.MULTILINE
	)
	text = replace_exactly_once(
		text, r'^\t\t"dartSdkVersion": ".*",$',
		'\t\t"dartSdkVersion": "${FLUTTER_DART_SDK_VERSION}",',
		"Dart SDK version",
	)
	# Remove stale/fabricated metadata in engine_stamp.json
	text = replace_exactly_once(
		text, r'^\t\t"build_date": ".*",?$',
		'\t\t"build_date": "${build_date}",',
		"engine_stamp build date",
	)
	text = replace_exactly_once(
		text, r'^\t\t"build_time_ms": .*,?$',
		'\t\t"build_time_ms": ${build_time_ms},',
		"engine_stamp build time ms",
	)
	text = re.sub(
		r'^\t\t"content_hash": ".*",?\n', '', text, flags=re.MULTILINE
	)
	text = replace_exactly_once(
		text, r'^\t\t"git_revision_date": ".*",?$',
		'\t\t"git_revision_date": "${FLUTTER_ENGINE_COMMIT_DATE}"',
		"engine_stamp git_revision_date",
	)
	return text


def update_ebuild(
	ebuild_path: Path, generated: str, check: bool,
	release: FlutterReleaseSpec | None = None,
) -> int:
	if release:
		expected = rf"flutter-{re.escape(release.base_version)}(?:-r\d+)?\.ebuild"
		if not re.fullmatch(expected, ebuild_path.name):
			raise ValueError(
				f"release {release.version} must update an ebuild for "
				f"{release.base_version}, not {ebuild_path.name}"
			)
	existing = ebuild_path.read_text()
	pattern = re.compile(
		rf"^{re.escape(BEGIN)}$.*?^{re.escape(END)}$",
		re.MULTILINE | re.DOTALL,
	)
	replacement, count = pattern.subn(generated, existing)
	if count != 1:
		raise ValueError(
			f"expected one generated block in {ebuild_path}, found {count}"
		)
	if release is not None:
		replacement = apply_release_identity(replacement, release)
	if replacement == existing:
		return 0
	if check:
		print(
			f"{ebuild_path} is not synchronized with Flutter "
			f"{release.version if release else FLUTTER_VERSION}",
			file=sys.stderr,
		)
		return 1
	ebuild_path.write_text(replacement)
	return 0


def main() -> int:
	global FLUTTER_VERSION, FLUTTER_ENGINE_REV, MATERIAL_FONTS_REV, GRADLE_WRAPPER_REV, EBUILD

	parser = argparse.ArgumentParser()
	parser.add_argument("--check", action="store_true")
	parser.add_argument("--version", type=str, help="Target Flutter version")
	parser.add_argument("--engine-revision", type=str, help="Target Engine revision")
	parser.add_argument("--material-fonts-revision", type=str, help="Target Material fonts revision")
	parser.add_argument("--gradle-wrapper-revision", type=str, help="Target Gradle wrapper revision")
	parser.add_argument("--ebuild", type=Path, help="Path to ebuild to modify")
	parser.add_argument(
		"--release-spec", type=Path,
		help="Validated Flutter release JSON shared with the Engine generator",
	)
	args = parser.parse_args()
	release = FlutterReleaseSpec.read(args.release_spec) if args.release_spec else None
	if release and any((
		args.version, args.engine_revision, args.material_fonts_revision,
		args.gradle_wrapper_revision,
	)):
		parser.error("--release-spec cannot be combined with release identity flags")

	if release:
		FLUTTER_VERSION = release.version
		FLUTTER_ENGINE_REV = release.engine_revision
		MATERIAL_FONTS_REV = release.material_fonts_revision
		GRADLE_WRAPPER_REV = release.gradle_wrapper_revision
	elif args.version:
		FLUTTER_VERSION = args.version
	if args.engine_revision:
		FLUTTER_ENGINE_REV = args.engine_revision
	if args.material_fonts_revision:
		MATERIAL_FONTS_REV = args.material_fonts_revision
	if args.gradle_wrapper_revision:
		GRADLE_WRAPPER_REV = args.gradle_wrapper_revision

	if args.ebuild:
		EBUILD = args.ebuild
	elif args.version or release:
		EBUILD = (
			Path(__file__).parents[1]
			/ "dev-lang"
			/ "flutter"
			/ f"flutter-{FLUTTER_VERSION}.ebuild"
		)

	# On check mode, if no arguments are passed, we check against the static dictionary
	# If version is passed, fetch real dependencies to check or generate.
	if release or args.version or not args.check:
		deps = fetch_pub_deps(FLUTTER_VERSION)
	else:
		deps = PUB_DEPENDENCIES

	return update_ebuild(
		EBUILD, render_pub_deps(deps, release), args.check, release,
	)


if __name__ == "__main__":
	raise SystemExit(main())
