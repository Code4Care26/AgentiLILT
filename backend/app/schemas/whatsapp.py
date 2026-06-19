from pydantic import BaseModel, Field


class WhatsAppMessageCreate(BaseModel):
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


class WhatsAppMessageRead(BaseModel):
    received: bool
    message: str
    meta_request: MetaWhatsAppDryRunRequest
