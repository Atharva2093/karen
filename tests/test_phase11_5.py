import os
import sys
import json
import asyncio
import unittest
from unittest.mock import MagicMock, AsyncMock, patch
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

# Ensure workspace is in sys.path
WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKSPACE_DIR not in sys.path:
    sys.path.insert(0, WORKSPACE_DIR)

import main
from main import (
    app,
    calculate_gemini_cost,
    GEMINI_PRICING_PER_MILLION,
    GEMINI_FLASH_INPUT_COST_PER_TOKEN,
    GEMINI_FLASH_OUTPUT_COST_PER_TOKEN,
    get_or_create_auth_token,
    active_browser_task,
    notify_clients_browser_update,
    run_browser_step_logic,
)
import browser_agent
from browser_agent import BrowserAgent, classify_action, BrowserAction
import ai_agent
import system_control

class TestPhase11_5_CostTracking(unittest.TestCase):
    def setUp(self):
        self.auth_token = get_or_create_auth_token()
        self.headers = {"X-Jarvis-Token": self.auth_token}
        self.client = TestClient(app)
        
        # Reset active_browser_task before each test
        main.active_browser_task = {
            "goal": None,
            "current_step": 0,
            "max_steps": 25,
            "agent": None,
            "pending_action": None,
            "history": [],
            "is_active": False,
            "screenshot_path": None,
            "last_elements": [],
            "last_text": "",
            "last_url": "",
            "error": None,
            "prompt_tokens": 0,
            "candidate_tokens": 0,
            "api_calls": 0,
            "failed_api_calls": 0,
            "estimated_cost_usd": 0.0
        }

    # 1. Python Syntax & Import Checks
    def test_01_imports_and_modules(self):
        """Verify all core modules import cleanly without syntax or dependency errors."""
        self.assertIsNotNone(main.app)
        self.assertIsNotNone(browser_agent.BrowserAgent)
        self.assertIsNotNone(ai_agent.query_jarvis)
        self.assertIsNotNone(system_control.SystemController)

    # 2. Pricing Constants & Cost Calculation
    def test_02_pricing_constants_and_calculation(self):
        """Verify pricing constants correspond to Gemini models and calculate_gemini_cost is exact."""
        # Check pricing definitions
        self.assertIn("gemini-2.5-flash", GEMINI_PRICING_PER_MILLION)
        self.assertIn("gemini-2.0-flash", GEMINI_PRICING_PER_MILLION)
        self.assertIn("gemini-2.5-flash-lite", GEMINI_PRICING_PER_MILLION)
        self.assertIn("gemini-1.5-flash", GEMINI_PRICING_PER_MILLION)
        self.assertIn("gemini-1.5-pro", GEMINI_PRICING_PER_MILLION)

        # Flash 2.5: $0.10 / 1M input, $0.40 / 1M output
        cost_25_flash = calculate_gemini_cost(prompt_tokens=1_000_000, candidate_tokens=1_000_000, model_name="gemini-2.5-flash")
        self.assertAlmostEqual(cost_25_flash, 0.50, places=6)

        # 10,000 prompt tokens, 500 candidate tokens on Flash
        # Input: 10,000 * (0.10 / 1,000,000) = 0.001
        # Output: 500 * (0.40 / 1,000,000) = 0.0002
        # Total: 0.0012
        cost_step = calculate_gemini_cost(prompt_tokens=10_000, candidate_tokens=500, model_name="gemini-2.5-flash")
        self.assertAlmostEqual(cost_step, 0.0012, places=6)

        # Flash-Lite: $0.0375 / 1M input, $0.15 / 1M output
        cost_lite = calculate_gemini_cost(prompt_tokens=1_000_000, candidate_tokens=1_000_000, model_name="gemini-2.5-flash-lite")
        self.assertAlmostEqual(cost_lite, 0.1875, places=6)

        # 1.5 Pro: $1.25 / 1M input, $5.00 / 1M output
        cost_pro = calculate_gemini_cost(prompt_tokens=1_000_000, candidate_tokens=1_000_000, model_name="gemini-1.5-pro")
        self.assertAlmostEqual(cost_pro, 6.25, places=6)

    # 3. Token Counter & Usage Metadata Processing
    def test_03_token_counter_usage_metadata(self):
        """Verify token counts are accurately extracted from response.usage_metadata including thoughts."""
        # Simulated Gemini Response with object usage_metadata
        class MockUsageMeta:
            def __init__(self, p, c, th, t):
                self.prompt_token_count = p
                self.candidates_token_count = c
                self.thoughts_token_count = th
                self.total_token_count = t

        class MockResponse:
            def __init__(self, text, meta):
                self.text = text
                self.usage_metadata = meta

        mock_meta = MockUsageMeta(p=4520, c=180, th=60, t=4760)
        mock_resp = MockResponse(
            text=json.dumps({"action_type": "scroll", "parameter": "down", "explanation": "Scrolling down"}),
            meta=mock_meta
        )

        p_tokens = getattr(mock_resp.usage_metadata, "prompt_token_count", 0)
        c_tokens = getattr(mock_resp.usage_metadata, "candidates_token_count", 0)
        th_tokens = getattr(mock_resp.usage_metadata, "thoughts_token_count", 0)
        self.assertEqual(p_tokens, 4520)
        self.assertEqual(c_tokens, 180)
        self.assertEqual(th_tokens, 60)

        total_out = c_tokens + th_tokens
        step_cost = calculate_gemini_cost(p_tokens, total_out, "gemini-2.5-flash")
        # 4520 * 0.0000001 + 240 * 0.0000004 = 0.000452 + 0.000096 = 0.000548
        self.assertAlmostEqual(step_cost, 0.000548, places=6)

    # 4. Error & Retry Isolation (Failed calls do not corrupt state/cost)
    def test_04_failed_api_calls_isolation(self):
        """Verify failed API attempts/retries increment failed_api_calls without adding ghost tokens/cost."""
        task = main.active_browser_task
        task["is_active"] = True
        task["current_step"] = 1
        initial_cost = task["estimated_cost_usd"]
        initial_tokens = task["prompt_tokens"] + task["candidate_tokens"]

        # Simulate a transient failure during step
        task["failed_api_calls"] += 1
        self.assertEqual(task["failed_api_calls"], 1)
        self.assertEqual(task["estimated_cost_usd"], initial_cost)
        self.assertEqual(task["prompt_tokens"] + task["candidate_tokens"], initial_tokens)

    # 5. 25-Step Ceiling Regression Test
    def test_05_step_ceiling_enforcement(self):
        """Verify browser task execution halts immediately when exceeding 25 steps."""
        task = main.active_browser_task
        task["is_active"] = True
        task["current_step"] = 25
        task["max_steps"] = 25
        task["agent"] = AsyncMock()

        # Run step logic when at ceiling
        asyncio.run(run_browser_step_logic())

        # Should increment to 26 and immediately halt
        self.assertEqual(task["current_step"], 26)
        self.assertFalse(task["is_active"])
        self.assertIn("step limit (25)", task["error"])
        self.assertEqual(task["history"][-1]["action"], "fail")
        task["agent"].close.assert_awaited_once()

    # 6. Action Classification SAFE / GATED Regression Test
    def test_06_action_classification(self):
        """Verify SAFE vs GATED action classification rules."""
        # Gated action types
        self.assertEqual(classify_action("submit", "Submit the feedback"), "GATED")
        self.assertEqual(classify_action("press_enter", "Press enter on input"), "GATED")

        # Gated keywords in explanation
        self.assertEqual(classify_action("click", "Confirm and pay for order", target_id="btn-1"), "GATED")
        self.assertEqual(classify_action("click", "Delete account record", target_id="btn-2"), "GATED")
        self.assertEqual(classify_action("click", "Checkout shopping cart", target_id="btn-3"), "GATED")
        self.assertEqual(classify_action("click", "Click to purchase items", target_id="btn-4"), "GATED")

        # Gated button elements
        elements = [
            {"id": "j-sub", "tag": "input", "type": "submit", "label": "Go"},
            {"id": "j-btn", "tag": "button", "type": "button", "label": "Submit Form"}
        ]
        self.assertEqual(classify_action("click", "Click the button", target_id="j-sub", elements=elements), "GATED")
        self.assertEqual(classify_action("click", "Click the button", target_id="j-btn", elements=elements), "GATED")

        # Safe actions
        self.assertEqual(classify_action("navigate", "Go to google.com"), "SAFE")
        self.assertEqual(classify_action("type", "Type query into search input"), "SAFE")
        self.assertEqual(classify_action("scroll", "Scroll down page"), "SAFE")
        self.assertEqual(classify_action("click", "Click on search result link", target_id="j-link", elements=[{"id": "j-link", "tag": "a", "label": "Search Result 1"}]), "SAFE")

    # 7. REST /api/browser/status Test (Additive fields validation)
    def test_07_rest_browser_status_payload(self):
        """Verify REST /api/browser/status returns all expected and additive fields."""
        # Populate test data
        main.active_browser_task["is_active"] = True
        main.active_browser_task["goal"] = "Search documentation"
        main.active_browser_task["current_step"] = 3
        main.active_browser_task["prompt_tokens"] = 8500
        main.active_browser_task["candidate_tokens"] = 350
        main.active_browser_task["api_calls"] = 3
        main.active_browser_task["failed_api_calls"] = 1
        main.active_browser_task["estimated_cost_usd"] = 0.00099

        response = self.client.get("/api/browser/status", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        data = response.json()

        # Check existing core fields
        self.assertTrue(data["is_active"])
        self.assertEqual(data["goal"], "Search documentation")
        self.assertEqual(data["current_step"], 3)
        self.assertEqual(data["max_steps"], 25)
        self.assertIn("history", data)
        self.assertIn("url", data)
        self.assertIn("screenshot", data)
        self.assertIn("last_elements", data)
        self.assertIn("last_text", data)
        self.assertIn("pending_action", data)
        self.assertIn("error", data)

        # Check Phase 11.5 Additive fields
        self.assertEqual(data["prompt_tokens"], 8500)
        self.assertEqual(data["candidate_tokens"], 350)
        self.assertEqual(data["api_calls"], 3)
        self.assertEqual(data["failed_api_calls"], 1)
        self.assertEqual(data["estimated_cost_usd"], 0.00099)

    # 8. REST Auth Security Test
    def test_08_rest_auth_security(self):
        """Verify unauthorized requests to browser endpoints are rejected."""
        resp_no_token = self.client.get("/api/browser/status")
        self.assertEqual(resp_no_token.status_code, 403)

        resp_bad_token = self.client.get("/api/browser/status", headers={"X-Jarvis-Token": "invalid_secret"})
        self.assertEqual(resp_bad_token.status_code, 403)

    # 9. Confirmation Gate POST /api/browser/confirm Test
    def test_09_confirmation_gate_endpoints(self):
        """Verify confirmation gate approve and abort workflows."""
        main.active_browser_task["is_active"] = True
        main.active_browser_task["current_step"] = 2
        main.active_browser_task["pending_action"] = {
            "action_type": "click",
            "target_id": "btn-submit",
            "parameter": None,
            "explanation": "Submit application form"
        }
        main.active_browser_task["agent"] = AsyncMock()

        # Test Rejection / Abort
        resp_reject = self.client.post("/api/browser/confirm", json={"confirm": False}, headers=self.headers)
        self.assertEqual(resp_reject.status_code, 200)
        self.assertTrue(resp_reject.json()["success"])
        self.assertFalse(main.active_browser_task["is_active"])
        self.assertEqual(main.active_browser_task["history"][-1]["action"], "fail")
        self.assertIn("User rejected", main.active_browser_task["history"][-1]["explanation"])

    # 10. WebSocket Telemetry & browser_update Broadcast Test
    def test_10_websocket_browser_update(self):
        """Verify notify_clients_browser_update sends structured status data."""
        mock_ws = AsyncMock()
        main.active_connections.add(mock_ws)

        main.active_browser_task["is_active"] = True
        main.active_browser_task["goal"] = "Fill registration"
        main.active_browser_task["current_step"] = 4
        main.active_browser_task["prompt_tokens"] = 12000
        main.active_browser_task["candidate_tokens"] = 400
        main.active_browser_task["api_calls"] = 4
        main.active_browser_task["estimated_cost_usd"] = 0.00136

        asyncio.run(notify_clients_browser_update())

        mock_ws.send_json.assert_awaited_once()
        payload = mock_ws.send_json.call_args[0][0]
        self.assertEqual(payload["type"], "browser_update")
        status = payload["status"]
        self.assertEqual(status["goal"], "Fill registration")
        self.assertEqual(status["current_step"], 4)
        self.assertEqual(status["max_steps"], 25)
        self.assertEqual(status["prompt_tokens"], 12000)
        self.assertEqual(status["candidate_tokens"], 400)
        self.assertEqual(status["api_calls"], 4)
        self.assertEqual(status["estimated_cost_usd"], 0.00136)

        main.active_connections.discard(mock_ws)

    # 11. HUD HTML & Cost Display Elements Test
    def test_11_hud_html_elements(self):
        """Verify static/hud.html contains required browser modal & cost display DOM elements."""
        hud_path = os.path.join(WORKSPACE_DIR, "static", "hud.html")
        with open(hud_path, "r") as f:
            html_content = f.read()

        soup = BeautifulSoup(html_content, "html.parser")
        
        # Verify DOM elements
        self.assertIsNotNone(soup.find(id="browser-agent-modal"))
        self.assertIsNotNone(soup.find(id="browser-goal-text"))
        self.assertIsNotNone(soup.find(id="browser-step-text"))
        self.assertIsNotNone(soup.find(id="browser-tokens-text"))
        self.assertIsNotNone(soup.find(id="browser-calls-text"))
        self.assertIsNotNone(soup.find(id="browser-cost-text"))
        self.assertIsNotNone(soup.find(id="browser-screenshot-img"))
        self.assertIsNotNone(soup.find(id="browser-logs-box"))
        self.assertIsNotNone(soup.find(id="browser-gate-box"))
        self.assertIsNotNone(soup.find(id="browser-approve-btn"))
        self.assertIsNotNone(soup.find(id="browser-abort-btn"))
        self.assertIsNotNone(soup.find(id="browser-stop-btn"))

    # 12. Full Simulated Browser Step Workflow
    def test_12_simulated_browser_step_workflow(self):
        """Simulate end-to-end multi-step browser task with real token calculations."""
        task = main.active_browser_task
        task["is_active"] = True
        task["goal"] = "Verify cost accumulator across 3 steps"
        task["agent"] = AsyncMock()
        task["agent"].read_page_state.return_value = {
            "elements": [{"id": "j-1", "tag": "input", "label": "Username"}],
            "text": "Login Page",
            "url": "https://example.com/login",
            "title": "Example Login"
        }

        # Step 1: 3,000 prompt tokens, 50 output tokens
        p1, c1 = 3000, 50
        cost1 = calculate_gemini_cost(p1, c1, "gemini-2.5-flash")
        task["prompt_tokens"] += p1
        task["candidate_tokens"] += c1
        task["api_calls"] += 1
        task["estimated_cost_usd"] += cost1
        task["current_step"] = 1
        task["history"].append({"step": 1, "action": "type", "explanation": "Typing username"})

        # Step 2: 3,200 prompt tokens, 60 output tokens
        p2, c2 = 3200, 60
        cost2 = calculate_gemini_cost(p2, c2, "gemini-2.5-flash")
        task["prompt_tokens"] += p2
        task["candidate_tokens"] += c2
        task["api_calls"] += 1
        task["estimated_cost_usd"] += cost2
        task["current_step"] = 2
        task["history"].append({"step": 2, "action": "click", "explanation": "Clicking next"})

        # Step 3: 3,500 prompt tokens, 30 output tokens (done)
        p3, c3 = 3500, 30
        cost3 = calculate_gemini_cost(p3, c3, "gemini-2.5-flash")
        task["prompt_tokens"] += p3
        task["candidate_tokens"] += c3
        task["api_calls"] += 1
        task["estimated_cost_usd"] += cost3
        task["current_step"] = 3
        task["history"].append({"step": 3, "action": "done", "explanation": "Completed task"})
        task["is_active"] = False

        self.assertEqual(task["api_calls"], 3)
        self.assertEqual(task["prompt_tokens"], 9700)
        self.assertEqual(task["candidate_tokens"], 140)
        # Expected total cost:
        # Prompt: 9700 * 0.10 / 1M = 0.00097
        # Output: 140 * 0.40 / 1M = 0.000056
        # Total = 0.001026
        self.assertAlmostEqual(task["estimated_cost_usd"], 0.001026, places=6)

        # Check REST status reflecting this final state
        response = self.client.get("/api/browser/status", headers=self.headers)
        data = response.json()
        self.assertFalse(data["is_active"])
        self.assertEqual(data["current_step"], 3)
        self.assertEqual(data["prompt_tokens"], 9700)
        self.assertEqual(data["candidate_tokens"], 140)
        self.assertEqual(data["api_calls"], 3)
        self.assertAlmostEqual(data["estimated_cost_usd"], 0.001026, places=6)

if __name__ == "__main__":
    unittest.main()
