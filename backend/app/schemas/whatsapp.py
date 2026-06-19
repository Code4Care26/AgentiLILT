from pydantic import BaseModel, Field


class WhatsAppMessageCreate(BaseModel):
    message: str = Field(min_length=1, max_length=4096)


class WhatsAppMessageRead(BaseModel):
    received: bool
    message: str
