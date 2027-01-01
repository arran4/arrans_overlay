#!/usr/bin/env python3
"""Post-emerge headless smoke test for Epic's packaged AppImage.

The Gentoo CI container has no usable FUSE device or graphical session.
Extract-and-run exercises the *installed wrapper* and vendor payload without
replacing the normal FUSE-based launcher for real users.
"""
import os
import pwd
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

launcher = Path("/usr/bin/EpicGamesLauncher-appimage")
appimage = Path("/opt/epic-games-launcher/EpicGamesLauncher.AppImage")
if not launcher.is_file() or not os.access(launcher, os.X_OK):
    sys.exit(f"FAIL: installed launcher missing or not executable: {launcher}")
if not appimage.is_file() or not os.access(appimage, os.X_OK):
    sys.exit(f"FAIL: installed AppImage missing or not executable: {appimage}")
with appimage.open("rb") as packaged_file:
    magic = packaged_file.read(4)
if magic != b"\x7fELF":
    sys.exit("FAIL: installed AppImage does not start with ELF magic")
wrapper = launcher.read_text()
if str(appimage) not in wrapper or "exec " not in wrapper:
    sys.exit("FAIL: wrapper does not exec installed AppImage")
desktop_files = list(Path("/usr/share/applications").glob("*.desktop"))
if not any(
    re.search(r"^Exec=EpicGamesLauncher-appimage(?:\s|$)", p.read_text(errors="replace"), re.M)
    for p in desktop_files
):
    sys.exit("FAIL: desktop entry does not invoke installed AppImage wrapper")

print("Installed AppImage, launcher wrapper and desktop entry: OK", flush=True)
# The AppImage's --appimage-extract was already exercised by src_unpack.
# This invocation executes the *installed wrapper*, which in turn executes
# the AppImage runtime and extracts/starts the embedded Linux executable.
user = pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="epic-appimage-smoke-") as home:
    os.chown(home, user.pw_uid, user.pw_gid)
    env = dict(os.environ)
    env.update({
        "HOME": home,
        "XDG_CONFIG_HOME": home,
        "XDG_CACHE_HOME": home,
        "APPIMAGE_EXTRACT_AND_RUN": "1",
        "EGL_DISABLE_SELF_UPDATE": "1",
        "DISPLAY": "",
        "WAYLAND_DISPLAY": "",
        "TMPDIR": home,
    })
    env.pop("XDG_RUNTIME_DIR", None)
    try:
        process = subprocess.Popen(
            [str(launcher), "--version"], cwd=home, env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            user=user.pw_uid, group=user.pw_gid, start_new_session=True,
        )
    except OSError as exc:
        sys.exit(f"FAIL: could not exec AppImage launcher: {exc}")
    try:
        output, _ = process.communicate(timeout=45)
        status = process.returncode
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            output, _ = process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            output, _ = process.communicate()
        status = 124

    log = output.decode("utf-8", errors="replace")
    print(f"AppImage launch exit status: {status}", flush=True)
    print("AppImage output tail:\n" + log[-4000:], flush=True)
    fatal = (
        status in (126, 127, 124, -signal.SIGSEGV)
        or bool(re.search(
            r"error while loading shared libraries|symbol lookup error|"
            r"cannot open shared object file|undefined symbol|"
            r"GLIBC_[0-9.]+.*not found|"
            r"dlopen\(\).*failed|FUSE.*error|libfuse.*not found|"
            r"cannot execute|No such file or directory",
            log, re.I,
        ))
    )
    if fatal:
        # Print a fuller dependency diagnosis when the loader reports only
        # the first missing SONAME. The AppImage may carry some of these
        # libraries itself; ldd is diagnostic, not a substitute for the run.
        if "error while loading shared libraries" in log:
            with tempfile.TemporaryDirectory(prefix="epic-appimage-ldd-") as tmp:
                try:
                    extracted = subprocess.run(
                        [str(appimage), "--appimage-extract"],
                        cwd=tmp, stdout=subprocess.DEVNULL,
                        stderr=subprocess.PIPE, timeout=60, check=True,
                    )
                    matches = list((Path(tmp) / "squashfs-root").rglob("EpicGamesLauncher"))
                    for candidate in matches[:5]:
                        if not candidate.is_file():
                            continue
                        with candidate.open("rb") as binary_file:
                            if binary_file.read(4) != b"\x7fELF":
                                continue
                        result = subprocess.run(
                            ["ldd", str(candidate)], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, timeout=10,
                        )
                        print(f"Extracted binary dependency scan: {candidate.relative_to(tmp)}")
                        print(result.stdout[-12000:])
                except (OSError, subprocess.SubprocessError) as exc:
                    print(f"Dependency scan unavailable: {exc}")
        sys.exit("FAIL: AppImage runtime or embedded launcher failed")
    if status != 0 and not re.search(
        r"cannot open display|cannot connect to display|"
        r"no display|display.*not set|qt\.qpa.*display|"
        r"failed to open.*display|unable to open.*display",
        log, re.I,
    ):
        sys.exit(f"FAIL: unexpected headless AppImage exit status {status}")
    print("PASS: headless AppImage launcher executed (display/OAuth not tested)")
