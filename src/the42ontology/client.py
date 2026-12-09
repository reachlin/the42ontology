"""OpenAI-compatible chat client (Alibaba Cloud Qwen via MaaS endpoint)."""
from __future__ import annotations

from collections.abc import Iterator

from openai import OpenAI

from . import config


def make_client(model: str | None = None) -> OpenAI:
    key = config.api_key(model)
    if not key:
        raise SystemExit(
            "No API key found. Set ALI_DASHSCOPE_API_KEY / DEEPSEEK_API_KEY (or QIANWEN_API_KEY) in ~/.claude/.env"
        )
    return OpenAI(api_key=key, base_url=config.base_url(model))


def list_models(client: OpenAI) -> list[str]:
    resp = client.models.list()
    return sorted(m.id for m in resp.data)


def chat_stream(client: OpenAI, model: str, messages: list[dict]) -> Iterator[str]:
    stream = client.chat.completions.create(
        model=model, messages=messages, stream=True
    )
    for chunk in stream:
        if not chunk.choices:
            continue
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta
