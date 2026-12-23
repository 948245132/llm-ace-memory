"""Zero-dependency HTTP LLM client for Ollama and OpenAI-compatible endpoints."""

from __future__ import annotations

import json
import re
import time
import urllib.request
from typing import Any

from .config import MemoryConfig


def _build_opener(base_url: str) -> urllib.request.OpenerDirector:
    # Bypass system HTTP proxies for localhost Ollama/vLLM endpoints.
    low = base_url.lower()
    if "127.0.0.1" in low or "localhost" in low:
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener()


def _http_json(
    url: str,
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 120,
) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data is not None else "GET")
    opener = _build_opener(url)
    with opener.open(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse strict JSON or strip markdown code fences if a provider wrapped them."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        parsed = json.loads(text[start : end + 1])
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("LLM response did not contain a valid JSON object")


def check_backend_ready(cfg: MemoryConfig) -> tuple[bool, str]:
    """Quick connectivity check before waking a post-task ACE Reflector pass."""
    base = cfg.llm_base_url.rstrip("/")
    if cfg.llm_provider == "ollama":
        try:
            _http_json(f"{base}/api/tags", timeout=5)
            return True, "ollama_online"
        except Exception as exc:
            return False, f"ollama_offline: {exc}"
    if cfg.llm_provider == "openai":
        if not base:
            return False, "openai_base_url_missing"
        return True, "openai_configured"
    return False, f"unsupported_provider:{cfg.llm_provider}"


def chat_json(
    cfg: MemoryConfig,
    *,
    model: str,
    system_prompt: str,
    user_prompt: str,
    keep_alive: str = "0",
) -> tuple[dict[str, Any], float]:
    """Send a bounded JSON-mode chat request to Ollama or an OpenAI-compatible API.

    Enforces `num_predict`/`max_tokens` and `repeat_penalty` so smaller local models
    never enter runaway whitespace generation loops.
    """
    base = cfg.llm_base_url.rstrip("/")
    t0 = time.perf_counter()

    if cfg.llm_provider == "ollama":
        payload: dict[str, Any] = {
            "model": model,
            "keep_alive": keep_alive,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "format": "json",
            "options": {
                "temperature": cfg.temperature,
                "num_ctx": cfg.num_ctx,
                "num_predict": cfg.num_predict,
                "repeat_penalty": cfg.repeat_penalty,
            },
        }
        if cfg.disable_thinking:
            payload["think"] = False
        res = _http_json(f"{base}/api/chat", payload=payload, timeout=cfg.timeout_seconds)
        raw = str(((res.get("message") or {}).get("content")) or "").strip()
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return extract_json_object(raw), elapsed_ms

    if cfg.llm_provider == "openai":
        endpoint = f"{base}/chat/completions" if base.endswith("/v1") else f"{base}/v1/chat/completions"
        headers: dict[str, str] = {}
        if cfg.llm_api_key:
            headers["Authorization"] = f"Bearer {cfg.llm_api_key}"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": cfg.temperature,
            "max_tokens": cfg.num_predict,
            "response_format": {"type": "json_object"},
        }
        res = _http_json(endpoint, payload=payload, headers=headers, timeout=cfg.timeout_seconds)
        choices = res.get("choices") or []
        raw = str(((choices[0].get("message") or {}).get("content")) if choices else "").strip()
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        return extract_json_object(raw), elapsed_ms

    raise ValueError(f"Unsupported llm_provider: {cfg.llm_provider}")


def unload_ollama_model(cfg: MemoryConfig, model: str) -> bool:
    """Release Ollama GPU/unified memory immediately (`keep_alive: 0` -> 0 GB idle VRAM)."""
    if cfg.llm_provider != "ollama":
        return False
    try:
        base = cfg.llm_base_url.rstrip("/")
        _http_json(f"{base}/api/generate", payload={"model": model, "keep_alive": 0}, timeout=15)
        return True
    except Exception:
        return False
