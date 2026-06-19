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


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: StaffIdentity
