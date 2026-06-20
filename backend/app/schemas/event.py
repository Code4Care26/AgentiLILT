import uuid
from datetime import datetime

from pydantic import BaseModel, Field, computed_field

from app.models.event import EventStatus


class EventCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str | None = None
    location: str = Field(min_length=2, max_length=255)
    starts_at: datetime
    ends_at: datetime
    slots_needed: int = Field(ge=1, le=500, default=1)
    status: EventStatus = EventStatus.draft


class EventUpdate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str | None = None
    location: str = Field(min_length=2, max_length=255)
    starts_at: datetime
    ends_at: datetime
    slots_needed: int = Field(ge=1, le=500, default=1)


class EventStatusUpdate(BaseModel):
    status: EventStatus


class EventRead(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    location: str
    starts_at: datetime
    ends_at: datetime
    slots_needed: int
    status: EventStatus
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def duration_hours(self) -> float:
        return round((self.ends_at - self.starts_at).total_seconds() / 3600, 2)

    model_config = {"from_attributes": True}
