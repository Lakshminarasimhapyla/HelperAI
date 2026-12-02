import json
from collections.abc import AsyncIterator
from urllib.parse import urlparse

import httpx

from ..config import get_settings
from ..models import ChatRequest


SYSTEM_PROMPT = (
    "You are HelperAI, a concise and helpful AI assistant inside a modern chat UI. "
    "Use markdown when useful."
)


def sse(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


def provider_messages(request: ChatRequest) -> list[dict]:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *[
            {"role": message.role, "content": message.content}
            for message in request.history[-20:]
            if message.role in {"user", "assistant", "system"}
            and message.content.strip()
            and not message.isStreaming
        ],
    ]

    prompt = (
        f"Regenerate and improve this answer: {request.message}"
        if request.regenerated
        else request.message
    )
    messages.append({"role": "user", "content": prompt})
    return messages


async def stream_ollama(request: ChatRequest) -> AsyncIterator[str]:
    settings = get_settings()
    base_url = settings.ollama_url.rstrip("/")
    parsed = urlparse(base_url)
    hostname = (parsed.hostname or "").lower()

    if parsed.scheme not in {"http", "https"} or not hostname:
        raise RuntimeError("The configured Ollama URL is invalid")
    if parsed.username or parsed.password:
        raise RuntimeError("Ollama URLs must not contain credentials")
    if hostname not in settings.ollama_allowed_host_list:
        raise RuntimeError("The Ollama host is not allowlisted")

    model = request.model or settings.ollama_model
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
        async with client.stream(
            "POST",
            f"{base_url}/api/chat",
            json={
                "model": model,
                "stream": True,
                "messages": provider_messages(request),
            },
        ) as response:
            if response.status_code >= 400:
                raise RuntimeError(
                    f"Ollama returned {response.status_code}. "
                    f'Check that model "{model}" is installed.'
                )

            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                payload = json.loads(line)
                token = payload.get("message", {}).get("content", "")
                if token:
                    yield sse({"token": token})


async def stream_groq(request: ChatRequest) -> AsyncIterator[str]:
    settings = get_settings()
    if not settings.groq_api_key:
        raise RuntimeError("Missing GROQ_API_KEY environment variable.")

    model = request.model or settings.groq_model
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
        async with client.stream(
            "POST",
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.groq_api_key}"},
            json={
                "model": model,
                "messages": provider_messages(request),
                "temperature": 0.7,
                "stream": True,
            },
        ) as response:
            if response.status_code >= 400:
                body = await response.aread()
                raise RuntimeError(body.decode("utf-8", errors="replace"))

            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                payload = json.loads(data)
                token = payload.get("choices", [{}])[0].get("delta", {}).get("content", "")
                if token:
                    yield sse({"token": token})


async def stream_mock(request: ChatRequest) -> AsyncIterator[str]:
    prefix = "Regenerated response:\n\n" if request.regenerated else ""
    content = (
        prefix
        + "This is the **mock AI response**. "
        + f"I received your request: {request.message}"
    )
    for index in range(0, len(content), 12):
        yield sse({"token": content[index:index + 12]})
