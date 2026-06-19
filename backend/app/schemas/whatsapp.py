from typing import Any

from pydantic import BaseModel, Field


class WhatsAppMessageCreate(BaseModel):
    to: str = Field(min_length=8, max_length=32)
    message: str = Field(min_length=1, max_length=4096)


class MetaWhatsAppTextPayload(BaseModel):
    body: str


class MetaWhatsAppMessagePayload(BaseModel):
    messaging_product: str
    to: str
    type: str
    text: MetaWhatsAppTextPayload


class MetaWhatsAppDryRunRequest(BaseModel):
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
    meta_request: MetaWhatsAppDryRunRequest
    meta_response: MetaWhatsAppApiResponse
