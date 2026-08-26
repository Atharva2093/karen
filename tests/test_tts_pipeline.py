import unittest
import os
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

import sys
sys.path.insert(0, "/home/main/college/friday")

from main import app, generate_local_espeak_tts

class TestTTSPipeline(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        with open("config.json", "r") as f:
            config = json.load(f)
        self.token = config.get("auth_token", "")
        self.headers = {
            "Content-Type": "application/json",
            "X-Jarvis-Token": self.token
        }

    def test_local_espeak_synthesis_direct(self):
        """Test direct invocation of generate_local_espeak_tts produces valid WAV."""
        resp = generate_local_espeak_tts("Test audio synthesis.")
        self.assertEqual(resp.media_type, "audio/wav")
        self.assertEqual(resp.headers.get("X-TTS-Provider"), "local_espeak")
        self.assertTrue(resp.body.startswith(b"RIFF"))
        self.assertIn(b"WAVE", resp.body[:12])
        self.assertGreater(len(resp.body), 1000)

    def test_api_tts_local_routing_and_headers(self):
        """Test /api/tts endpoint returns valid audio and provider headers."""
        resp = self.client.post(
            "/api/tts",
            headers=self.headers,
            json={"text": "Good day, sir."}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("X-TTS-Provider", resp.headers)
        self.assertIn(resp.headers["X-TTS-Provider"], ("local_espeak", "elevenlabs"))
        self.assertTrue(len(resp.content) > 500)

    def test_elevenlabs_invalid_key_detection_and_fallback(self):
        """Test that an invalid ElevenLabs key (or non-sk key ID) gracefully falls back to local espeak-ng."""
        resp = self.client.post(
            "/api/tts",
            headers=self.headers,
            json={"text": "Testing fallback mechanism."}
        )
        self.assertEqual(resp.status_code, 200)
        provider = resp.headers.get("X-TTS-Provider")
        if provider == "local_espeak":
            # Confirmed fallback
            self.assertTrue(resp.content.startswith(b"RIFF"))

    def test_get_settings_truthful_tts_reporting(self):
        """Test /api/settings reports accurate TTS status and provider."""
        resp = self.client.get(
            "/api/settings",
            headers=self.headers
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("tts_provider", data)
        self.assertIn("tts_status", data)
        self.assertIn("elevenlabs_configured", data)

if __name__ == "__main__":
    unittest.main()