#!/usr/bin/env python3
"""Refresh only the updater-owned section of a Caelestia PR description."""

from pathlib import Path
import sys

START = "<!-- caelestia-updater:begin -->"
END = "<!-- caelestia-updater:end -->"


def refresh_body(previous: str, sha: str, shell: str, cli: str, m3: str, qs: str) -> str:
    generated = f"""{START}
## Current generated candidate

- Commit: `{sha}`
- Shell: `v{shell}`
- CLI: `v{cli}`
- M3Shapes lock: `{m3}`
- QuickShell lock: `{qs}`

Changed release archives were checked against the generated Manifest and inherited
patches applied in order. Native package CI and review of build/runtime dependencies,
including the upstream QuickShell lock, are still required.
{END}"""
    if START not in previous and END not in previous:
        return previous + ("\n\n" if previous else "") + generated + "\n"
    if previous.count(START) != 1 or previous.count(END) != 1 or previous.index(START) >= previous.index(END):
        raise ValueError("Malformed updater section; refusing to overwrite PR description")
    before, remainder = previous.split(START)
    _, after = remainder.split(END)
    return before + generated + after


if __name__ == "__main__":
    body, *candidate = sys.argv[1:]
    print(refresh_body(Path(body).read_text(), *candidate), end="")
