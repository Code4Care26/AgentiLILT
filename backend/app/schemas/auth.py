from pydantic import BaseModel, EmailStr, Field


class StaffRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class StaffLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class StaffIdentity(BaseModel):
    id: str
    email: EmailStr
