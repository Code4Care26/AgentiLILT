from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.core.security import create_access_token, hash_password, verify_password
from app.models.staff_user import StaffUser
from app.schemas.auth import (
    AccessTokenResponse,
    StaffAccountUpdateRequest,
    StaffIdentity,
    StaffLoginRequest,
    StaffProfile,
    StaffRegisterRequest,
)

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


@router.get("/me/profile", response_model=StaffProfile)
def read_current_staff_profile(staff: StaffUser = Depends(get_current_staff)) -> StaffProfile:
    return StaffProfile(
        id=str(staff.id),
        email=staff.email,
        is_active=staff.is_active,
        created_at=staff.created_at,
        updated_at=staff.updated_at,
    )


@router.get("/staff", response_model=list[StaffProfile])
def list_other_staff(
    staff: StaffUser = Depends(get_current_staff), db: Session = Depends(get_db)
) -> list[StaffProfile]:
    staff_members = db.scalars(
        select(StaffUser).where(StaffUser.id != staff.id).order_by(StaffUser.email)
    ).all()
    return [
        StaffProfile(
            id=str(staff_member.id),
            email=staff_member.email,
            is_active=staff_member.is_active,
            created_at=staff_member.created_at,
            updated_at=staff_member.updated_at,
        )
        for staff_member in staff_members
    ]


@router.patch("/me", response_model=StaffProfile)
def update_current_staff(
    payload: StaffAccountUpdateRequest,
    staff: StaffUser = Depends(get_current_staff),
    db: Session = Depends(get_db),
) -> StaffProfile:
    if not verify_password(payload.current_password, staff.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")

    identifier = payload.email.strip().lower() if payload.email is not None else None
    if payload.email is not None and not identifier:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username or email is required")

    if identifier and identifier != staff.email:
        existing_staff = db.scalar(select(StaffUser).where(StaffUser.email == identifier))
        if existing_staff:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username or email already in use")
        staff.email = identifier

    if payload.new_password:
        staff.password_hash = hash_password(payload.new_password)

    db.add(staff)
    db.commit()
    db.refresh(staff)

    return StaffProfile(
        id=str(staff.id),
        email=staff.email,
        is_active=staff.is_active,
        created_at=staff.created_at,
        updated_at=staff.updated_at,
    )
