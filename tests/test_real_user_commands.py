import unittest
import os
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

import sys
sys.path.insert(0, "/home/main/college/friday")

from main import app, parse_fast_path
from system_control import SystemController

class TestRealUserCommands(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        with open("config.json", "r") as f:
            config = json.load(f)
        self.token = config.get("auth_token", "")
        self.headers = {
            "Content-Type": "application/json",
            "X-Jarvis-Token": self.token
        }

    def test_parse_fast_path_application_commands(self):
        """Test that natural language app commands resolve deterministically in fast path."""
        test_cases = [
            ("open spotify", "spotify"),
            ("launch spotify", "spotify"),
            ("start spotify", "spotify"),
            ("open Spotify", "spotify"),
            ("open vs code", "code"),
            ("open vscode", "code"),
            ("launch visual studio code", "code"),
            ("open chrome", "browser"),
            ("launch chrome", "browser"),
            ("open browser", "browser"),
            ("open google chrome", "browser"),
            ("open files", "files"),
            ("open file manager", "files"),
            ("launch file manager", "files"),
            ("open terminal", "terminal"),
            ("open console", "terminal"),
            ("launch terminal", "terminal"),
            ("open settings", "settings"),
        ]

        for query, expected_app in test_cases:
            with self.subTest(query=query):
                res = parse_fast_path(query)
                self.assertIsNotNone(res, f"Query '{query}' failed to match fast path")
                self.assertEqual(res.get("app_to_launch"), expected_app, f"Query '{query}' resolved to '{res.get('app_to_launch')}', expected '{expected_app}'")

    def test_system_controller_alias_normalization(self):
        """Test that SystemController.normalize_app_name resolves various aliases."""
        self.assertEqual(SystemController.normalize_app_name("open Spotify"), "spotify")
        self.assertEqual(SystemController.normalize_app_name("launch VS Code"), "code")
        self.assertEqual(SystemController.normalize_app_name("start Chrome"), "browser")
        self.assertEqual(SystemController.normalize_app_name("open file manager"), "files")
        self.assertEqual(SystemController.normalize_app_name("bring up terminal"), "terminal")
        self.assertTrue(SystemController.is_app_allowed("spotify"))
        self.assertTrue(SystemController.is_app_allowed("vs code"))
        self.assertTrue(SystemController.is_app_allowed("google chrome"))
        self.assertTrue(SystemController.is_app_allowed("nautilus"))
        self.assertTrue(SystemController.is_app_allowed("ptyxis"))

    def test_api_command_execution_for_apps(self):
        """Test /api/command endpoint execution for each application command."""
        commands = [
            ("open Spotify", "spotify"),
            ("open VS Code", "code"),
            ("open Chrome", "browser"),
            ("open Files", "files"),
            ("open Terminal", "terminal"),
        ]

        for cmd, expected_app in commands:
            with self.subTest(command=cmd):
                with patch("system_control.SystemController.launch_app") as mock_launch:
                    mock_launch.return_value = {"success": True, "action": f"launched application: {expected_app}"}
                    
                    resp = self.client.post(
                        "/api/command",
                        headers=self.headers,
                        json={"query": cmd, "source": "test"}
                    )
                    self.assertEqual(resp.status_code, 200)
                    data = resp.json()
                    self.assertIn("response", data)
                    mock_launch.assert_called_once_with(expected_app)
                    
                    logs = data.get("logs", [])
                    self.assertTrue(any(expected_app in l.get("action", "") for l in logs))

if __name__ == "__main__":
    unittest.main()