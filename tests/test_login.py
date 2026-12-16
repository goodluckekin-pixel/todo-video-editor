"""Offline regression tests for device login and Studio runtime selection."""
import importlib
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/todo-video-editor/scripts"))
import preview
import service


class LoginTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.settings = self.home / "providers.json"
        self.start_patch(patch.object(service, "SETTINGS_FILE", self.settings))
        self.start_patch(patch.object(service.time, "sleep"))
        self.browser = self.start_patch(patch.object(service.webbrowser, "open", return_value=True))
        self.post = self.start_patch(patch.object(service, "service_post"))
        self.exchange = self.start_patch(patch.object(service, "service_post_bearer"))
        self.page = "https://www.chutuhao.com/ai/todo/activate?code=example"
        self.device = {"device_code": "device-example", "verification_url": self.page}
        self.post.side_effect = [
            (201, {"data": self.device}),
            (428, {}),
            (200, {"data": {"access_token": "access-example", "refresh_token": "refresh-example"}}),
        ]
        self.exchange.return_value = (201, {"data": {"key": "studio-example"}})
        self.output = io.StringIO()
        capture = redirect_stdout(self.output)
        capture.__enter__()
        self.addCleanup(capture.__exit__, None, None, None)

    def start_patch(self, p):
        self.addCleanup(p.stop)
        return p.start()

    def test_created_saves_session_and_skips_repeat_login(self):
        self.assertEqual(service.cmd_login(), 0)
        self.browser.assert_called_once_with(self.page)
        self.assertEqual([c.args[0] for c in self.post.call_args_list],
                         [service.AUTH_DEVICE_START, service.AUTH_DEVICE_TOKEN, service.AUTH_DEVICE_TOKEN])
        self.exchange.assert_called_once_with(service.AUTH_STUDIO_KEY, "access-example", timeout=15)
        data = json.loads(self.settings.read_text())
        self.assertEqual(data["keys"], {"platform": "studio-example", "openfilm": "refresh-example"})
        self.assertEqual(data["platformKeyAccount"], service.account_id("refresh-example"))
        if os.name == "posix":
            self.assertEqual(self.settings.stat().st_mode & 0o077, 0)
        self.assertEqual(service.cmd_login(), 0)
        self.assertEqual(self.post.call_count, 3)
        for secret in ("access-example", "refresh-example", "studio-example", self.page):
            self.assertNotIn(secret, self.output.getvalue())

    def test_ok_and_manual_browser(self):
        self.exchange.return_value = (200, {"data": {"key": "studio-example"}})
        self.assertEqual(service.cmd_login(open_browser=False), 0)
        self.browser.assert_not_called()
        self.assertIn(self.page, self.output.getvalue())

    def test_failed_exchange_preserves_existing_session(self):
        original = '{"keys":{"platform":"existing"},"expiredPlatformAccount":"old"}'
        self.settings.write_text(original)
        self.exchange.return_value = (403, {"data": {"key": "studio-example"}})
        self.assertEqual(service.cmd_login(), 1)
        self.assertEqual(self.settings.read_text(), original)
        self.assertNotIn("studio-example", self.output.getvalue())

    def test_invalid_settings_are_not_replaced(self):
        self.settings.write_text("{")
        self.assertEqual(service.cmd_login(), 1)
        self.assertEqual(self.settings.read_text(), "{")

    def test_rejects_unrelated_approval_site(self):
        self.device["verification_url"] = "https://chutuhao.com.example.org/activate"
        self.assertEqual(service.cmd_login(), 1)
        self.browser.assert_not_called()
        self.exchange.assert_not_called()


class RuntimeTests(unittest.TestCase):
    def test_bundled_runtime_and_preview_share_an_isolated_session(self):
        with tempfile.TemporaryDirectory() as home:
            root = Path(home).resolve()
            package = root / "app.asar.unpacked/node_modules/openfilm"
            cli = package / "bin/openfilm.mjs"
            node = root / "runtime/node" / service.NODE_NAME
            for f in (node, cli, package / "plugins/platform/platform.mjs"):
                f.parent.mkdir(parents=True)
                f.touch()
            env = {"TODO_VIDEO_EDITOR_RESOURCES": str(root), "OPENFILM_HOME": str(root),
                   "OPENFILM_PLATFORM_URL": "https://example.org"}
            with patch.dict(os.environ, env, clear=True):
                self.addCleanup(importlib.reload, service)
                importlib.reload(service)
                self.assertEqual(service.SETTINGS_FILE, root / "todo-video-editor/providers.json")
                self.assertEqual(service.RUN_FILE.parent, service.SETTINGS_FILE.parent)
                with patch.object(service.subprocess, "run") as run:
                    preview.run(["open"])
                self.assertEqual(run.call_args.args[0], [str(node), str(cli), "open"])
                child = run.call_args.kwargs["env"]
                self.assertEqual(child["OPENFILM_HOME"], str(service.SETTINGS_FILE.parent))
                self.assertEqual(child["OPENFILM_SHARED_HOME"], str(root))
                self.assertEqual(child["TODO_PRODUCT_STUDIO_API_URL"], service.SERVICE_API)
                self.assertNotIn("OPENFILM_PLATFORM_URL", child)

    def test_explicit_cli_skips_auto_detection(self):
        with patch.dict(os.environ, {"OPENFILM_BIN": "custom"}, clear=True):
            self.assertIsNone(service.todo_resources())
