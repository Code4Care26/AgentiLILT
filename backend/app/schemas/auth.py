from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class StaffRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class StaffLoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class StaffIdentity(BaseModel):
    id: str
    email: str


class StaffProfile(StaffIdentity):
    is_active: bool
    created_at: datetime
    updated_at: datetime


class StaffAccountUpdateRequest(BaseModel):
    email: str | None = Field(default=None, min_length=1, max_length=255)
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str | None = Field(default=None, min_length=8, max_length=128)


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: StaffIdentity
