"""Multi-LLM router — provider-agnostic chat completion.

Each agent calls `route(agent_name, messages)` and gets a response from
its configured provider/model, with automatic fallback to alternate
providers when the primary is unavailable.

Supports: MiMo, Claude (Anthropic), DeepSeek, OpenAI.
All providers exposed via OpenAI-compatible chat-completions interface.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import httpx
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential


@dataclass
class LLMResponse:
    text: str
    model: str
    provider: str
    input_tokens: int
    output_tokens: int
    latency_ms: float


class LLMRouter:
    """Routes per-agent calls to the configured provider/model.

    Falls back to a secondary provider if the primary fails or is disabled.
    """

    def __init__(self, config: dict):
        self.providers = config.get("providers", {})
        self.agents = config.get("agents", {})
        self._client = httpx.AsyncClient(timeout=120.0)

    async def aclose(self) -> None:
        await self._client.aclose()

    def _provider_config(self, name: str) -> dict | None:
        cfg = self.providers.get(name)
        if not cfg or not cfg.get("enabled"):
            return None
        api_key = os.getenv(cfg.get("api_key_env", ""))
        if not api_key:
            logger.warning(f"Provider '{name}' enabled but API key env not set")
            return None
        return {"base_url": cfg["base_url"], "api_key": api_key}

    async def route(
        self,
        agent_name: str,
        messages: list[dict[str, str]],
        *,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Send messages to the agent's configured model, with fallback."""
        agent_cfg = self.agents.get(agent_name)
        if not agent_cfg:
            raise ValueError(f"No agent config for '{agent_name}'")

        primary = (agent_cfg["provider"], agent_cfg["model"])
        fallback = None
        if "fallback_provider" in agent_cfg:
            fallback = (agent_cfg["fallback_provider"], agent_cfg["fallback_model"])

        candidates = [primary] + ([fallback] if fallback else [])
        last_err: Exception | None = None

        for provider, model in candidates:
            pcfg = self._provider_config(provider)
            if not pcfg:
                continue
            try:
                return await self._call(
                    provider=provider,
                    model=model,
                    base_url=pcfg["base_url"],
                    api_key=pcfg["api_key"],
                    messages=messages,
                    max_tokens=agent_cfg.get("max_tokens", 2000),
                    temperature=agent_cfg.get("temperature", 0.4),
                    json_mode=json_mode,
                )
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                logger.warning(
                    f"Agent '{agent_name}' provider '{provider}' failed: {exc}; "
                    f"trying fallback..."
                )

        raise RuntimeError(
            f"All providers failed for agent '{agent_name}': {last_err}"
        )

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=10))
    async def _call(
        self,
        *,
        provider: str,
        model: str,
        base_url: str,
        api_key: str,
        messages: list[dict[str, str]],
        max_tokens: int,
        temperature: float,
        json_mode: bool,
    ) -> LLMResponse:
        """Single OpenAI-compatible chat completion call."""
        url = f"{base_url.rstrip('/')}/chat/completions"
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if provider == "claude":
            # Anthropic uses x-api-key + custom payload shape
            headers = {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            }
            url = f"{base_url.rstrip('/')}/messages"
            sys_msgs = [m for m in messages if m["role"] == "system"]
            other = [m for m in messages if m["role"] != "system"]
            payload = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": other,
            }
            if sys_msgs:
                payload["system"] = sys_msgs[0]["content"]

        import time

        t0 = time.perf_counter()
        resp = await self._client.post(url, headers=headers, json=payload)
        latency_ms = (time.perf_counter() - t0) * 1000
        resp.raise_for_status()
        data = resp.json()

        if provider == "claude":
            text = data["content"][0]["text"]
            usage = data.get("usage", {})
            in_tok = usage.get("input_tokens", 0)
            out_tok = usage.get("output_tokens", 0)
        else:
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            in_tok = usage.get("prompt_tokens", 0)
            out_tok = usage.get("completion_tokens", 0)

        return LLMResponse(
            text=text,
            model=model,
            provider=provider,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=latency_ms,
        )
