from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class WebSource(BaseModel):
    title: str = Field(max_length=200)
    url: str = Field(max_length=2048)
    snippet: str = Field(default="", max_length=1200)
    sourceName: str | None = Field(default=None, max_length=255)
    publishedAt: str | None = Field(default=None, max_length=100)


class AnswerFeedback(BaseModel):
    rating: Literal["helpful", "not_helpful"]
    reason: Literal["inaccurate", "outdated", "poor_sources", "other"] | None = None
    details: str = Field(default="", max_length=1000)
    submittedAt: datetime = Field(default_factory=utc_now)


class Message(BaseModel):
    id: str
    role: Literal["user", "assistant", "system"]
    content: str
    createdAt: datetime = Field(default_factory=utc_now)
    isStreaming: bool = False
    webSearchUsed: bool = False
    sources: list[WebSource] = Field(default_factory=list)
    retrievedAt: datetime | None = None
    feedback: AnswerFeedback | None = None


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
    regenerated: bool = False
    history: list[Message] = Field(default_factory=list)


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=12, max_length=128)


class UserLogin(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)
