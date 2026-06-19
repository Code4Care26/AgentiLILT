from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.models.staff_user import StaffUser
from app.models.volunteer import Volunteer
from app.schemas.volunteer import VolunteerCreate, VolunteerRead

router = APIRouter()


@router.post("", response_model=VolunteerRead, status_code=status.HTTP_201_CREATED)
def create_volunteer(
    payload: VolunteerCreate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> VolunteerRead:
    existing = db.scalar(select(Volunteer).where(Volunteer.phone_e164 == payload.phone_e164))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A volunteer with this phone number already exists.",
        )

    volunteer = Volunteer(
        full_name=payload.full_name,
        phone_e164=payload.phone_e164,
        email=payload.email,
        whatsapp_opt_in=payload.whatsapp_opt_in,
    )
    db.add(volunteer)
    db.commit()
    db.refresh(volunteer)
    return VolunteerRead.model_validate(volunteer)


@router.get("", response_model=list[VolunteerRead])
def list_volunteers(
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[VolunteerRead]:
    volunteers = db.scalars(select(Volunteer).order_by(Volunteer.created_at.desc())).all()
    return [VolunteerRead.model_validate(v) for v in volunteers]
