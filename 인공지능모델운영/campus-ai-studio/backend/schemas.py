from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictBool, StringConstraints


Identifier = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=160)]
CommentText = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=4000)]
Locale = Literal['ko', 'ru']
LEGACY_TONES = {'дружелюбный': 'friendly', 'профессиональный': 'professional', 'краткий': 'concise'}


def normalize_tone(value):
    return LEGACY_TONES.get(value, value) if isinstance(value, str) else value


Tone = Annotated[Literal['friendly', 'professional', 'concise'], BeforeValidator(normalize_tone)]
CommentStatus = Literal['pending', 'processing', 'completed', 'failed', 'skipped']


class IncomingComment(BaseModel):
    comment_id: Identifier
    post_id: Identifier
    author: Identifier
    content: CommentText
    platform: Identifier | None = None
    created_at: datetime | None = None


class ToolCall(BaseModel):
    id: str
    name: str
    query: str
    result: str


class Comment(IncomingComment):
    received_at: datetime
    status: CommentStatus
    attempt: int = 1
    started_at: datetime | None = None
    processed_at: datetime | None = None
    draft: str | None = None
    model: str | None = None
    error_code: str | None = None
    error: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)


class WebhookReceipt(BaseModel):
    accepted: bool = True
    comment_id: str
    status: CommentStatus
    duplicate: bool


class RetryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    failed_attempt: Annotated[int, Field(strict=True, ge=1)]


class DemoCase(BaseModel):
    post_id: str
    author: str
    content: str
    faq: str


class ReplySettings(BaseModel):
    model_config = ConfigDict(extra='forbid')

    auto_reply: StrictBool = True
    tone: Tone = 'friendly'
