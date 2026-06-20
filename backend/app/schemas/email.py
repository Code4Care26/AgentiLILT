from pydantic import BaseModel, EmailStr, Field


class EmailSendRequest(BaseModel):
    to: list[EmailStr] = Field(min_length=1, max_length=100)
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=20000)
    html: bool = False
    cc: list[EmailStr] = Field(default_factory=list, max_length=100)
    bcc: list[EmailStr] = Field(default_factory=list, max_length=100)


class EmailSendResult(BaseModel):
    sent: bool
    accepted: list[str]
    error: str | None = None
