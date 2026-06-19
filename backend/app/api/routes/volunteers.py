from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.models.staff_user import StaffUser
from app.models.volunteer import Volunteer
from app.schemas.volunteer import (
    ContactCreate,
    VolunteerImportRequest,
    VolunteerImportResult,
    VolunteerImportSkipped,
    VolunteerRead,
)

router = APIRouter()


@router.post("", response_model=VolunteerRead, status_code=status.HTTP_201_CREATED)
def create_volunteer(
    payload: ContactCreate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> VolunteerRead:
    existing = db.scalar(select(Volunteer).where(Volunteer.phone_e164 == payload.phone))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A volunteer with this phone number already exists.",
        )

    volunteer = Volunteer(
        full_name=payload.name,
        phone_e164=payload.phone,
        email=payload.email or None,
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


@router.post("/import", response_model=VolunteerImportResult)
def import_volunteers(
    payload: VolunteerImportRequest,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> VolunteerImportResult:
    skipped: list[VolunteerImportSkipped] = []

    requested_phones = {item.phone_e164.strip() for item in payload.volunteers if item.phone_e164.strip()}
    existing_by_phone: dict[str, Volunteer] = {}
    if requested_phones:
        existing_models = db.scalars(select(Volunteer).where(Volunteer.phone_e164.in_(requested_phones))).all()
        existing_by_phone = {model.phone_e164: model for model in existing_models}

    seen_in_payload: set[str] = set()
    created_models: list[Volunteer] = []
    updated_models: list[Volunteer] = []

    for index, item in enumerate(payload.volunteers, start=1):
        full_name = item.full_name.strip()
        phone_e164 = item.phone_e164.strip()

        if not full_name or not phone_e164:
            skipped.append(
                VolunteerImportSkipped(
                    index=index,
                    full_name=full_name,
                    phone_e164=phone_e164,
                    reason="missing_required_fields",
                )
            )
            continue

        if phone_e164 in seen_in_payload:
            skipped.append(
                VolunteerImportSkipped(
                    index=index,
                    full_name=full_name,
                    phone_e164=phone_e164,
                    reason="duplicate_phone_in_file",
                )
            )
            continue

        existing = existing_by_phone.get(phone_e164)
        if existing:
            existing.full_name = full_name
            existing.email = item.email.strip() if item.email else None
            existing.whatsapp_opt_in = item.whatsapp_opt_in
            updated_models.append(existing)
            seen_in_payload.add(phone_e164)
            continue

        seen_in_payload.add(phone_e164)
        volunteer = Volunteer(
            full_name=full_name,
            phone_e164=phone_e164,
            email=item.email.strip() if item.email else None,
            whatsapp_opt_in=item.whatsapp_opt_in,
        )
        db.add(volunteer)
        created_models.append(volunteer)

    if created_models or updated_models:
        db.commit()
        for volunteer in created_models:
            db.refresh(volunteer)
        for volunteer in updated_models:
            db.refresh(volunteer)

    return VolunteerImportResult(
        created=[VolunteerRead.model_validate(v) for v in created_models],
        updated=[VolunteerRead.model_validate(v) for v in updated_models],
        skipped=skipped,
    )
