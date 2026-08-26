import unittest
import os
import json
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

import main
from main import app, get_or_create_auth_token, load_config
from ai_agent import JarvisAction, query_jarvis
from browser_agent import BrowserAction
from ai_provider import (
    BaseAIProvider,
    LocalOllamaProvider,
    GeminiProvider,
    get_ai_provider,
    calculate_gemini_cost
)

class TestAIProviderMigration(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)
        self.auth_token = get_or_create_auth_token()
        self.headers = {"X-Jarvis-Token": self.auth_token}

    # 1. Interface & Factory Tests
    def test_01_provider_factory_defaults(self):
        """Verify default provider is LocalOllamaProvider with $0.00 cost."""
        provider = get_ai_provider(provider_type="local")
        self.assertIsInstance(provider, LocalOllamaProvider)
        self.assertEqual(provider.provider_name, "local")
        self.assertTrue(provider.is_local)
        
        info = provider.get_info()
        self.assertEqual(info["cost_per_query_usd"], 0.0)

    def test_02_gemini_provider_structure(self):
        """Verify GeminiProvider wraps cloud logic with correct pricing metadata."""
        provider = get_ai_provider(provider_type="gemini", config={"gemini_api_key": "test_key", "gemini_model": "gemini-2.5-flash"})
        self.assertIsInstance(provider, GeminiProvider)
        self.assertEqual(provider.provider_name, "gemini")
        self.assertFalse(provider.is_local)
        
        health = provider.health_check()
        self.assertEqual(health["status"], "configured")
        self.assertTrue(health["available"])

    def test_03_provider_switching_via_config(self):
        """Verify provider switching dynamically via configuration."""
        local_p = get_ai_provider(config={"ai_provider": "local", "local_model": "qwen3:1.7b"})
        self.assertEqual(local_p.provider_name, "local")
        self.assertEqual(local_p.model_name, "qwen3:1.7b")

        gemini_p = get_ai_provider(config={"ai_provider": "gemini", "gemini_api_key": "key", "gemini_model": "gemini-2.0-flash"})
        self.assertEqual(gemini_p.provider_name, "gemini")
        self.assertEqual(gemini_p.model_name, "gemini-2.0-flash")

    # 2. Local Ollama Provider Logic & Schemas
    def test_04_local_provider_generate_action_mock(self):
        """Verify LocalOllamaProvider returns validated JarvisAction with zero cost."""
        provider = LocalOllamaProvider(endpoint="http://127.0.0.1:11434", model="qwen3:1.7b")
        
        mock_response = {
            "message": {
                "role": "assistant",
                "content": json.dumps({
                    "response": "Adjusting system audio volume, sir.",
                    "volume_change": "+10%"
                }),
                "thinking": "User requested volume increase"
            },
            "prompt_eval_count": 85,
            "eval_count": 32
        }

        with patch.object(provider, "_call_ollama", return_value=mock_response):
            action = provider.generate_action("Volume up 10%")
            self.assertEqual(action["response"], "Adjusting system audio volume, sir.")
            self.assertEqual(action["volume_change"], "+10%")
            
            usage = action["_usage"]
            self.assertEqual(usage["provider"], "local")
            self.assertEqual(usage["prompt_tokens"], 85)
            self.assertEqual(usage["candidate_tokens"], 32)
            self.assertEqual(usage["estimated_cost_usd"], 0.0)
            self.assertTrue(usage["is_local"])

    def test_05_local_provider_browser_action_mock(self):
        """Verify LocalOllamaProvider produces valid BrowserAction via DOM-first reasoning."""
        provider = LocalOllamaProvider(endpoint="http://127.0.0.1:11434", model="qwen3:1.7b")
        
        mock_response = {
            "message": {
                "role": "assistant",
                "content": json.dumps({
                    "action_type": "type",
                    "target_id": "email_input_field",
                    "parameter": "tony@stark.com",
                    "explanation": "Typing user email into form field."
                })
            },
            "prompt_eval_count": 340,
            "eval_count": 45
        }

        with patch.object(provider, "_call_ollama", return_value=mock_response):
            action = provider.generate_browser_action(
                goal="Fill contact form",
                last_url="https://example.com/contact",
                elements=[{"id": "email_input_field", "tag": "input", "label": "Email"}],
                history=[]
            )
            self.assertEqual(action["action_type"], "type")
            self.assertEqual(action["target_id"], "email_input_field")
            self.assertEqual(action["parameter"], "tony@stark.com")
            
            usage = action["_usage"]
            self.assertEqual(usage["provider"], "local")
            self.assertEqual(usage["estimated_cost_usd"], 0.0)

    # 3. Graceful Failure & Offline Robustness
    def test_06_local_ollama_unavailable_handling(self):
        """Verify clean Butler error response when Ollama service is offline (no silent paid fallback)."""
        import urllib.error
        provider = LocalOllamaProvider(endpoint="http://127.0.0.1:99999", model="nonexistent")
        
        with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("Connection refused")):
            action = provider.generate_action("Open terminal")
            self.assertIn("Sir, I am unable to connect to my local intelligence core", action["response"])
            self.assertEqual(action["error"], "ollama_unreachable")
            self.assertEqual(action["_usage"]["estimated_cost_usd"], 0.0)

    def test_07_gemini_unconfigured_handling(self):
        """Verify clean guidance when Gemini is selected but no key is provided."""
        provider = GeminiProvider(api_key="")
        action = provider.generate_action("What is the speed of light?")
        self.assertIn("Sir, I require a Gemini API Key", action["response"])
        self.assertEqual(action["error"], "missing_api_key")

    # 4. Settings Endpoint Integration
    def test_08_settings_api_provider_toggle(self):
        """Verify GET and POST /api/settings handles AI Provider updates."""
        # Read settings
        resp = self.client.get("/api/settings", headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("ai_provider", data)
        self.assertIn("local_model", data)
        self.assertIn("local_endpoint", data)

        # Update settings to local
        update_resp = self.client.post("/api/settings", json={
            "ai_provider": "local",
            "local_model": "qwen3:1.7b",
            "local_endpoint": "http://127.0.0.1:11434"
        }, headers=self.headers)
        self.assertEqual(update_resp.status_code, 200)
        self.assertTrue(update_resp.json()["success"])

    # 5. Browser Automation & Status Telemetry Integration
    def test_09_browser_status_telemetry_fields(self):
        """Verify REST /api/browser/status includes provider, model, is_local, and cost."""
        resp = self.client.get("/api/browser/status", headers=self.headers)
        self.assertEqual(resp.status_code, 200)
        status = resp.json()
        self.assertIn("provider", status)
        self.assertIn("model", status)
        self.assertIn("is_local", status)
        self.assertIn("estimated_cost_usd", status)
        self.assertIn("prompt_tokens", status)
        self.assertIn("candidate_tokens", status)

    # 6. Live Ollama Health Check (if running locally)
    def test_10_live_ollama_health_check(self):
        """Verify live health_check against host Ollama instance."""
        provider = LocalOllamaProvider(endpoint="http://127.0.0.1:11434", model="qwen3:1.7b")
        health = provider.health_check()
        if health.get("available"):
            self.assertEqual(health["status"], "healthy")
            self.assertIn("qwen3:1.7b", health.get("available_models", []))

if __name__ == "__main__":
    unittest.main()
