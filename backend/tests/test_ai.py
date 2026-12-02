import asyncio
import json

from app.models import ChatRequest, Message
from app.services.ai import provider_messages, stream_mock


def test_provider_messages_includes_recent_conversation_context():
    request = ChatRequest(
        message="What was my first question?",
        provider="mock",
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


def test_mock_stream_emits_parseable_sse():
    request = ChatRequest(message="Hello", provider="mock")

    chunks = asyncio.run(collect(stream_mock(request)))

    assert chunks
    for chunk in chunks:
        assert chunk.startswith("data: ")
        payload = json.loads(chunk.removeprefix("data: ").strip())
        assert payload["token"]


async def collect(stream):
    return [chunk async for chunk in stream]
