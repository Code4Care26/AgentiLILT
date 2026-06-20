import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.invitation import InvitationResponse


class InvitationCreate(BaseModel):
    volunteer_ids: list[str] = Field(min_length=1)
    expires_in_hours: int | None = Field(default=None, ge=1, le=24 * 30)


class InvitationRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    volunteer_id: uuid.UUID
    response: InvitationResponse
    note: str | None
    responded_at: datetime | None
    expires_at: datetime
    signed_token: str
    response_url: str


class PublicInvitationRead(BaseModel):
    invitation_id: str
    event_title: str
    event_location: str
    event_starts_at: datetime
    event_ends_at: datetime
    volunteer_name: str
    response: InvitationResponse
    note: str | None
    expires_at: datetime


class InvitationReplyRequest(BaseModel):
    response: InvitationResponse
    note: str | None = Field(default=None, max_length=2000)


class InvitationStatusUpdate(BaseModel):
    response: InvitationResponse
