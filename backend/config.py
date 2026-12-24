from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from dotenv import dotenv_values

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"
PROJECTS_DIR = ROOT_DIR / "projects"
FRONTEND_DIR = ROOT_DIR / "frontend"
RENDERER_DIR = ROOT_DIR / "renderer"
DOCS_DIR = ROOT_DIR / "docs"
VIDEO_TEMPLATE_DIR = ROOT_DIR / "video-template"
STYLE_PRESETS_DIR = ROOT_DIR / "style_presets"
MUSIC_LIBRARY_DIR = ROOT_DIR / "music_library"

_ENV_VALUES = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}

PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
VIDEO_TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
STYLE_PRESETS_DIR.mkdir(parents=True, exist_ok=True)
MUSIC_LIBRARY_DIR.mkdir(parents=True, exist_ok=True)


def find_executable(name: str, *candidates: str) -> str:
    """Resolve a system binary across Homebrew, Intel macOS and PATH installs."""
    found = shutil.which(name)
    if found:
        return found
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return name


FFMPEG_BIN = find_executable("ffmpeg", "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg")
FFPROBE_BIN = find_executable("ffprobe", "/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe")
CHROME_BIN = (
    os.getenv("CHROME_BIN")
    or _ENV_VALUES.get("CHROME_BIN")
    or find_executable(
        "chromium",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    )
)


@dataclass
class Settings:
    nhubcode_base_url: str
    nhubcode_model: str
    nhubcode_api_key: str
    nhubcode_quota_url: str
    gemini_api_key: str
    openai_api_key: str
    gemini_image_model: str
    openai_image_model: str
    gemini_vision_model: str
    fal_key: str
    freesound_api_key: str
    elevenlabs_api_key: str
    app_username: str
    app_password: str
    app_token: str
    allow_runtime_settings: bool
    remotion_concurrency: int
    asset_concurrency: int
    chrome_no_sandbox: bool
    llm_provider: str = "gemini"
    gemini_llm_model: str = "gemini-4-hydrogen"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:4b"

    @property
    def llm_model(self) -> str:
        if self.llm_provider == "gemini":
            return self.gemini_llm_model
        if self.llm_provider == "ollama":
            return self.ollama_model
        return self.nhubcode_model


def get_settings() -> Settings:
    vals = dotenv_values(ENV_PATH) if ENV_PATH.exists() else {}
    provider = (vals.get("LLM_PROVIDER") or os.getenv("LLM_PROVIDER") or "ollama").strip().lower()
    if provider not in {"gemini", "ollama", "nhubcode"}:
        raise ValueError("LLM_PROVIDER phải là gemini, ollama hoặc nhubcode.")
    return Settings(
        llm_provider=provider,
        gemini_llm_model=(vals.get("GEMINI_LLM_MODEL") or os.getenv("GEMINI_LLM_MODEL") or "gemini-4-hydrogen").strip(),
        ollama_base_url=(vals.get("OLLAMA_BASE_URL") or os.getenv("OLLAMA_BASE_URL") or "http://127.0.0.1:11434").strip().rstrip("/"),
        ollama_model=(vals.get("OLLAMA_MODEL") or os.getenv("OLLAMA_MODEL") or "qwen3:4b").strip(),
        nhubcode_base_url=(vals.get("NHUBCODE_BASE_URL") or os.getenv("NHUBCODE_BASE_URL") or "https://api.nhubcode.io.vn/v1").rstrip("/"),
        nhubcode_model=(vals.get("NHUBCODE_MODEL") or os.getenv("NHUBCODE_MODEL") or "claude-sonet-5.5-high").strip(),
        nhubcode_api_key=(vals.get("NHUBCODE_API_KEY") or os.getenv("NHUBCODE_API_KEY") or "").strip(),
        nhubcode_quota_url=(vals.get("NHUBCODE_QUOTA_URL") or os.getenv("NHUBCODE_QUOTA_URL") or "https://api.nhubcode.io.vn/check").strip(),
        gemini_api_key=(vals.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip(),
        openai_api_key=(vals.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY") or "").strip(),
        gemini_image_model=(vals.get("GEMINI_IMAGE_MODEL") or os.getenv("GEMINI_IMAGE_MODEL") or "gemini-3.1-flash-image").strip(),
        openai_image_model=(vals.get("OPENAI_IMAGE_MODEL") or os.getenv("OPENAI_IMAGE_MODEL") or "gpt-image-1").strip(),
        gemini_vision_model=(vals.get("GEMINI_VISION_MODEL") or os.getenv("GEMINI_VISION_MODEL") or "gemini-3-flash-preview").strip(),
        fal_key=(vals.get("FAL_KEY") or os.getenv("FAL_KEY") or "").strip(),
        freesound_api_key=(vals.get("FREESOUND_API_KEY") or os.getenv("FREESOUND_API_KEY") or "").strip(),
        elevenlabs_api_key=(vals.get("ELEVENLABS_API_KEY") or os.getenv("ELEVENLABS_API_KEY") or "").strip(),
        app_username=(vals.get("APP_USERNAME") or os.getenv("APP_USERNAME") or "").strip(),
        app_password=(vals.get("APP_PASSWORD") or os.getenv("APP_PASSWORD") or "").strip(),
        app_token=(vals.get("APP_TOKEN") or os.getenv("APP_TOKEN") or "").strip(),
        allow_runtime_settings=(vals.get("ALLOW_RUNTIME_SETTINGS") or os.getenv("ALLOW_RUNTIME_SETTINGS") or "false").strip().lower() in {"1", "true", "yes"},
        remotion_concurrency=max(1, int(vals.get("REMOTION_CONCURRENCY") or os.getenv("REMOTION_CONCURRENCY") or "1")),
        asset_concurrency=max(1, int(vals.get("ASSET_CONCURRENCY") or os.getenv("ASSET_CONCURRENCY") or "1")),
        chrome_no_sandbox=(vals.get("CHROME_NO_SANDBOX") or os.getenv("CHROME_NO_SANDBOX") or "false").strip().lower() in {"1", "true", "yes"},
    )


def update_env_settings(updates: dict[str, str]) -> Settings:
    allowed_keys = {
        "LLM_PROVIDER",
        "GEMINI_LLM_MODEL",
        "OLLAMA_MODEL",
        "NHUBCODE_BASE_URL",
        "NHUBCODE_MODEL",
        "NHUBCODE_API_KEY",
        "NHUBCODE_QUOTA_URL",
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "GEMINI_IMAGE_MODEL",
        "OPENAI_IMAGE_MODEL",
        "GEMINI_VISION_MODEL",
        "FAL_KEY",
        "FREESOUND_API_KEY",
        "ELEVENLABS_API_KEY",
    }
    existing_lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    seen: set[str] = set()
    new_lines: list[str] = []

    for line in existing_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            k, _ = stripped.split("=", 1)
            key = k.strip()
            if key in updates and key in allowed_keys:
                val = updates[key].strip()
                if val != "***KEEP***":
                    new_lines.append(f"{key}={val}")
                    seen.add(key)
                    continue
            seen.add(key)
        new_lines.append(line)

    for key, val in updates.items():
        if key in allowed_keys and key not in seen and val != "***KEEP***":
            new_lines.append(f"{key}={val.strip()}")

    ENV_PATH.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    return get_settings()
