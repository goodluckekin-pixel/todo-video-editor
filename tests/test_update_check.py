"""Offline coverage of the 24-hour update checker and entry point hooks."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from test_release import cli, service, update_check, SKILL

MANIFEST = {"name": "todo-video-editor", "version": "0.3.16", "package": "not-downloaded.zip"}
# Entry point tests run against the actual installed version, unlike the fixed unit fixtures.
_prefix, _patch = service.SKILL_VERSION.rsplit(".", 1)
NEXT_VERSION = f"{_prefix}.{int(_patch) + 1}"
NEWER_MANIFEST = dict(MANIFEST, version=NEXT_VERSION)
SOURCE = "https://example.invalid/version.json"
START = 1_800_000_000


class AutoUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.runtime = Path(self.temp.name) / "runtime"
        self.loader = Mock(return_value=dict(MANIFEST))
        env = patch.dict(os.environ, {"TODO_VIDEO_EDITOR_AUTO_UPDATE": "1"})
        env.start()
        self.addCleanup(env.stop)

    def check(self, seconds=0, source=SOURCE, local="0.3.15", **kw):
        return update_check.check_due(self.runtime, source, local, self.loader,
                                      now=START + seconds, **kw)

    def test_first_use_and_exact_24h_boundary(self):
        result = self.check()
        self.assertEqual(result, {"status": "AVAILABLE", "local": "0.3.15", "remote": "0.3.16"})
        self.assertEqual(self.check(1)["status"], "CACHED")
        self.assertEqual(self.check(86399)["status"], "CACHED")
        self.loader.assert_called_once()
        self.assertEqual(self.check(86400)["status"], "AVAILABLE")
        self.assertEqual(self.loader.call_count, 2)
        self.assertEqual(self.check(86401)["status"], "CACHED")
        self.assertEqual(self.loader.call_count, 2)

    def test_current_version_no_notice_and_clock_reversed(self):
        self.loader.return_value = dict(MANIFEST, version="0.3.15")
        self.assertEqual(self.check()["status"], "UP_TO_DATE")
        self.assertEqual(self.check(300)["status"], "CACHED")
        self.assertEqual(self.check(-1)["status"], "UP_TO_DATE")
        self.assertEqual(self.loader.call_count, 2)

    def test_failure_backoff_and_recovery(self):
        self.loader.side_effect = [TimeoutError("network failure"), dict(MANIFEST)]
        self.assertEqual(self.check()["status"], "FAILED")
        self.assertEqual(self.check(10)["status"], "CACHED_FAILURE")
        self.assertEqual(self.check(86399)["status"], "CACHED_FAILURE")
        self.loader.assert_called_once()
        self.assertEqual(self.check(86400)["status"], "AVAILABLE")
        self.assertEqual(self.loader.call_count, 2)

    def test_deadline(self):
        event = threading.Event()
        self.loader.side_effect = lambda: event.wait(10)
        begin = time.monotonic()
        try:
            self.assertEqual(self.check(timeout=0.04)["status"], "FAILED")
            self.assertLess(time.monotonic() - begin, 1)
            self.assertEqual(self.check(1)["status"], "CACHED_FAILURE")
            self.loader.assert_called_once()
        finally:
            event.set()

    def test_switch_source_and_local_version(self):
        self.loader.return_value = dict(MANIFEST, version="0.3.15")
        self.assertEqual(self.check()["status"], "UP_TO_DATE")
        self.assertEqual(self.check(1, local="0.3.14")["status"], "AVAILABLE")
        self.loader.assert_called_once()
        self.assertEqual(self.check(2, local="0.3.14")["status"], "CACHED")
        self.loader.return_value = dict(MANIFEST, version="0.3.17")
        self.assertEqual(self.check(3, source=SOURCE + "?other")["remote"], "0.3.17")
        self.assertEqual(self.loader.call_count, 2)

    def test_disabled_no_io(self):
        with patch.dict(os.environ, {"TODO_VIDEO_EDITOR_AUTO_UPDATE": "0"}):
            self.assertEqual(self.check()["status"], "DISABLED")
        self.loader.assert_not_called()
        self.assertFalse(self.runtime.exists())

    def test_invalid_manifest_and_unwritable_cache(self):
        self.loader.return_value = {"version": "0.3.16\nwrong", "package": "fixture"}
        self.assertEqual(self.check()["status"], "FAILED")
        self.loader.assert_called_once()
        self.loader.reset_mock()
        bad = Path(self.temp.name) / "not-a-directory"
        bad.write_text("file")
        self.assertEqual(update_check.check_due(bad, SOURCE, "0.3.15", self.loader)["status"], "SKIPPED")
        self.loader.assert_not_called()

    def test_corrupt_state_recovers(self):
        self.runtime.mkdir()
        (self.runtime / "update-check.json").write_text("not-json")
        self.assertEqual(self.check()["status"], "AVAILABLE")

    def test_concurrent_calls_do_not_duplicate_network(self):
        entered, finish = threading.Event(), threading.Event()
        results = []
        def load():
            entered.set()
            finish.wait(2)
            return dict(MANIFEST)
        self.loader.side_effect = load
        worker = threading.Thread(target=lambda: results.append(self.check(timeout=3)))
        worker.start()
        try:
            self.assertTrue(entered.wait(2))
            self.assertEqual(self.check(1)["status"], "BUSY")
        finally:
            finish.set()
            worker.join(4)
        self.assertEqual(results[0]["status"], "AVAILABLE")
        self.assertEqual(self.check(2)["status"], "CACHED")
        self.loader.assert_called_once()

    def test_no_download_or_install_in_auto_mode(self):
        with patch.object(service, "RUNTIME_DIR", self.runtime), \
                patch.object(service, "load_update_manifest", return_value=(SOURCE, NEWER_MANIFEST)), \
                patch.object(service, "fetch_update_package", side_effect=AssertionError("download not allowed")), \
                patch.object(service, "install_skill_from", side_effect=AssertionError("install not allowed")), \
                patch.object(service, "cmd_update", side_effect=AssertionError("update not allowed")):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(service.auto_update_check(SOURCE), 0)
            self.assertIn(f"AUTO_UPDATE: AVAILABLE local={service.SKILL_VERSION} remote={NEXT_VERSION}",
                          stdout.getvalue())
            self.assertFalse((self.runtime / "update-staging").exists())

    def test_cli_startup_project_json_and_manual_check(self):
        directory = Path(self.temp.name)
        version_file = directory / "version.json"
        version_file.write_text(json.dumps(NEWER_MANIFEST), encoding="utf-8")
        projects = directory / "projects"
        projects.mkdir()
        env = dict(os.environ,
                   TODO_VIDEO_EDITOR_AUTO_UPDATE="1",
                   TODO_VIDEO_EDITOR_UPDATE_MANIFEST=str(version_file),
                   TODO_VIDEO_EDITOR_RUNTIME=str(self.runtime),
                   OPENFILM_PROJECTS=str(projects))
        result = cli("preview.py", "projects", "--all", "--json", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["projects"], [])
        self.assertIn("AUTO_UPDATE: AVAILABLE", result.stderr)
        self.assertTrue((self.runtime / "update-check.json").exists())
        result = cli("service.py", "update", "--auto", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("AUTO_UPDATE: CACHED", result.stdout)
        result = cli("preview.py", "projects", "--all", "--json", env=env)
        self.assertEqual(result.stderr, "")
        self.assertEqual(json.loads(result.stdout)["total"], 0)
        env["TODO_VIDEO_EDITOR_AUTO_UPDATE"] = "0"
        result = cli("service.py", "update", "--check", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("update: AVAILABLE", result.stdout)
        self.assertNotEqual(cli("service.py", "update", "--check", "--auto", env=env).returncode, 0)

    def test_local_guide_command_does_not_auto_check(self):
        # Missing local package causes a true local failure, not a network check.
        env = dict(os.environ, TODO_VIDEO_EDITOR_AUTO_UPDATE="1",
                   TODO_VIDEO_EDITOR_RUNTIME=str(self.runtime),
                   TODO_VIDEO_EDITOR_UPDATE_MANIFEST=SOURCE,
                   OPENFILM_PACKAGE_DIR=str(Path(self.temp.name) / "not-a-package"))
        result = cli("service.py", "skill", "film", env=env)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("AUTO_UPDATE", result.stderr)
        self.assertFalse(self.runtime.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
