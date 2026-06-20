import uuid
from typing import Any

from pydantic import BaseModel, Field


class WhatsAppRecipientInfo(BaseModel):
    to: str = Field(min_length=8, max_length=32)
    volunteer_id: uuid.UUID
    recipient_name: str = Field(min_length=1, max_length=255)


class WhatsAppMessageCreate(WhatsAppRecipientInfo):
    message: str = Field(min_length=1, max_length=4096)


class WhatsAppBulkMessagesCreate(BaseModel):
    event_id: str | None = None
    event_name: str | None = None
    kind: str = "custom"
    message: str = Field(min_length=1, max_length=4096)
    recipients: list[WhatsAppRecipientInfo] = Field(min_length=1, max_length=500)


class MetaWhatsAppTextPayload(BaseModel):
    body: str


class MetaWhatsAppMessagePayload(BaseModel):
    messaging_product: str
    to: str
    type: str
    text: MetaWhatsAppTextPayload


class MetaWhatsAppApiRequest(BaseModel):
    method: str
    url: str
    payload: MetaWhatsAppMessagePayload


class MetaWhatsAppApiResponse(BaseModel):
    status_code: int
    ok: bool
    body: dict[str, Any] | str | None


class WhatsAppMessageRead(BaseModel):
    received: bool
    message: str
    meta_request: MetaWhatsAppApiRequest
    meta_response: MetaWhatsAppApiResponse


class WhatsAppMessagesRead(BaseModel):
    messages: list[WhatsAppMessageRead]
