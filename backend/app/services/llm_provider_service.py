import os
import time
from typing import Any, Dict, Iterable, Optional

import httpx
from pathlib import Path


PROVIDER_NAMES = ["gemini", "groq", "openai", "anthropic", "mistral", "ollama", "custom"]
ENV_KEYS = {
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "mistral": "MISTRAL_API_KEY",
}


class LlmProviderManager:
    def __init__(self) -> None:
        self._runtime: Dict[str, Dict[str, Any]] = {}
        env_path = Path(__file__).resolve().parents[3] / ".env"
        if env_path.exists():
            try:
                for line in env_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, value = line.split("=", 1)
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    if key and value and key not in os.environ:
                        os.environ[key] = value
            except OSError:
                pass
        ollama_base = os.getenv("OLLAMA_BASE_URL")
        ollama_model = os.getenv("OLLAMA_MODEL")
        if ollama_base or ollama_model:
            self._runtime["ollama"] = {
                "enabled": True,
                "base_url": ollama_base or "http://127.0.0.1:11434",
                "model": ollama_model,
            }
        custom_base = os.getenv("CUSTOM_OPENAI_BASE_URL")
        custom_model = os.getenv("CUSTOM_OPENAI_MODEL")
        custom_key = os.getenv("CUSTOM_OPENAI_API_KEY")
        if custom_key:
            os.environ["CUSTOM_API_KEY"] = custom_key
        if custom_base or custom_model:
            self._runtime["custom"] = {
                "enabled": True,
                "base_url": custom_base,
                "model": custom_model,
            }

    def configure(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        provider = str(payload.get("provider") or "").lower()
        if provider not in PROVIDER_NAMES:
            raise ValueError("Unsupported provider.")
        config = dict(self._runtime.get(provider, {}))
        config["enabled"] = bool(payload.get("enabled", True))
        if payload.get("api_key"):
            os.environ[ENV_KEYS.get(provider, "CUSTOM_API_KEY")] = str(payload["api_key"])
        if payload.get("base_url"):
            config["base_url"] = str(payload["base_url"])
        if payload.get("model"):
            config["model"] = str(payload["model"])
        config["tested"] = False
        self._runtime[provider] = config
        return self.status()[provider]

    def status(self) -> Dict[str, Dict[str, Any]]:
        statuses = {}
        for provider in PROVIDER_NAMES:
            config = self._runtime.get(provider, {})
            enabled = bool(config.get("enabled", True))
            if provider in ENV_KEYS:
                configured = bool(os.getenv(ENV_KEYS[provider]))
            elif provider == "ollama":
                configured = bool(config.get("base_url")) and bool(config.get("model"))
            else:
                configured = bool(config.get("base_url"))
            statuses[provider] = {
                "provider": provider,
                "enabled": enabled,
                "configured": configured,
                "available": enabled and configured and bool(config.get("tested")),
                "model": config.get("model"),
                "base_url": config.get("base_url") if provider in {"ollama", "custom"} else None,
            }
        return statuses

    def get_config(self, provider: str) -> Dict[str, Any]:
        return dict(self._runtime.get(provider, {}))


class LlmProviderAdapter:
    def __init__(self, manager: LlmProviderManager) -> None:
        self.manager = manager

    def _response_text(self, provider: str, response_json: Dict[str, Any]) -> str:
        if provider == "anthropic":
            blocks = response_json.get("content", [])
            return "".join(block.get("text", "") for block in blocks if isinstance(block, dict))
        if provider == "gemini":
            candidates = response_json.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                return "".join(part.get("text", "") for part in parts if isinstance(part, dict))
            return ""
        choices = response_json.get("choices", [])
        if choices:
            message = choices[0].get("message", {})
            return str(message.get("content") or "")
        return str(response_json.get("response") or "")

    async def test_connection(self, provider: str, timeout: float = 15.0) -> Dict[str, Any]:
        status = self.manager.status().get(provider, {})
        if not status.get("enabled") or not status.get("configured"):
            return {"provider": provider, "status": "unavailable", "message": "Enable the provider and save its configuration before testing.", "response_time_ms": 0}
        started = time.monotonic()
        prompt = "Reply with valid JSON only: {\"status\":\"ok\"}"
        try:
            result = await self.complete(provider, prompt, temperature=0.0, timeout=timeout)
            elapsed = round((time.monotonic() - started) * 1000)
            if result.get("status") != "success" or not (result.get("text") or "").strip():
                self.manager._runtime.setdefault(provider, {})["tested"] = False
                return {"provider": provider, "status": "failed", "message": result.get("error") or "Provider returned an empty response.", "response_time_ms": elapsed}
            config = self.manager.get_config(provider)
            config["tested"] = True
            self.manager._runtime[provider] = config
            return {"provider": provider, "status": "connected", "message": "Connection completed successfully.", "response_time_ms": elapsed}
        except Exception:
            self.manager._runtime.setdefault(provider, {})["tested"] = False
            elapsed = round((time.monotonic() - started) * 1000)
            return {"provider": provider, "status": "failed", "message": "Provider connection failed. Check the saved settings.", "response_time_ms": elapsed}

    async def complete(
        self,
        provider: str,
        prompt: str,
        temperature: float = 0.2,
        timeout: float = 60.0,
        *,
        system: str = "",
        schema: Optional[dict] = None,
    ) -> Dict[str, Any]:
        config = self.manager.get_config(provider)
        status = self.manager.status().get(provider, {})
        if not status.get("enabled") or not status.get("configured"):
            return {"status": "unavailable", "provider": provider, "error": "Provider is disabled or not configured.", "response_time_ms": 0}

        started = time.monotonic()
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        url = ""
        body: Dict[str, Any] = {}
        try:
            if provider in ENV_KEYS:
                api_key = os.getenv(ENV_KEYS[provider])
            elif provider == "custom":
                api_key = os.getenv("CUSTOM_API_KEY")
            else:
                api_key = None

            if provider == "gemini":
                model = config.get("model") or "gemini-1.5-flash"
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
                body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": temperature}}
            elif provider == "anthropic":
                model = config.get("model") or "claude-3-5-haiku-latest"
                url = "https://api.anthropic.com/v1/messages"
                headers.update({"x-api-key": api_key or "", "anthropic-version": "2023-06-01"})
                body = {"model": model, "max_tokens": 1600, "temperature": temperature, "messages": [{"role": "user", "content": prompt}]}
            elif provider == "ollama":
                base_url = str(config.get("base_url") or "http://127.0.0.1:11434").rstrip("/")
                model = config.get("model") or "llama3"
                url = f"{base_url}/api/generate"
                body = {"model": model, "prompt": prompt, "stream": False, "format": schema or "json",
                        "keep_alive": "10m", "options": {"temperature": temperature}}
                if system:
                    body["system"] = system
            else:
                model = config.get("model")
                if provider == "groq":
                    url = "https://api.groq.com/openai/v1/chat/completions"
                    model = model or "llama-3.1-70b-versatile"
                elif provider == "mistral":
                    url = "https://api.mistral.ai/v1/chat/completions"
                    model = model or "mistral-small-latest"
                elif provider == "openai":
                    url = "https://api.openai.com/v1/chat/completions"
                    model = model or "gpt-4o-mini"
                else:
                    base_url = str(config.get("base_url") or "").rstrip("/")
                    url = f"{base_url}/chat/completions"
                    model = model or "custom-model"
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                body = {"model": model, "temperature": temperature, "messages": [{"role": "user", "content": prompt}]}

            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, headers=headers, json=body)
            elapsed = round((time.monotonic() - started) * 1000)
            if response.status_code >= 400:
                detail = "Check the provider configuration and credentials."
                if provider == "ollama" and response.status_code == 404:
                    detail = "Check the Ollama URL and confirm that the selected model is installed."
                return {"status": "failed", "provider": provider, "error": f"HTTP {response.status_code}: {detail}", "response_time_ms": elapsed}
            data = response.json()
            text = self._response_text(provider, data)
            return {
                "status": "success",
                "provider": provider,
                "model": model if "model" in locals() else "local",
                "text": text,
                "output_tokens": data.get("eval_count"),
                "prompt_tokens": data.get("prompt_eval_count"),
                "response_time_ms": elapsed,
            }
        except Exception as exc:
            elapsed = round((time.monotonic() - started) * 1000)
            if isinstance(exc, httpx.TimeoutException):
                message = "Provider request timed out. Check model availability and retry."
            elif isinstance(exc, httpx.ConnectError):
                message = "Cannot connect to the provider. Check the base URL and that the service is running."
            else:
                message = "Provider request failed. Check the configuration and response format."
            return {"status": "failed", "provider": provider, "error": message, "response_time_ms": elapsed}
