"""Regression tests for defects found during the full-project audit."""
import os
import re
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from browser_agent import is_web_url
from system_control import SystemController

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts)) as f:
        return f.read()


class Portability(unittest.TestCase):
    def test_no_machine_specific_paths(self):
        for name in ("main.py", "system_control.py", "trigger_voice.sh", "jarvis.service"):
            self.assertNotIn("/home/main/college", read(name), name)


class FastPath(unittest.TestCase):
    def test_words_containing_on_do_not_enable_radios(self):
        self.assertEqual(main.parse_fast_path("disable wifi connection")["wifi_status"], "off")
        self.assertIsNone(main.parse_fast_path("how is my wifi connection"))
        self.assertIsNone(main.parse_fast_path("is my bluetooth headphone connected"))

    def test_plain_toggles_still_work(self):
        self.assertEqual(main.parse_fast_path("turn on wifi")["wifi_status"], "on")
        self.assertEqual(main.parse_fast_path("turn bluetooth off")["bluetooth_status"], "off")


class Security(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app, base_url="http://127.0.0.1:8002")
        self.headers = {"X-Karen-Token": main.get_or_create_auth_token()}

    def test_foreign_host_header_is_rejected(self):
        # DNS rebinding: a remote page must not be able to read the injected token
        res = self.client.get("/", headers={"Host": "evil.example"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_approve_rejects_commands_that_are_not_installed_apps(self):
        with patch.object(SystemController, "discover_apps", return_value=[{"name": "Gedit", "exec": "gedit"}]):
            res = self.client.post("/api/apps/approve", headers=self.headers,
                                   json={"name": "Gedit", "exec": "sh -c 'rm -rf ~'"})
        self.assertFalse(res.json()["success"])

    def test_browser_agent_only_opens_web_urls(self):
        self.assertTrue(is_web_url("https://example.com/a"))
        for url in ("file:///etc/passwd", "javascript:alert(1)", "chrome://settings", "", None):
            self.assertFalse(is_web_url(url), url)

    def test_browser_screenshots_are_not_publicly_served(self):
        self.assertFalse(main.SCREENSHOTS_DIR.startswith(os.path.join(ROOT, "static")))


class Toggles(unittest.TestCase):
    def test_toggle_flips_current_wifi_state(self):
        with patch("system_control.host_which", return_value=True), \
             patch("system_control.run_command", return_value={"success": True, "stdout": "", "stderr": ""}) as run, \
             patch.object(SystemController, "get_wifi_info", return_value={"status": "enabled"}):
            self.assertTrue(SystemController.set_wifi_status("toggle")["success"])
        run.assert_called_with(["nmcli", "radio", "wifi", "off"])


class HudWiring(unittest.TestCase):
    """The script must drive the elements the user can actually see."""

    def test_no_hidden_compatibility_block(self):
        self.assertNotIn("Backward-Compatibility Bridge", read("static", "hud.html"))

    def test_every_id_used_by_script_exists(self):
        html, js = read("static", "hud.html"), read("static", "app.js")
        for element_id in re.findall(r"getElementById\('([^']+)'\)", js):
            self.assertIn(f'id="{element_id}"', html, element_id)

    def test_safety_gate_is_wired(self):
        js = read("static", "app.js")
        for element_id in ("browser-confirm-gate", "browser-gate-approve-btn",
                           "browser-gate-abort-btn", "browser-action-logs"):
            self.assertIn(element_id, js)
