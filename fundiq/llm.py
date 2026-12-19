"""Bring-your-own-LLM layer. Thoth talks to whatever *you* run; FundIQ ships no model and no cloud default.

Providers:
  none               Thoth works in offline "heuristic" mode (match explanations only).
  ollama             Local Ollama server (POST /api/chat).
  openai_compatible  Anything speaking POST /v1/chat/completions: vLLM, llama.cpp, LM Studio, TGI, LiteLLM, etc.
  agent_webhook      Your own agent: POST {"messages":[...], "model":...} -> {"text": "..."} (or OpenAI-shaped).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

from .schemas import LLMSettings


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    latency_ms: float


class LLMUnavailable(RuntimeError):
    pass


def _headers(s: LLMSettings) -> dict[str, str]:
    h = {"Content-Type": "application/json"}
    if s.api_key:
        h["Authorization"] = f"Bearer {s.api_key}"
    return h


def chat(s: LLMSettings, messages: list[dict], temperature: float = 0.2) -> LLMResult:
    if s.provider == "none":
        raise LLMUnavailable("No LLM configured. Open Settings → Thoth to connect your own model.")
    base = s.base_url.rstrip("/")
    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=s.timeout_s) as c:
            if s.provider == "ollama":
                r = c.post(f"{base}/api/chat", headers=_headers(s), json={
                    "model": s.model, "messages": messages, "stream": False,
                    "options": {"temperature": temperature}})
                r.raise_for_status()
                text = (r.json().get("message") or {}).get("content", "")
            elif s.provider == "openai_compatible":
                url = f"{base}/chat/completions" if base.endswith("/v1") else f"{base}/v1/chat/completions"
                r = c.post(url, headers=_headers(s), json={
                    "model": s.model, "messages": messages, "temperature": temperature})
                r.raise_for_status()
                text = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content", "")
            elif s.provider == "agent_webhook":
                r = c.post(base, headers=_headers(s), json={
                    "messages": messages, "model": s.model, "temperature": temperature})
                r.raise_for_status()
                d = r.json()
                text = (d.get("text") or d.get("response")
                        or ((d.get("choices") or [{}])[0].get("message") or {}).get("content", ""))
            else:
                raise LLMUnavailable(f"Unknown provider {s.provider}")
    except LLMUnavailable:
        raise
    except Exception as exc:
        raise LLMUnavailable(f"Could not reach your LLM at {base}: {str(exc)[:300]}") from exc
    return LLMResult(str(text).strip(), s.provider, s.model, (time.perf_counter() - t0) * 1000)
