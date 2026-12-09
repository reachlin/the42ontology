"""Configuration for the42ontology CLI."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Secrets live in the user's Claude env file (~/.claude/.env).
load_dotenv(os.path.expanduser("~/.claude/.env"))

# Provider presets (both OpenAI-compatible endpoints).
DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
QWEN_BASE_URL = "https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1"
DEEPSEEK_MODEL = "deepseek-chat"
QWEN_MODEL = "qwen3.7-plus"

# Candidate env var names for API keys, in priority order.
_KEY_ENV_VARS = ("ALI_DASHSCOPE_API_KEY", "QIANWEN_API_KEY", "DASHSCOPE_API_KEY", "DEEPSEEK_API_KEY")


def default_provider() -> str:
    return os.environ.get("THE42_PROVIDER", "deepseek")


def provider_for(model: str | None) -> str:
    """Infer provider ('deepseek' | 'qwen') from the model name, else the default."""
    if model:
        m = model.lower()
        if m.startswith("deepseek"):
            return "deepseek"
        if m.startswith(("qwen", "glm")):
            return "qwen"
    return default_provider()


def base_url(model: str | None = None) -> str:
    if provider_for(model) == "deepseek":
        return os.environ.get("DEEPSEEK_BASE_URL", DEEPSEEK_BASE_URL)
    return os.environ.get("QIANWEN_BASE_URL", QWEN_BASE_URL)


def default_model() -> str:
    if default_provider() == "deepseek":
        return os.environ.get("DEEPSEEK_MODEL", DEEPSEEK_MODEL)
    return os.environ.get("QIANWEN_MODEL", QWEN_MODEL)


def api_key(model: str | None = None) -> str | None:
    # DeepSeek models use the DeepSeek key against DeepSeek's endpoint.
    if provider_for(model) == "deepseek":
        value = os.environ.get("DEEPSEEK_API_KEY")
        if value:
            return value
    for var in _KEY_ENV_VARS:
        value = os.environ.get(var)
        if value:
            return value
    return None


def default_storage() -> Path | None:
    """Default ontology storage from THE42_STORAGE, if set."""
    value = os.environ.get("THE42_STORAGE")
    return Path(value).expanduser() if value else None


def data_dir() -> Path:
    return Path(os.environ.get("THE42_HOME", "~/.the42ontology")).expanduser()


def sessions_dir() -> Path:
    d = data_dir() / "sessions"
    d.mkdir(parents=True, exist_ok=True)
    return d
