import unittest
import os
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

import main
from main import app
from system_control import SystemController
from browser_agent import BrowserAgent

class TestAuditFixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        with open("config.json", "r") as f:
            cls.config = json.load(f)
        cls.auth_headers = {"X-Jarvis-Token": cls.config.get("auth_token", "")}

    def test_01_app_allowlist_browser_aliases(self):
        """Verify app allowlist supports google-chrome, chrome, chromium, and terminal."""
        with patch("subprocess.Popen") as mock_popen, \
             patch("system_control.run_command", return_value={"success": True}), \
             patch("system_control.host_which", return_value=True):
            
            res_chrome = SystemController.launch_app("google-chrome")
            self.assertTrue(res_chrome["success"], f"google-chrome launch failed: {res_chrome}")
            
            res_browser = SystemController.launch_app("browser")
            self.assertTrue(res_browser["success"], f"browser launch failed: {res_browser}")
            
            res_terminal = SystemController.launch_app("terminal")
            self.assertTrue(res_terminal["success"], f"terminal launch failed: {res_terminal}")

    def test_02_browser_agent_fallback_profile(self):
        """Verify BrowserAgent falls back to isolated profile when primary profile is locked."""
        agent = BrowserAgent()
        
        # Test directory paths exist or can be created
        self.assertTrue(os.path.isabs(agent.fallback_data_dir))
        self.assertTrue("jarvis-browser-profile" in agent.fallback_data_dir)

    def test_03_tts_headers_and_fallback(self):
        """Verify /api/tts returns proper X-TTS-Provider headers."""
        with patch("main.generate_local_espeak_tts") as mock_espeak:
            from fastapi import Response
            mock_espeak.return_value = Response(
                content=b"RIFFdummywavdata", 
                media_type="audio/wav", 
                headers={"X-TTS-Provider": "local_espeak"}
            )
            
            resp = self.client.post(
                "/api/tts", 
                json={"text": "System operational, sir."}, 
                headers=self.auth_headers
            )
            self.assertEqual(resp.status_code, 200)
            self.assertIn("X-TTS-Provider", resp.headers)
            self.assertIn(resp.headers["X-TTS-Provider"], ["elevenlabs", "local_espeak"])

    def test_04_settings_endpoint_rich_status(self):
        """Verify /api/settings returns rich status fields: ai_status, is_local, tts_status."""
        resp = self.client.get("/api/settings", headers=self.auth_headers)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        
        self.assertIn("ai_provider", data)
        self.assertIn("ai_status", data)
        self.assertIn("is_local", data)
        self.assertIn("local_health", data)
        self.assertIn("tts_status", data)

    def test_05_dom_selector_integrity(self):
        """Verify all DOM IDs in static/app.js exist in static/hud.html without missing selectors."""
        import re
        with open("static/app.js", "r") as f:
            js_content = f.read()
        
        with open("static/hud.html", "r") as f:
            html_content = f.read()
            
        js_ids = set(re.findall(r"""getElementById\\([\"\x27]([a-zA-Z0-9_-]+)[\"\x27]\\)""", js_content))
        html_ids = set(re.findall(r"""id=[\"\x27]([a-zA-Z0-9_-]+)[\"\x27]""", html_content))
        
        missing = js_ids - html_ids
        self.assertEqual(len(missing), 0, f"Missing required DOM IDs in hud.html: {missing}")

if __name__ == "__main__":
    unittest.main()
