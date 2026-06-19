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


class VolunteerRead(BaseModel):
    id: uuid.UUID
    full_name: str
    phone_e164: str
    email: str | None
    whatsapp_opt_in: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
