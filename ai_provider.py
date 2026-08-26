import os
import json
import urllib.request
import urllib.error
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any

from ai_agent import KarenAction, JarvisAction, SYSTEM_INSTRUCTION
from browser_agent import BrowserAction

# Pricing Table for Cloud Providers (USD per 1M tokens)
GEMINI_PRICING_PER_MILLION = {
    "gemini-2.5-flash": {"input": 0.10, "output": 0.40},
    "gemini-2.0-flash": {"input": 0.10, "output": 0.40},
    "gemini-2.5-flash-lite": {"input": 0.0375, "output": 0.15},
    "gemini-1.5-flash-8b": {"input": 0.0375, "output": 0.15},
    "gemini-1.5-flash": {"input": 0.075, "output": 0.30},
    "gemini-1.5-pro": {"input": 1.25, "output": 5.00},
}

def calculate_gemini_cost(prompt_tokens: int, candidate_tokens: int, model_name: str = "gemini-2.5-flash") -> float:
    """Calculate the estimated USD cost for a Gemini API invocation based on token counts."""
    pricing = GEMINI_PRICING_PER_MILLION.get(
        model_name,
        {"input": 0.10, "output": 0.40}
    )
    input_cost = (prompt_tokens * pricing["input"]) / 1_000_000
    output_cost = (candidate_tokens * pricing["output"]) / 1_000_000
    return input_cost + output_cost


class BaseAIProvider(ABC):
    """Abstract Base Class for KAREN AI Providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        pass

    @property
    @abstractmethod
    def model_name(self) -> str:
        pass

    @property
    @abstractmethod
    def is_local(self) -> bool:
        pass

    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """Verify the health and reachability of the provider core."""
        pass

    @abstractmethod
    def generate_action(
        self,
        user_input: str,
        system_stats: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """Generate structured system actions from user natural language query."""
        pass

    @abstractmethod
    def generate_browser_action(
        self,
        goal: str,
        last_url: str,
        elements: List[Dict[str, Any]],
        history: List[Dict[str, Any]],
        page_title: Optional[str] = None,
        personal_profile: Optional[Dict[str, Any]] = None,
        screenshot_b64: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate next BrowserAction decision for web task automation."""
        pass

    def get_info(self) -> Dict[str, Any]:
        return {
            "provider": self.provider_name,
            "model": self.model_name,
            "is_local": self.is_local,
            "cost_per_query_usd": 0.0 if self.is_local else "variable"
        }


class LocalOllamaProvider(BaseAIProvider):
    """
    Local AI Provider running via Ollama.
    Incurs $0.00 mandatory cloud/API cost and runs 100% offline.
    """

    def __init__(
        self,
        endpoint: str = "http://127.0.0.1:11434",
        model: str = "qwen3:1.7b",
        timeout: float = 45.0
    ):
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self.timeout = timeout

    @property
    def provider_name(self) -> str:
        return "local"

    @property
    def model_name(self) -> str:
        return self.model

    @property
    def is_local(self) -> bool:
        return True

    def health_check(self) -> Dict[str, Any]:
        """Check if local Ollama daemon is reachable and report installed models."""
        try:
            req = urllib.request.Request(f"{self.endpoint}/api/tags", headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name") for m in data.get("models", [])]
                model_present = any(self.model in m or m.startswith(self.model) for m in models)
                return {
                    "status": "healthy" if model_present else "model_missing",
                    "available": True,
                    "provider": "local",
                    "model": self.model,
                    "endpoint": self.endpoint,
                    "available_models": models,
                    "model_present": model_present
                }
        except urllib.error.URLError as e:
            return {
                "status": "unhealthy",
                "available": False,
                "provider": "local",
                "model": self.model,
                "endpoint": self.endpoint,
                "error": f"Ollama is not reachable at {self.endpoint}: {str(e.reason)}"
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "available": False,
                "provider": "local",
                "model": self.model,
                "endpoint": self.endpoint,
                "error": str(e)
            }

    def _call_ollama(self, messages: List[Dict[str, str]], schema: Optional[Dict[str, Any]] = None, num_predict: int = 800) -> Dict[str, Any]:
        """Internal helper to query Ollama chat endpoint with schema constraint."""
        payload = {
            "model": self.model,
            "messages": messages,
            "format": "json",
            "options": {
                "temperature": 0.2,
                "num_predict": num_predict
            },
            "stream": False
        }
        
        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.endpoint}/api/chat",
            data=data_bytes,
            headers={"Content-Type": "application/json"}
        )

        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def generate_action(
        self,
        user_input: str,
        system_stats: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """Generate structured system actions using local Ollama model."""
        messages = [
            {
                "role": "system",
                "content": f"{SYSTEM_INSTRUCTION}\n\nIMPORTANT: You must output ONLY valid JSON adhering strictly to the KarenAction schema."
            }
        ]

        if history:
            for msg in history:
                role = "user" if msg.get("role") == "user" else "assistant"
                messages.append({"role": role, "content": msg.get("text", "")})

        stats_str = f"\n\n[Current System Stats]:\n{json.dumps(system_stats, indent=2)}" if system_stats else ""
        messages.append({
            "role": "user",
            "content": f"User request: \"{user_input}\"{stats_str}"
        })

        try:
            raw_response = self._call_ollama(messages)
            msg = raw_response.get("message", {})
            content = msg.get("content", "").strip()
            
            p_tokens = int(raw_response.get("prompt_eval_count") or 0)
            c_tokens = int(raw_response.get("eval_count") or 0)
            th_tokens = len(msg.get("thinking", "").split()) if msg.get("thinking") else 0
            
            usage = {
                "provider": "local",
                "model": self.model,
                "prompt_tokens": p_tokens,
                "candidate_tokens": c_tokens,
                "thoughts_tokens": th_tokens,
                "total_tokens": p_tokens + c_tokens,
                "estimated_cost_usd": 0.0,
                "is_local": True
            }

            if not content:
                # If content was empty due to thinking tokens, attempt 1 fast retry
                retry_messages = messages + [{"role": "assistant", "content": "{\"response\": \"Sir, executing your command.\""}]
                raw_response = self._call_ollama(retry_messages, num_predict=400)
                content = raw_response.get("message", {}).get("content", "").strip()

            action = KarenAction.model_validate_json(content)
            result = action.model_dump()
            result["_usage"] = usage
            return result

        except urllib.error.URLError as e:
            return {
                "response": f"Sir, I am unable to connect to my local intelligence core at {self.endpoint}. Please ensure Ollama is running (`ollama serve`).",
                "explanation": f"Local Ollama connection failed: {str(e.reason)}",
                "system_actions": [],
                "error": "ollama_unreachable",
                "_usage": {
                    "provider": "local",
                    "model": self.model,
                    "prompt_tokens": 0,
                    "candidate_tokens": 0,
                    "thoughts_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                    "is_local": True,
                    "failed": True
                }
            }
        except Exception as e:
            # Fallback cleanly on JSON validation error
            return {
                "response": "Sir, I understood your instruction, but encountered a formatting issue with my local language core.",
                "explanation": f"Local generation error: {str(e)}",
                "system_actions": [],
                "error": "local_inference_error",
                "_usage": {
                    "provider": "local",
                    "model": self.model,
                    "prompt_tokens": 0,
                    "candidate_tokens": 0,
                    "thoughts_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                    "is_local": True,
                    "failed": True
                }
            }

    def generate_browser_action(
        self,
        goal: str,
        last_url: str,
        elements: List[Dict[str, Any]],
        history: List[Dict[str, Any]],
        page_title: Optional[str] = None,
        personal_profile: Optional[Dict[str, Any]] = None,
        screenshot_b64: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate next BrowserAction using DOM-First Local Reasoning (0 cloud cost)."""
        prompt = f"""You are KAREN, a digital assistant driving a browser.
Your current goal is: "{goal}"

Personal Profile Data available for autofilling (DO NOT use any other information for autofilling):
{json.dumps(personal_profile or {}, indent=2)}

Current Page URL: {last_url}
Current Page Title: {page_title or 'Unknown'}

Interactive Elements on Page (use the target_id to refer to these elements):
{json.dumps(elements, indent=2)}

Action History:
{json.dumps(history, indent=2)}

Output the single next BrowserAction in strict JSON format:
{{
  "action_type": "navigate" | "click" | "type" | "press_enter" | "scroll" | "done" | "fail",
  "target_id": "element_id or null",
  "parameter": "text or url or null",
  "explanation": "short explanation"
}}"""

        messages = [
            {
                "role": "system",
                "content": "You are a browser automation agent. Analyze the goal and page state to output the single next BrowserAction in valid JSON."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]

        try:
            raw_response = self._call_ollama(messages)
            msg = raw_response.get("message", {})
            content = msg.get("content", "").strip()

            p_tokens = int(raw_response.get("prompt_eval_count") or 0)
            c_tokens = int(raw_response.get("eval_count") or 0)
            th_tokens = len(msg.get("thinking", "").split()) if msg.get("thinking") else 0

            usage = {
                "provider": "local",
                "model": self.model,
                "prompt_tokens": p_tokens,
                "candidate_tokens": c_tokens,
                "thoughts_tokens": th_tokens,
                "total_tokens": p_tokens + c_tokens,
                "estimated_cost_usd": 0.0,
                "is_local": True
            }

            action = BrowserAction.model_validate_json(content)
            result = action.model_dump()
            result["_usage"] = usage
            return result

        except Exception as e:
            return {
                "action_type": "fail",
                "target_id": None,
                "parameter": None,
                "explanation": f"Local browser decision error: {str(e)}",
                "_usage": {
                    "provider": "local",
                    "model": self.model,
                    "prompt_tokens": 0,
                    "candidate_tokens": 0,
                    "thoughts_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                    "is_local": True,
                    "failed": True
                }
            }


class GeminiProvider(BaseAIProvider):
    """
    Optional Cloud AI Provider using Google Gemini GenAI SDK.
    Incurs official cloud API cost when selected.
    """

    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-2.5-flash"):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        self.model = model

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self.model

    @property
    def is_local(self) -> bool:
        return False

    def health_check(self) -> Dict[str, Any]:
        """Check if Gemini API key is configured."""
        if not self.api_key:
            return {
                "status": "unconfigured",
                "available": False,
                "provider": "gemini",
                "model": self.model,
                "error": "No Gemini API key configured."
            }
        return {
            "status": "configured",
            "available": True,
            "provider": "gemini",
            "model": self.model
        }

    def generate_action(
        self,
        user_input: str,
        system_stats: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """Generate structured actions using Gemini Cloud SDK."""
        if not self.api_key:
            return {
                "response": "Sir, I require a Gemini API Key to use the cloud language core. Please set it in Settings or switch to the Local AI provider.",
                "explanation": "No Gemini API Key found.",
                "system_actions": [],
                "error": "missing_api_key",
                "_usage": {
                    "provider": "gemini",
                    "model": self.model,
                    "prompt_tokens": 0,
                    "candidate_tokens": 0,
                    "thoughts_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                    "is_local": False
                }
            }

        from google import genai
        from google.genai import types

        contents_list = []
        if history:
            for msg in history:
                role = "user" if msg["role"] == "user" else "model"
                contents_list.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=msg["text"])]
                    )
                )

        stats_str = f"\n\n[Current System Stats]:\n{json.dumps(system_stats, indent=2)}" if system_stats else ""
        contents_list.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=f"User request: \"{user_input}\"{stats_str}")]
            )
        )

        models_to_try = [self.model, 'gemini-2.0-flash', 'gemini-2.5-flash-lite']
        client = genai.Client(api_key=self.api_key)
        last_exception = None

        for model_name in models_to_try:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents_list,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=KarenAction,
                        system_instruction=SYSTEM_INSTRUCTION,
                        temperature=0.2
                    )
                )
                
                # Extract token usage and cost
                p_tokens = 0
                c_tokens = 0
                th_tokens = 0
                if hasattr(response, "usage_metadata") and response.usage_metadata:
                    meta = response.usage_metadata
                    p_tokens = int(getattr(meta, "prompt_token_count", 0) or 0)
                    c_tokens = int(getattr(meta, "candidates_token_count", 0) or 0)
                    th_tokens = int(getattr(meta, "thoughts_token_count", 0) or 0)

                total_out = c_tokens + th_tokens
                cost = calculate_gemini_cost(p_tokens, total_out, model_name)
                
                action_data = json.loads(response.text)
                action_data["_usage"] = {
                    "provider": "gemini",
                    "model": model_name,
                    "prompt_tokens": p_tokens,
                    "candidate_tokens": total_out,
                    "thoughts_tokens": th_tokens,
                    "total_tokens": p_tokens + total_out,
                    "estimated_cost_usd": cost,
                    "is_local": False
                }
                return action_data

            except Exception as e:
                last_exception = e

        return {
            "response": "Sir, I am unable to reach the Gemini cloud core at this time.",
            "explanation": f"Gemini generation error: {str(last_exception)}",
            "system_actions": [],
            "error": "gemini_failed",
            "_usage": {
                "provider": "gemini",
                "model": self.model,
                "prompt_tokens": 0,
                "candidate_tokens": 0,
                "thoughts_tokens": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
                "is_local": False,
                "failed": True
            }
        }

    def generate_browser_action(
        self,
        goal: str,
        last_url: str,
        elements: List[Dict[str, Any]],
        history: List[Dict[str, Any]],
        page_title: Optional[str] = None,
        personal_profile: Optional[Dict[str, Any]] = None,
        screenshot_b64: Optional[str] = None
    ) -> Dict[str, Any]:
        """Generate next BrowserAction decision using Gemini multimodal cloud core."""
        if not self.api_key:
            return {
                "action_type": "fail",
                "target_id": None,
                "parameter": None,
                "explanation": "Gemini API key is missing for browser automation.",
                "_usage": {
                    "provider": "gemini",
                    "model": self.model,
                    "prompt_tokens": 0,
                    "candidate_tokens": 0,
                    "thoughts_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                    "is_local": False
                }
            }

        import base64
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.api_key)
        prompt = f"""You are KAREN, a digital assistant driving a browser.
Your current goal is: "{goal}"

Personal Profile Data available for autofilling:
{json.dumps(personal_profile or {}, indent=2)}

Current Page URL: {last_url}
Current Page Title: {page_title or 'Unknown'}

Interactive Elements on Page:
{json.dumps(elements, indent=2)}

Action History:
{json.dumps(history, indent=2)}

Output the single next BrowserAction."""

        contents = [types.Part.from_text(text=prompt)]
        if screenshot_b64:
            try:
                img_bytes = base64.b64decode(screenshot_b64)
                contents.append(types.Part.from_bytes(data=img_bytes, mime_type="image/png"))
            except Exception:
                pass

        models_to_try = [self.model, 'gemini-2.0-flash', 'gemini-2.5-flash-lite']
        last_exception = None

        for model_name in models_to_try:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=BrowserAction,
                        system_instruction="You are a browser automation agent. Output the single next BrowserAction.",
                        temperature=0.2
                    )
                )

                p_tokens = 0
                c_tokens = 0
                th_tokens = 0
                if hasattr(response, "usage_metadata") and response.usage_metadata:
                    meta = response.usage_metadata
                    p_tokens = int(getattr(meta, "prompt_token_count", 0) or 0)
                    c_tokens = int(getattr(meta, "candidates_token_count", 0) or 0)
                    th_tokens = int(getattr(meta, "thoughts_token_count", 0) or 0)

                total_out = c_tokens + th_tokens
                cost = calculate_gemini_cost(p_tokens, total_out, model_name)

                action_data = json.loads(response.text)
                action_data["_usage"] = {
                    "provider": "gemini",
                    "model": model_name,
                    "prompt_tokens": p_tokens,
                    "candidate_tokens": total_out,
                    "thoughts_tokens": th_tokens,
                    "total_tokens": p_tokens + total_out,
                    "estimated_cost_usd": cost,
                    "is_local": False
                }
                return action_data
            except Exception as e:
                last_exception = e

        return {
            "action_type": "fail",
            "target_id": None,
            "parameter": None,
            "explanation": f"Gemini browser reasoning failed: {str(last_exception)}",
            "_usage": {
                "provider": "gemini",
                "model": self.model,
                "prompt_tokens": 0,
                "candidate_tokens": 0,
                "thoughts_tokens": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
                "is_local": False,
                "failed": True
            }
        }


def get_ai_provider(provider_type: Optional[str] = None, config: Optional[Dict[str, Any]] = None) -> BaseAIProvider:
    """Factory function to instantiate the active AI Provider based on configuration."""
    from main import load_config
    cfg = config if config is not None else load_config()

    ptype = provider_type or cfg.get("ai_provider", "local")
    
    if ptype == "gemini":
        api_key = cfg.get("gemini_api_key") or os.environ.get("GEMINI_API_KEY")
        model = cfg.get("gemini_model", "gemini-2.5-flash")
        return GeminiProvider(api_key=api_key, model=model)
    else:
        # Default: Local Ollama Provider (0 cloud cost)
        endpoint = cfg.get("local_endpoint", "http://127.0.0.1:11434")
        model = cfg.get("local_model", "qwen3:1.7b")
        return LocalOllamaProvider(endpoint=endpoint, model=model)
