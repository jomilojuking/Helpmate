from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    message: str = Field(max_length=2000)
    session_id: Optional[str] = None
    profile: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("message")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("message must not be empty")
        return v


class Source(BaseModel):
    title: str
    url: Optional[str] = None
    verified: bool = False            # pulled from an official morgan.edu page
    fetched_at: Optional[str] = None  # when that page was last read


class ChatResponse(BaseModel):
    session_id: str
    agent: str
    confidence: float
    answer: str
    sources: List[Source] = []
    disclaimer: str


class FeedbackRequest(BaseModel):
    session_id: str
    rating: int = Field(ge=1, le=5)
    helpful: Optional[bool] = None
    comment: Optional[str] = Field(default=None, max_length=1000)


class AgentInfo(BaseModel):
    name: str
    description: str
