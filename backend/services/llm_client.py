"""Explicitly selected language backend. Never send an Ollama request to a fallback."""
from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable
from typing import Any

import httpx

from backend.config import Settings, get_settings

_LOCAL_LOCK = asyncio.Semaphore(1)
_REMOTE_LOCK = asyncio.Semaphore(2)
Progress = Callable[[str], None]


async def call_llm(system_prompt: str, user_prompt: str, max_tokens: int = 8192,
                   temperature: float = .35, *, schema: dict | str | None = "json",
                   progress: Progress | None = None) -> str:
    settings = get_settings()
    try:
        async with asyncio.timeout(300):
            if settings.llm_provider == "gemini":
                return await _gemini(settings, system_prompt, user_prompt, max_tokens, temperature, progress)
            if settings.llm_provider == "nhubcode":
                return await _nhubcode(settings, system_prompt, user_prompt, max_tokens, temperature)
            if _LOCAL_LOCK.locked() and progress:
                progress("Đang đợi lượt xử lý trên Mac")
            async with _LOCAL_LOCK:
                return await _ollama(settings, system_prompt, user_prompt, max_tokens, temperature,
                                     schema, progress)
    except TimeoutError as exc:
        raise RuntimeError(f"{settings.llm_model} quá thời hạn 5 phút. Hãy thử lại với ít cảnh hơn.") from exc


def _extract_gemini_text(data: dict) -> str:
    # Interactions API (v1beta/interactions): {"steps": [{"type": "model_output", "content": [{"type": "text", "text": "..."}]}]}
    steps = data.get("steps")
    if isinstance(steps, list):
        texts: list[str] = []
        for step in steps:
            if not isinstance(step, dict):
                continue
            if step.get("type") == "model_output" and isinstance(step.get("content"), list):
                for part in step["content"]:
                    if isinstance(part, dict) and part.get("text"):
                        texts.append(str(part["text"]))
        if texts:
            return "\n".join(texts).strip()
    # Alternative Interactions API format: {"outputs": [{"type": "text", "text": "..."}]}
    outputs = data.get("outputs")
    if isinstance(outputs, list):
        texts = [str(item.get("text", "")) for item in outputs if isinstance(item, dict) and item.get("text")]
        if texts:
            return "\n".join(texts).strip()
    # generateContent format: {"candidates": [{"content": {"parts": [{"text": "..."}]}}]}
    candidates = data.get("candidates")
    if isinstance(candidates, list) and candidates:
        parts = ((candidates[0].get("content") or {}).get("parts") or [])
        texts = [str(p.get("text", "")) for p in parts if isinstance(p, dict) and p.get("text")]
        if texts:
            return "\n".join(texts).strip()
    return ""


async def _gemini(
    settings: Settings,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 8192,
    temperature: float = 0.35,
    progress: Progress | None = None,
) -> str:
    """Call Google AI Studio Gemini API with Video-Level Model Lock (no silent model switching)."""
    if not settings.gemini_api_key:
        raise RuntimeError("Chưa cấu hình GEMINI_API_KEY trong file .env")

    model = settings.gemini_llm_model
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": settings.gemini_api_key,
    }
    url = "https://generativelanguage.googleapis.com/v1beta/interactions"
    combined_input = f"{system_prompt}\n\n---\n\n{user_prompt}"
    payload = {
        "model": model,
        "input": combined_input,
    }
    backoff_secs = (3, 8, 15)
    last_err: Exception | None = None
    async with _REMOTE_LOCK:
        for attempt in range(len(backoff_secs) + 1):
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=15)) as client:
                    resp = await client.post(url, headers=headers, json=payload)
                    if resp.status_code in (429, 503):
                        if attempt < len(backoff_secs):
                            wait = backoff_secs[attempt]
                            if progress:
                                progress(f"{model} đang bận ({resp.status_code}), thử lại sau {wait}s...")
                            await asyncio.sleep(wait)
                            continue
                        raise RuntimeError(
                            f"Model {model} đang quá tải hoặc chạm giới hạn ({resp.status_code}). "
                            "Hệ thống giữ nguyên khóa 1 model/video để không lệch phong cách — hãy bấm Thử lại sau vài phút."
                        )
                    resp.raise_for_status()
                    text = _extract_gemini_text(resp.json())
                    if text:
                        return text
                    raise RuntimeError(f"Gemini ({model}) trả về nội dung trống.")
            except RuntimeError:
                raise
            except (httpx.HTTPError, ValueError) as exc:
                last_err = exc
                if attempt < len(backoff_secs):
                    await asyncio.sleep(backoff_secs[attempt])
                    continue
                raise RuntimeError(f"Lỗi kết nối Gemini ({model}): {exc}") from exc
    raise RuntimeError(f"Không gọi được Gemini ({model}): {last_err}")


async def _ollama(settings: Settings, system: str, user: str, tokens: int, temperature: float,
                  schema: dict | str | None, progress: Progress | None) -> str:
    model = settings.ollama_model
    payload = {
        "model": model, "stream": True, "think": False,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "options": {"temperature": temperature, "num_ctx": 16384, "num_predict": min(tokens, 10000)},
    }
    if schema:
        payload["format"] = schema
    parts = []
    size = 0
    started = last_update = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(90, connect=4), trust_env=False) as client:
            async with client.stream("POST", settings.ollama_base_url + "/api/chat", json=payload) as resp:
                if resp.status_code == 404:
                    raise RuntimeError(f"Ollama chưa có mô hình {model}. Cần tải mô hình trong Ollama.")
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.strip():
                        continue
                    item = json.loads(line)
                    if item.get("error"):
                        raise RuntimeError("Ollama báo lỗi khi sinh nội dung. Kiểm tra mô hình và bộ nhớ máy.")
                    text = (item.get("message") or {}).get("content") or ""
                    if text:
                        parts.append(text)
                        size += len(text)
                    now = time.monotonic()
                    if progress and now - last_update >= 2:
                        progress(f"Đã nhận {size:,} ký tự trong {int(now-started)} giây")
                        last_update = now
                    if item.get("done"):
                        if item.get("done_reason") == "length":
                            raise RuntimeError("Ollama chạm giới hạn đầu ra. Hãy chia nhỏ kịch bản.")
                        result = "".join(parts).strip()
                        if result:
                            return result
                        raise RuntimeError("Ollama trả về nội dung trống.")
    except httpx.ConnectError as exc:
        raise RuntimeError("Không kết nối được Ollama. Mở ứng dụng Ollama rồi bấm Tiếp tục sản xuất.") from exc
    except httpx.TimeoutException as exc:
        raise RuntimeError("Ollama không phản hồi đúng hạn. Kiểm tra ứng dụng rồi thử lại.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise RuntimeError(f"Ollama trả về dữ liệu không hợp lệ ({type(exc).__name__}).") from exc
    raise RuntimeError("Kết nối Ollama kết thúc trước khi nhận đủ kết quả.")


async def _nhubcode(
    settings: Settings,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 8192,
    temperature: float = 0.35,
) -> str:
    if not settings.nhubcode_api_key:
        raise RuntimeError("Chưa cấu hình NHUBCODE_API_KEY trong file .env")

    headers = {
        "Authorization": f"Bearer {settings.nhubcode_api_key}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream, application/json",
        "User-Agent": "CineBoardStudio/1.0",
    }

    payload = {
        "model": settings.nhubcode_model,
        "stream": True,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    last_err: Exception | None = None
    async with _REMOTE_LOCK:
        for attempt in range(1, 5):
            try:
                timeout = httpx.Timeout(connect=30.0, read=180.0, write=30.0, pool=30.0)
                async with httpx.AsyncClient(timeout=timeout) as client:
                    req_payload = dict(payload)
                    if attempt >= 2:
                        req_payload.pop("reasoning_effort", None)
                    async with client.stream(
                        "POST",
                        f"{settings.nhubcode_base_url}/chat/completions",
                        headers=headers,
                        json=req_payload,
                    ) as resp:
                        if resp.status_code in (500, 502, 503, 504, 429):
                            raise RuntimeError(f"Transient HTTP {resp.status_code}")

                        if resp.status_code >= 400:
                            raise ValueError(f"LLM API lỗi ({resp.status_code})")

                        ctype = resp.headers.get("content-type") or ""
                        if "application/json" in ctype and "event-stream" not in ctype:
                            raw_bytes = await resp.aread()
                            obj = json.loads(raw_bytes.decode(errors="replace"))
                            return obj["choices"][0]["message"]["content"]

                        chunks: list[str] = []
                        raw_lines: list[str] = []
                        async for line in resp.aiter_lines():
                            sline = line.strip()
                            if not sline:
                                continue
                            if not sline.startswith(("data:", ":")):
                                raw_lines.append(sline)
                            if sline.startswith("data:"):
                                dstr = sline[5:].strip()
                                if dstr == "[DONE]":
                                    break
                                try:
                                    ev = json.loads(dstr)
                                    if "error" in ev and ev["error"]:
                                        raise RuntimeError("Lỗi luồng dữ liệu NHUBCODE")
                                    choices = ev.get("choices") or []
                                    if choices:
                                        delta = choices[0].get("delta") or {}
                                        if delta.get("content"):
                                            chunks.append(delta["content"])
                                        elif (choices[0].get("message") or {}).get("content"):
                                            chunks.append(choices[0]["message"]["content"])
                                except RuntimeError:
                                    raise
                                except Exception:
                                    continue

                        if chunks:
                            return "".join(chunks)

                        # Fallback if body was plain JSON without content-type header
                        joined = "\n".join(raw_lines).strip()
                        if joined.startswith("{"):
                            obj = json.loads(joined)
                            return obj["choices"][0]["message"]["content"]
                        raise RuntimeError("Empty stream response from LLM")

            except ValueError:
                raise
            except Exception as exc:
                last_err = exc
                if attempt < 4:
                    await asyncio.sleep(2.2 * attempt)

    raise RuntimeError(f"Không thể kết nối LLM sau 4 lần thử: {last_err}")


async def check_llm_status() -> dict[str, Any]:
    settings = get_settings()
    local = settings.llm_provider == "ollama"
    result: dict[str, Any] = {
        "provider": settings.llm_provider,
        "configured": local or bool(settings.nhubcode_api_key),
        "base_url": settings.ollama_base_url if local else settings.nhubcode_base_url,
        "model": settings.llm_model,
        "quota_check_url": "" if local else settings.nhubcode_quota_url,
        "online": False,
        "available_models": [],
        "gemini_configured": bool(settings.gemini_api_key),
        "openai_configured": bool(settings.openai_api_key),
        "fal_configured": bool(settings.fal_key),
        "elevenlabs_configured": bool(settings.elevenlabs_api_key),
        "gemini_image_model": settings.gemini_image_model,
        "openai_image_model": settings.openai_image_model,
        "gemini_vision_model": settings.gemini_vision_model,
    }
    if local:
        try:
            async with httpx.AsyncClient(timeout=3.0, trust_env=False) as client:
                response = await client.get(settings.ollama_base_url + "/api/tags")
                response.raise_for_status()
                models = [m["name"] for m in response.json()["models"]]
                result["available_models"] = models
                model = settings.ollama_model
                result["online"] = model in models or f"{model}:latest" in models
                if not result["online"]:
                    result["error"] = f"Chưa có {model}"
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            result["error"] = "Chưa kết nối được Ollama"
        return result
    if not settings.nhubcode_api_key:
        return result

    headers = {
        "Authorization": f"Bearer {settings.nhubcode_api_key}",
        "User-Agent": "CineBoardStudio/1.0",
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.get(f"{settings.nhubcode_base_url}/models", headers=headers)
            if r.status_code == 200:
                models = [m.get("id") for m in r.json().get("data", []) if m.get("id")]
                result["online"] = True
                result["available_models"] = models
    except Exception as exc:
        result["error"] = str(exc)
    return result
