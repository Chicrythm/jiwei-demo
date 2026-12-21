"""LLM provider abstraction: local Ollama first, DeepSeek API optional, offline fallback elsewhere."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:3b")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

Provider = Literal["auto", "ollama", "deepseek", "offline"]


class LLMUnavailable(RuntimeError):
    pass


def _friendly_llm_error(exc: Exception, service: str) -> str:
    """把底层网络/接口异常转成面向业务用户的提示，不把堆栈和内部 URL 直接抛到界面。"""
    name = type(exc).__name__
    status = getattr(exc, "status_code", None)
    response = getattr(exc, "response", None)
    if status is None and response is not None:
        status = getattr(response, "status_code", None)
    text = str(exc).lower()
    if "authentication" in name.lower() or "permission" in name.lower() or status in (401, 403):
        return f"{service}鉴权失败，请联系管理员检查 API 配置。"
    if "ratelimit" in name.lower() or "quota" in text or status == 429:
        return f"{service}请求过于频繁或额度不足，请稍后重试。"
    if "notfound" in name.lower() or status == 404:
        return f"未找到{service}的指定模型，请联系管理员检查模型配置。"
    if "timeout" in name.lower() or "timed out" in text or "timeout" in text:
        return f"{service}响应超时，请稍后重试。"
    if "connection" in name.lower() or "connect" in text or isinstance(exc, requests.ConnectionError):
        return f"无法连接{service}，请检查服务是否已启动，或切换到离线模式。"
    if status and 500 <= int(status) < 600:
        return f"{service}暂时不可用，请稍后重试。"
    return f"{service}暂时不可用，请稍后重试或切换到离线模式。"


def probe_connection(client: "LLMClient", timeout: int = 30) -> dict:
    """对当前模型服务做一次最小的真实调用，用于管理台“测试连接”。"""
    if client.provider == "offline":
        return {
            "ok": True,
            "title": "离线模式已启用",
            "detail": "当前不调用模型服务；本地检索、预置查询和标准模板仍可使用。",
            "latency_ms": 0,
            "used_llm": False,
        }
    started = time.perf_counter()
    try:
        client.chat(
            [{"role": "user", "content": "请只回复：连接正常"}],
            temperature=0.0,
            max_tokens=12,
            timeout=timeout,
        )
        latency = int((time.perf_counter() - started) * 1000)
        return {
            "ok": True,
            "title": "接口连接成功",
            "detail": f"{client.model} 已响应，耗时约 {latency} 毫秒。",
            "latency_ms": latency,
            "used_llm": True,
        }
    except LLMUnavailable as exc:
        return {
            "ok": False,
            "title": "接口连接失败",
            "detail": str(exc),
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "used_llm": False,
        }
    except Exception:
        return {
            "ok": False,
            "title": "接口连接失败",
            "detail": "模型服务暂时不可用，请稍后重试或切换到离线模式。",
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "used_llm": False,
        }


@dataclass
class ModelStatus:
    requested: str
    resolved: str
    model: str
    available: bool
    detail: str


def _ollama_models() -> list[str]:
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=2.5)
        r.raise_for_status()
        return [m.get("name", "") for m in r.json().get("models", [])]
    except Exception:
        return []


def _ollama_model_present(models: list[str], wanted: str) -> bool:
    return any(m == wanted or m.startswith(wanted + ":") for m in models)


def resolve_provider(requested: Provider = "auto") -> tuple[str, str, bool, str]:
    """Return (resolved_provider, model, available, detail)."""
    if requested == "offline":
        return "offline", "规则/模板", True, "不调用大模型，使用本地检索、指标查询与标准模板。"

    models = _ollama_models()
    ollama_ready = _ollama_model_present(models, OLLAMA_MODEL)
    if requested in ("auto", "ollama"):
        if ollama_ready:
            return "ollama", OLLAMA_MODEL, True, f"本地 Ollama 已就绪（{OLLAMA_BASE_URL}）。"
        if requested == "ollama":
            if models:
                detail = f"Ollama 正在运行，但未找到模型 {OLLAMA_MODEL}；已安装：{', '.join(models[:5])}。请执行 ollama pull {OLLAMA_MODEL}。"
            else:
                detail = f"未连接到 Ollama（{OLLAMA_BASE_URL}）。请先运行 ollama serve 并 pull {OLLAMA_MODEL}。"
            return "offline", OLLAMA_MODEL, False, detail

    if requested in ("auto", "deepseek"):
        if DEEPSEEK_API_KEY:
            return "deepseek", DEEPSEEK_MODEL, True, f"已配置 DeepSeek API（{DEEPSEEK_MODEL}）。"
        if requested == "deepseek":
            return "offline", DEEPSEEK_MODEL, False, "未配置 DEEPSEEK_API_KEY。请设置环境变量或改用本地 Ollama。"

    return "offline", "规则/模板", True, "未检测到可用的本地模型或 API Key，已使用离线模式；法规检索、数据问答、文书起草与线索核查仍可使用。"


class LLMClient:
    def __init__(self, requested: Provider = "auto"):
        self.requested = requested
        resolved, model, available, detail = resolve_provider(requested)
        self.provider = resolved
        self.model = model
        self.available = available
        self.detail = detail

    def status(self) -> ModelStatus:
        return ModelStatus(self.requested, self.provider, self.model, self.available, self.detail)

    def chat(
        self,
        messages: list[dict],
        temperature: float = 0.2,
        max_tokens: int = 1400,
        timeout: int = 180,
        format: str | dict | None = None,
    ) -> str:
        if self.provider == "offline":
            raise LLMUnavailable("当前为离线规则模式，未调用大模型。")
        if self.provider == "ollama":
            return self._chat_ollama(messages, temperature, max_tokens, timeout, format)
        if self.provider == "deepseek":
            return self._chat_deepseek(messages, temperature, max_tokens, timeout, format)
        raise LLMUnavailable(f"未知 provider: {self.provider}")

    def _chat_ollama(
        self,
        messages: list[dict],
        temperature: float,
        max_tokens: int,
        timeout: int,
        format: str | dict | None = None,
    ) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens, "num_ctx": 4096},
        }
        if format is not None:
            payload["format"] = format
        try:
            r = requests.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload, timeout=timeout)
            r.raise_for_status()
            content = r.json().get("message", {}).get("content", "").strip()
            if not content:
                raise LLMUnavailable("本地模型未返回内容，请稍后重试。")
            return content
        except requests.RequestException as exc:
            raise LLMUnavailable(_friendly_llm_error(exc, "本地 Ollama")) from exc

    def _chat_deepseek(
        self,
        messages: list[dict],
        temperature: float,
        max_tokens: int,
        timeout: int,
        format: str | dict | None = None,
    ) -> str:
        try:
            from openai import OpenAI
        except Exception as exc:  # pragma: no cover
            raise LLMUnavailable(f"openai 包未安装：{exc}") from exc
        try:
            client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL, timeout=timeout)
            kwargs = {}
            if format is not None:
                kwargs["response_format"] = {"type": "json_object"}
            resp = client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs,
            )
            content = (resp.choices[0].message.content or "").strip()
            if not content:
                raise LLMUnavailable("DeepSeek API 未返回内容，请稍后重试。")
            return content
        except Exception as exc:
            raise LLMUnavailable(_friendly_llm_error(exc, "DeepSeek API")) from exc
