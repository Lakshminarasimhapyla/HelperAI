from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Message(BaseModel):
    id: str
    role: Literal["user", "assistant", "system"]
    content: str
    createdAt: datetime = Field(default_factory=utc_now)
    isStreaming: bool = False


class ChatCreate(BaseModel):
    title: str = "New conversation"


class ChatUpdate(BaseModel):
    title: str | None = None
    messages: list[Message] | None = None


class ChatDocument(BaseModel):
    id: str
    title: str
    messages: list[Message] = Field(default_factory=list)
    updatedAt: datetime = Field(default_factory=utc_now)


class ChatRequest(BaseModel):
    message: str
    provider: Literal["ollama", "groq", "mock"] = "ollama"
    model: str | None = None
    regenerated: bool = False
    history: list[Message] = Field(default_factory=list)


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=12, max_length=128)


class UserLogin(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)
