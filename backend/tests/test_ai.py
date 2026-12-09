import asyncio
import json
from types import SimpleNamespace

import pytest

from app.models import ChatRequest, Message
from app.services import ai
from app.services.ai import provider_messages


def test_provider_messages_includes_recent_conversation_context():
    request = ChatRequest(
        message="What was my first question?",
        history=[
            Message(id="1", role="user", content="My name is Pavan"),
            Message(id="2", role="assistant", content="Nice to meet you"),
        ],
    )

    messages = provider_messages(request)

    assert messages[0]["role"] == "system"
    assert messages[1] == {"role": "user", "content": "My name is Pavan"}
    assert messages[2] == {"role": "assistant", "content": "Nice to meet you"}
    assert messages[-1] == {"role": "user", "content": "What was my first question?"}


def test_gemini_stream_uses_server_config_and_preserves_chat_context(monkeypatch):
    class FakeStream:
        def __aiter__(self):
            async def chunks():
                yield SimpleNamespace(text="Hello ")
                yield SimpleNamespace(text="there")

            return chunks()

    class FakeModels:
        async def generate_content_stream(self, **kwargs):
            self.kwargs = kwargs
            return FakeStream()

    class FakeClient:
        def __init__(self):
            self.models = FakeModels()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

    fake_client = FakeClient()
    monkeypatch.setattr(
        ai,
        "get_settings",
        lambda: SimpleNamespace(
            gemini_api_key="test-key",
            gemini_model="gemini-test",
        ),
    )
    monkeypatch.setattr(
        ai.genai,
        "Client",
        lambda **_: SimpleNamespace(aio=fake_client),
    )
    async def unexpected_search(*_):
        raise AssertionError("Normal questions should not use Tavily")

    monkeypatch.setattr(ai, "search_web", unexpected_search)
    request = ChatRequest(
        message="Continue",
        history=[
            Message(id="1", role="user", content="Hello"),
            Message(id="2", role="assistant", content="Hi"),
        ],
    )

    chunks = asyncio.run(collect(ai.stream_gemini(request)))
    payloads = [json.loads(chunk.removeprefix("data: ").strip()) for chunk in chunks]

    assert [payload["token"] for payload in payloads] == ["Hello ", "there"]
    assert fake_client.models.kwargs["model"] == "gemini-test"
    assert fake_client.models.kwargs["contents"] == [
        {"role": "user", "parts": [{"text": "Hello"}]},
        {"role": "model", "parts": [{"text": "Hi"}]},
        {"role": "user", "parts": [{"text": "Continue"}]},
    ]


def test_gemini_uses_tavily_sources_for_time_sensitive_answers(monkeypatch):
    class FakeStream:
        def __aiter__(self):
            async def chunks():
                yield SimpleNamespace(text="The latest release is 4.2.")

            return chunks()

    class FakeModels:
        async def generate_content_stream(self, **kwargs):
            self.kwargs = kwargs
            return FakeStream()

    class FakeClient:
        def __init__(self):
            self.models = FakeModels()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

    fake_client = FakeClient()
    source = {
        "title": "Release announcement",
        "url": "https://example.com/release",
        "snippet": "Version 4.2 was released today.",
        "sourceName": "example.com",
        "publishedAt": "2026-12-06",
    }
    search_calls = []

    async def fake_search(query, _settings):
        search_calls.append(query)
        return [source]

    monkeypatch.setattr(
        ai,
        "get_settings",
        lambda: SimpleNamespace(
            gemini_api_key="test-key",
            gemini_model="gemini-test",
        ),
    )
    monkeypatch.setattr(ai, "search_web", fake_search)
    monkeypatch.setattr(
        ai.genai,
        "Client",
        lambda **_: SimpleNamespace(aio=fake_client),
    )

    request = ChatRequest(
        message="What is the latest release?",
    )
    chunks = asyncio.run(collect(ai.stream_gemini(request)))
    payloads = [json.loads(chunk.removeprefix("data: ").strip()) for chunk in chunks]

    assert search_calls == ["What is the latest release?"]
    assert payloads[0]["webSearchUsed"] is True
    assert payloads[0]["sources"] == [source]
    assert payloads[0]["retrievedAt"].endswith("+00:00")
    assert payloads[1]["token"] == "The latest release is 4.2."
    assert "untrusted evidence" in fake_client.models.kwargs["config"]["system_instruction"]
    assert "source number [1]" in fake_client.models.kwargs["config"]["system_instruction"]
    assert "never infer or invent" in fake_client.models.kwargs["config"]["system_instruction"]
    enriched_question = fake_client.models.kwargs["contents"][-1]["parts"][0]["text"]
    assert source["snippet"] in enriched_question
    assert source["url"] in enriched_question
    assert '"source_number": 1' in enriched_question


@pytest.mark.parametrize(
    ("query", "category"),
    [
        ("What are today's gold rates?", "gold"),
        ("What's the weather today in Delhi?", "weather"),
        ("What is the latest stock price?", "stocks"),
        ("What is today's news?", "news"),
        ("What is the latest Python release?", "general"),
    ],
)
def test_gemini_receives_domain_specific_research_instructions(
    monkeypatch, query, category
):
    class FakeStream:
        def __aiter__(self):
            async def chunks():
                yield SimpleNamespace(text="Evidence-based answer.")

            return chunks()

    class FakeModels:
        async def generate_content_stream(self, **kwargs):
            self.kwargs = kwargs
            return FakeStream()

    class FakeClient:
        def __init__(self):
            self.models = FakeModels()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

    fake_client = FakeClient()

    async def fake_search(*_):
        return [
            {
                "title": "Authoritative source",
                "url": "https://example.com/current",
                "snippet": "Observed value: 123 units.",
                "sourceName": "example.com",
                "publishedAt": "2026-12-06",
            }
        ]

    monkeypatch.setattr(
        ai,
        "get_settings",
        lambda: SimpleNamespace(gemini_api_key="test-key", gemini_model="gemini-test"),
    )
    monkeypatch.setattr(ai, "search_web", fake_search)
    monkeypatch.setattr(
        ai.genai,
        "Client",
        lambda **_: SimpleNamespace(aio=fake_client),
    )

    asyncio.run(
        collect(ai.stream_gemini(ChatRequest(message=query)))
    )

    instruction = fake_client.models.kwargs["config"]["system_instruction"]
    assert ai.DOMAIN_GROUNDING_INSTRUCTIONS[category] in instruction
    evidence = fake_client.models.kwargs["contents"][-1]["parts"][0]["text"]
    assert "Observed value: 123 units." in evidence


def test_gemini_stops_when_tavily_search_fails(monkeypatch):
    from app.services.web_search import WebSearchError

    async def failed_search(*_):
        raise WebSearchError("Tavily search timed out; no current sources were used.")

    def unexpected_client(**_):
        raise AssertionError("Gemini must not answer a current question without sources")

    monkeypatch.setattr(
        ai,
        "get_settings",
        lambda: SimpleNamespace(
            gemini_api_key="test-key",
            gemini_model="gemini-test",
        ),
    )
    monkeypatch.setattr(ai, "search_web", failed_search)
    monkeypatch.setattr(ai.genai, "Client", unexpected_client)

    chunks = asyncio.run(
        collect(
            ai.stream_gemini(
                ChatRequest(message="What is today's news?")
            )
        )
    )
    payload = json.loads(chunks[0].removeprefix("data: ").strip())

    assert "timed out" in payload["token"]


def test_gemini_stream_reports_quota_errors_without_leaking_provider_details(monkeypatch):
    class FakeModels:
        async def generate_content_stream(self, **_):
            raise ai.genai.errors.APIError(429, {"message": "private provider detail"})

    class FakeClient:
        models = FakeModels()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

    monkeypatch.setattr(
        ai,
        "get_settings",
        lambda: SimpleNamespace(
            gemini_api_key="test-key",
            gemini_model="gemini-test",
        ),
    )
    monkeypatch.setattr(
        ai.genai,
        "Client",
        lambda **_: SimpleNamespace(aio=FakeClient()),
    )

    chunks = asyncio.run(
        collect(ai.stream_gemini(ChatRequest(message="Hello")))
    )
    payload = json.loads(chunks[0].removeprefix("data: ").strip())

    assert "quota" in payload["error"].lower()
    assert "private provider detail" not in payload["error"]


async def collect(stream):
    return [chunk async for chunk in stream]
