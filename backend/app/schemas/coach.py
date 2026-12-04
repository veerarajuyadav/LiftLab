from typing import Optional

from pydantic import BaseModel, Field


class CoachConversationCreate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)


class CoachMessageCreate(BaseModel):
    conversation_id: Optional[int] = None
    content: str = Field(min_length=1, max_length=10000)


class CoachDecisionStatusUpdate(BaseModel):
    status: str
