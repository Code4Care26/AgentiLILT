import uuid

from pydantic import BaseModel, Field


class EventFinalVolunteerRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    volunteer_id: uuid.UUID

    model_config = {"from_attributes": True}


class EventFinalVolunteerUpdate(BaseModel):
    volunteer_ids: list[str] = Field(default_factory=list)
