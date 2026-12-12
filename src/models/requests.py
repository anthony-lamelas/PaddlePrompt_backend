"""Request models for API endpoints."""

from typing import List, Dict, Optional
from pydantic import BaseModel, Field, validator

from ..config.globals import MAX_CONVERSATION_HISTORY

MAX_MESSAGE_CHARS = 8000
MAX_SESSION_ID_LENGTH = 128


class ConversationMessage(BaseModel):
    """Single message in conversation history."""
    role: str = Field(..., description="Role of the message sender (user or assistant)")
    content: str = Field(..., max_length=MAX_MESSAGE_CHARS, description="Content of the message")

    @validator("role")
    def validate_role(cls, v):
        if v not in ["user", "assistant"]:
            raise ValueError("Role must be either 'user' or 'assistant'")
        return v


class QueryRequest(BaseModel):
    """Request model for document query endpoint."""
    question: str = Field(..., min_length=1, max_length=5000, description="The question to query")
    session_id: Optional[str] = Field(default="default", max_length=MAX_SESSION_ID_LENGTH, description="Session ID for conversation tracking")
    conversation_history: Optional[List[ConversationMessage]] = Field(
        default_factory=list,
        description="Previous conversation messages"
    )

    @validator("question")
    def validate_question(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Question cannot be empty")
        
        word_count = len(v.split())
        if word_count > 500:
            raise ValueError(f"Question too long. Maximum 500 words. Current: {word_count}")
        return v

    @validator("conversation_history")
    def validate_conversation_history(cls, v):
        # Only the most recent messages are used; drop older ones
        if v is not None:
            return v[-MAX_CONVERSATION_HISTORY:]
        return v


class ClearSessionRequest(BaseModel):
    """Request model for clearing session endpoint."""
    session_id: Optional[str] = Field(default=None, max_length=MAX_SESSION_ID_LENGTH, description="Session ID to clear. If None, cleans up old sessions")
