"""Regression tests for the Portage postsync notification hook."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import time
import unittest


HOOK = (
    Path(__file__).resolve().parents[1]
    / "app-portage/portage-sync-notifier/files/portage-sync-notifier-r1"
)
BASH = shutil.which("bash")


class PortageSyncNotifierTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.bus = self.root / str(os.getuid()) / "bus"
        self.bus.parent.mkdir()
        self.sock = socket.socket(socket.AF_UNIX)
        self.addCleanup(self.sock.close)
        self.sock.bind(str(self.bus))
        self.log = self.root / "calls"
        self.release = self.root / "release"
        self.done = self.root / "done"
        self.env = dict(
            os.environ,
            PATH=f"{self.bin}:{os.environ['PATH']}",
            CALL_LOG=str(self.log),
            RELEASE=str(self.release),
            DONE=str(self.done),
        )
        self.executable("runuser", '#!/bin/sh\nshift 3\nexec "$@"\n')
        self.executable(
            "gdbus",
            """#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys
import time

args = sys.argv[1:]
with open(os.environ["CALL_LOG"], "a") as log:
    log.write(json.dumps(args) + "\\n")

method = args[args.index("--method") + 1]
mode = os.environ["MODE"]
if method == "org.freedesktop.DBus.GetNameOwner":
    if mode == "hang":
        while not Path(os.environ["RELEASE"]).exists():
            time.sleep(0.05)
        Path(os.environ["DONE"]).touch()
        sys.exit(1)
    if mode == "missing":
        print("NameHasNoOwner", file=sys.stderr)
        sys.exit(1)
    if mode == "malformed":
        print("('org.freedesktop.Notifications',)")
    else:
        print("(':1.42',)")
elif method == "org.freedesktop.Notifications.Notify":
    if mode == "disappeared":
        print("NameHasNoOwner", file=sys.stderr)
        sys.exit(1)
    print("(uint32 1,)")
else:
    sys.exit(2)
""",
        )

    def executable(self, name, content):
        path = self.bin / name
        path.write_text(content)
        path.chmod(0o755)

    def invoke(self, mode="present", *, wait=True, bus=None, limit=8, env=None):
        script = 'source "$1"; notify_users "$2"'
        if wait:
            script += "; wait"
        return subprocess.run(
            [BASH, "-c", script, "_", str(HOOK), str(bus or self.bus)],
            env=dict(env or self.env, MODE=mode),
            capture_output=True,
            text=True,
            timeout=limit,
            check=True,
        )

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def assert_silent(self, result):
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")

    def wait_for_file(self, path):
        deadline = time.monotonic() + 2
        while not path.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(path.exists(), str(path))

    def test_running_service_receives_notification_at_unique_name(self):
        self.assert_silent(self.invoke())
        query, notify = self.calls()
        self.assertEqual(query[query.index("--dest") + 1], "org.freedesktop.DBus")
        self.assertEqual(
            query[query.index("--method") + 1],
            "org.freedesktop.DBus.GetNameOwner",
        )
        self.assertEqual(notify[notify.index("--dest") + 1], ":1.42")
        self.assertEqual(
            notify[notify.index("--method") + 1],
            "org.freedesktop.Notifications.Notify",
        )
        self.assertIn("unix:path=" + str(self.bus), notify)
        self.assertIn("'Portage Sync Finished'", notify)
        self.assertNotIn("successfully", " ".join(notify))
        for call in (query, notify):
            self.assertEqual(call[call.index("--timeout") + 1], "2")

    def test_no_running_service_does_not_send_or_activate(self):
        self.assert_silent(self.invoke("missing"))
        self.assertEqual(len(self.calls()), 1)

    def test_invalid_owner_is_not_used(self):
        self.assert_silent(self.invoke("malformed"))
        self.assertEqual(len(self.calls()), 1)

    def test_disappearing_service_is_nonfatal(self):
        self.assert_silent(self.invoke("disappeared"))
        self.assertEqual(len(self.calls()), 2)
        self.assertIn(":1.42", self.calls()[1])

    def test_non_socket_is_ignored(self):
        regular = self.bus.parent / "regular"
        regular.touch()
        self.assert_silent(self.invoke(bus=regular))
        self.assertEqual(self.calls(), [])

    def test_missing_tools_are_ignored(self):
        self.assert_silent(self.invoke(env=dict(self.env, PATH=str(self.root))))
        self.assertEqual(self.calls(), [])

    def test_unresponsive_service_is_bounded(self):
        self.assert_silent(self.invoke("hang"))
        self.assertEqual(len(self.calls()), 1)

    def test_hook_does_not_wait_or_hold_output_pipes_open(self):
        try:
            self.assert_silent(self.invoke("hang", wait=False, limit=2))
            self.wait_for_file(self.log)
        finally:
            self.release.touch()
        self.wait_for_file(self.done)


if __name__ == "__main__":
    unittest.main()
