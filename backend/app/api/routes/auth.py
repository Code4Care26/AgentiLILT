from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models.staff_user import StaffUser
from app.schemas.auth import AccessTokenResponse, StaffIdentity, StaffLoginRequest, StaffRegisterRequest

router = APIRouter()


@router.post("/register-first-staff", response_model=StaffIdentity, status_code=status.HTTP_201_CREATED)
def register_first_staff(payload: StaffRegisterRequest, db: Session = Depends(get_db)) -> StaffIdentity:
    staff_count = db.scalar(select(StaffUser).limit(1))
    if staff_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="First staff user already registered. Use authenticated flows for new users.",
        )

    staff = StaffUser(email=payload.email.lower(), password_hash=hash_password(payload.password))
    db.add(staff)
    db.commit()
    db.refresh(staff)
    return StaffIdentity(id=str(staff.id), email=staff.email)


@router.post("/login", response_model=AccessTokenResponse)
def login_staff(payload: StaffLoginRequest, db: Session = Depends(get_db)) -> AccessTokenResponse:
    staff = db.scalar(select(StaffUser).where(StaffUser.email == payload.email.lower()))
    if not staff or not verify_password(payload.password, staff.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    return AccessTokenResponse(
        access_token=create_access_token(subject=str(staff.id)),
        user=StaffIdentity(id=str(staff.id), email=staff.email),
    )


@router.get("/me", response_model=StaffIdentity)
def read_current_staff(staff: StaffUser = Depends(get_current_staff)) -> StaffIdentity:
    return StaffIdentity(id=str(staff.id), email=staff.email)
