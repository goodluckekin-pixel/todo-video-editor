"""Offline regression tests for expired-key recovery and refresh-first login."""
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "todo-video-editor" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import service  # noqa: E402


def http_error(code, body=b"{}"):
    return urllib.error.HTTPError("https://api.invalid", code, "error", {}, io.BytesIO(body))


class AuthRefreshTests(unittest.TestCase):
    def setUp(self):
        self.snap = {
            "platform_plain": True,
            "platform_sealed": False,
            "platform_expired": False,
            "signin_plain": True,
            "signin_sealed": False,
            "use": {},
        }
        self.out = io.StringIO()
        self.err = io.StringIO()
        self.ctx = [patch.object(sys, "stdout", self.out), patch.object(sys, "stderr", self.err)]
        for c in self.ctx:
            c.start()
        self.addCleanup(lambda: [c.stop() for c in reversed(self.ctx)])

    def test_check_platform_key_distinguishes_auth_failure_from_network(self):
        with patch.object(service, "platform_key", return_value="key"), \
                patch.object(service.urllib.request, "urlopen", side_effect=http_error(401)):
            self.assertEqual(service.check_platform_key(), (False, True, "HTTP 401"))
        with patch.object(service, "platform_key", return_value="key"), \
                patch.object(service.urllib.request, "urlopen", side_effect=TimeoutError("offline")):
            valid, auth_failed, detail = service.check_platform_key()
            self.assertFalse(valid)
            self.assertFalse(auth_failed)
            self.assertIn("offline", detail)

    def test_valid_key_returns_without_refresh_or_device_flow(self):
        with patch.object(service, "settings_snapshot", return_value=self.snap), \
                patch.object(service, "check_platform_key", return_value=(True, False, None)), \
                patch.object(service, "restore_key_from_refresh", side_effect=AssertionError("unexpected refresh")), \
                patch.object(service, "service_post", side_effect=AssertionError("unexpected device flow")):
            self.assertEqual(service.cmd_login(), 0)
        self.assertIn("already signed in", self.out.getvalue())

    def test_rejected_key_uses_refresh_token_and_skips_browser(self):
        with patch.object(service, "settings_snapshot", return_value=self.snap), \
                patch.object(service, "check_platform_key", return_value=(False, True, "HTTP 401")), \
                patch.object(service, "saved_refresh_token", return_value="refresh-1"), \
                patch.object(service, "restore_key_from_refresh", return_value="fresh-key") as restore, \
                patch.object(service, "service_post", side_effect=AssertionError("unexpected device flow")):
            self.assertEqual(service.cmd_login(), 0)
        restore.assert_called_once_with("refresh-1")
        self.assertIn("rejected by the service (HTTP 401)", self.out.getvalue())
        self.assertIn("no browser authorization needed", self.out.getvalue())

    def test_failed_refresh_falls_back_to_device_authorization(self):
        device = {"device_code": "dc", "verification_url": "https://verify.invalid", "interval": 1}
        with patch.object(service, "settings_snapshot", return_value=self.snap), \
                patch.object(service, "check_platform_key", return_value=(False, True, "HTTP 401")), \
                patch.object(service, "saved_refresh_token", return_value="refresh-1"), \
                patch.object(service, "restore_key_from_refresh", return_value=None), \
                patch.object(service, "service_post", side_effect=[
                    (200, {"data": device}),
                    (401, {"error": {"message": "expired device code"}}),
                ]) as post, \
                patch.object(service.time, "sleep"):
            self.assertEqual(service.cmd_login(open_browser=False), 1)
        self.assertEqual(post.call_args_list[0].args[0], service.AUTH_DEVICE_START)
        self.assertIn("falling back to a fresh device authorization", self.out.getvalue())

    def test_studio_get_refreshes_and_retries_on_401(self):
        body = json.dumps({"data": {"voices": [{"voiceId": "v1"}]}}).encode()
        with patch.object(service, "platform_key", return_value="old-key"), \
                patch.object(service, "saved_refresh_token", return_value="refresh-1"), \
                patch.object(service, "restore_key_from_refresh", return_value="fresh-key") as restore, \
                patch.object(service.urllib.request, "urlopen",
                             side_effect=[http_error(401, b'{"error":{"message":"bad key"}}'), io.BytesIO(body)]) as get:
            data, err = service.studio_get("/voices", timeout=5)
        self.assertIsNone(err)
        self.assertEqual(data, {"voices": [{"voiceId": "v1"}]})
        restore.assert_called_once_with("refresh-1")
        self.assertEqual(get.call_count, 2)
        self.assertIn("refreshing from the saved account credential", self.err.getvalue())

    def test_studio_get_does_not_refresh_on_server_error(self):
        with patch.object(service, "platform_key", return_value="key"), \
                patch.object(service, "restore_key_from_refresh", side_effect=AssertionError("unexpected refresh")), \
                patch.object(service.urllib.request, "urlopen", side_effect=http_error(500, b'{"error":{"message":"boom"}}')):
            data, err = service.studio_get("/voices", timeout=5)
        self.assertIsNone(data)
        self.assertEqual(err, "HTTP 500: boom")
        self.assertNotIn("refreshing", self.err.getvalue())

    def test_login_force_flag_reaches_cmd_login(self):
        with patch.object(service, "auto_update_check"), \
                patch.object(service, "cmd_login", return_value=0) as login, \
                patch.object(sys, "argv", ["service.py", "login", "--force", "--no-browser"]):
            self.assertEqual(service.main(), 0)
        login.assert_called_once_with(force=True, open_browser=False)

    def test_login_unknown_option_is_rejected(self):
        with patch.object(service, "auto_update_check"), \
                patch.object(service, "cmd_login", side_effect=AssertionError("unexpected login")), \
                patch.object(sys, "argv", ["service.py", "login", "--refresh"]):
            self.assertEqual(service.main(), 2)
        self.assertIn("unknown option", self.out.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
