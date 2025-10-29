"""Response models for API endpoints."""

from typing import List, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response model for health check endpoint."""
    status: str = Field(..., description="Health status")
    message: str = Field(..., description="Status message")


class QueryResponse(BaseModel):
    """Response model for successful query."""
    answer: str = Field(..., description="The answer to the question")
    status: str = Field(default="success", description="Response status")


class ErrorResponse(BaseModel):
    """Response model for errors."""
    error: str = Field(..., description="Error message")
    status: str = Field(default="error", description="Response status")


class SessionsInfoResponse(BaseModel):
    """Response model for sessions info endpoint."""
    active_sessions: int = Field(..., description="Number of active sessions")
    session_ids: List[str] = Field(..., description="List of session IDs (max 10)")
    status: str = Field(default="success", description="Response status")


class ClearSessionResponse(BaseModel):
    """Response model for clear session endpoint."""
    message: str = Field(..., description="Result message")
    status: str = Field(default="success", description="Response status")
