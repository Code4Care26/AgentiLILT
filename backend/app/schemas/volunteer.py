import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class VolunteerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    phone_e164: str = Field(min_length=8, max_length=32)
    email: str | None = None
    whatsapp_opt_in: bool = True


class ContactCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    phone: str = Field(min_length=8, max_length=32)
    email: str = Field(max_length=255)
    whatsapp_opt_in: bool = True


class VolunteerImportItem(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    phone_e164: str = Field(min_length=8, max_length=32)
    email: str | None = None
    whatsapp_opt_in: bool = True


class VolunteerImportRequest(BaseModel):
    volunteers: list[VolunteerImportItem] = Field(min_length=1, max_length=5000)


class VolunteerImportSkipped(BaseModel):
    index: int
    full_name: str
    phone_e164: str
    reason: str


class VolunteerRead(BaseModel):
    id: uuid.UUID
    full_name: str
    phone_e164: str
    email: str | None
    whatsapp_opt_in: bool
    assignment_count: int = 0
    volunteered_hours: float = 0
    last_event_title: str | None = None
    last_event_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class VolunteerImportResult(BaseModel):
    created: list[VolunteerRead]
    updated: list[VolunteerRead]
    skipped: list[VolunteerImportSkipped]


class VolunteerGroupSummary(BaseModel):
    event_id: uuid.UUID
    title: str
    location: str
    starts_at: datetime
    ends_at: datetime
    status: str
    participation_status: str | None = None
    slots_needed: int
    selected_count: int
    is_assignable: bool = True
    unavailable_reason: str | None = None


class VolunteerDetailRead(BaseModel):
    volunteer: VolunteerRead
    associated_groups: list[VolunteerGroupSummary]
    available_groups: list[VolunteerGroupSummary]


class VolunteerGroupAssignRequest(BaseModel):
    event_id: str
