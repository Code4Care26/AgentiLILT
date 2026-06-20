import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.config import settings
from app.core.database import get_db
from app.models.event import Event, EventStatus
from app.models.event_assignment import EventAssignment
from app.models.invitation import Invitation, InvitationResponse
from app.models.staff_user import StaffUser
from app.models.volunteer import Volunteer
from app.schemas.volunteer import (
    ContactCreate,
    VolunteerCreate,
    VolunteerDetailRead,
    VolunteerGroupAssignRequest,
    VolunteerGroupSummary,
    VolunteerImportRequest,
    VolunteerImportResult,
    VolunteerImportSkipped,
    VolunteerRead,
)

router = APIRouter()


def _empty_volunteer_stats(
    volunteer_ids: list[uuid.UUID],
) -> dict[uuid.UUID, dict[str, object]]:
    return {
        volunteer_id: {
            "assignment_count": 0,
            "volunteered_hours": 0.0,
            "last_event_title": None,
            "last_event_at": None,
        }
        for volunteer_id in volunteer_ids
    }


def _get_volunteer_stats(
    db: Session, volunteer_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[str, object]]:
    stats_by_volunteer = _empty_volunteer_stats(volunteer_ids)
    if not volunteer_ids:
        return stats_by_volunteer

    staffed_rows = db.execute(
        select(
            Invitation.volunteer_id,
            Event.title,
            Event.starts_at,
            Event.ends_at,
            Event.status,
        )
        .join(Event, Event.id == Invitation.event_id)
        .where(
            Invitation.volunteer_id.in_(volunteer_ids),
            Invitation.is_staffed.is_(True),
        )
    ).all()

    for volunteer_id, event_title, starts_at, ends_at, event_status in staffed_rows:
        stats = stats_by_volunteer[volunteer_id]
        stats["assignment_count"] = int(stats["assignment_count"]) + 1
        if event_status == EventStatus.completed:
            stats["volunteered_hours"] = float(stats["volunteered_hours"]) + max(
                (ends_at - starts_at).total_seconds() / 3600,
                0,
            )
        last_event_at = stats["last_event_at"]
        if last_event_at is None or starts_at > last_event_at:
            stats["last_event_title"] = event_title
            stats["last_event_at"] = starts_at

    for stats in stats_by_volunteer.values():
        stats["volunteered_hours"] = round(float(stats["volunteered_hours"]), 1)

    return stats_by_volunteer


def _apply_volunteer_stats(
    volunteer_read: VolunteerRead, stats: dict[str, object]
) -> VolunteerRead:
    volunteer_read.assignment_count = int(stats["assignment_count"])
    volunteer_read.volunteered_hours = float(stats["volunteered_hours"])
    volunteer_read.last_event_title = (
        stats["last_event_title"]
        if isinstance(stats["last_event_title"], str)
        else None
    )
    volunteer_read.last_event_at = stats["last_event_at"]
    return volunteer_read


def _parse_volunteer_id(volunteer_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(volunteer_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid volunteer id",
        ) from exc


def _parse_event_id(event_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(event_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid event id"
        ) from exc


def _build_volunteer_detail(db: Session, volunteer: Volunteer) -> VolunteerDetailRead:
    all_events = db.scalars(select(Event).order_by(Event.starts_at.desc())).all()
    selected_counts = {
        event_id: count
        for event_id, count in db.execute(
            select(Invitation.event_id, func.count(Invitation.id))
            .where(Invitation.is_staffed.is_(True))
            .group_by(Invitation.event_id)
        ).all()
    }

    associated_invitations = db.scalars(
        select(Invitation).where(
            Invitation.volunteer_id == volunteer.id,
            (Invitation.response == InvitationResponse.accepted)
            | (Invitation.is_staffed.is_(True)),
        )
    ).all()
    associated_status_by_event_id = {
        invitation.event_id: "staff" if invitation.is_staffed else "available"
        for invitation in associated_invitations
    }
    associated_events = [
        event for event in all_events if event.id in associated_status_by_event_id
    ]

    associated_groups: list[VolunteerGroupSummary] = []
    available_groups: list[VolunteerGroupSummary] = []
    for event in all_events:
        selected_count = int(selected_counts.get(event.id, 0))
        is_full = selected_count >= event.slots_needed
        has_time_conflict = any(
            assigned_event.id != event.id
            and event.starts_at < assigned_event.ends_at
            and event.ends_at > assigned_event.starts_at
            for assigned_event in associated_events
        )
        unavailable_reason = None
        if is_full:
            unavailable_reason = "Evento pieno"
        elif has_time_conflict:
            unavailable_reason = "Orario gia occupato"

        summary = VolunteerGroupSummary(
            event_id=event.id,
            title=event.title,
            location=event.location,
            starts_at=event.starts_at,
            ends_at=event.ends_at,
            status=event.status.value,
            participation_status=associated_status_by_event_id.get(event.id),
            slots_needed=event.slots_needed,
            selected_count=selected_count,
            is_assignable=unavailable_reason is None,
            unavailable_reason=unavailable_reason,
        )
        if event.id in associated_status_by_event_id:
            associated_groups.append(summary)
        else:
            available_groups.append(summary)

    volunteer_stats = _get_volunteer_stats(db, [volunteer.id])[volunteer.id]

    return VolunteerDetailRead(
        volunteer=_apply_volunteer_stats(
            VolunteerRead.model_validate(volunteer), volunteer_stats
        ),
        associated_groups=associated_groups,
        available_groups=available_groups,
    )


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


@router.put("/{volunteer_id}", response_model=VolunteerRead)
def update_volunteer(
    volunteer_id: str,
    payload: ContactCreate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> VolunteerRead:
    volunteer_uuid = _parse_volunteer_id(volunteer_id)
    volunteer = db.get(Volunteer, volunteer_uuid)
    if volunteer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Volunteer not found"
        )

    existing = db.scalar(
        select(Volunteer).where(
            Volunteer.phone_e164 == payload.phone, Volunteer.id != volunteer_uuid
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A volunteer with this phone number already exists.",
        )

    volunteer.full_name = payload.name
    volunteer.phone_e164 = payload.phone
    volunteer.email = payload.email or None
    volunteer.whatsapp_opt_in = payload.whatsapp_opt_in

    db.commit()
    db.refresh(volunteer)
    return VolunteerRead.model_validate(volunteer)


@router.get("", response_model=list[VolunteerRead])
def list_volunteers(
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[VolunteerRead]:
    volunteers = db.scalars(
        select(Volunteer).order_by(Volunteer.created_at.desc())
    ).all()
    volunteer_ids = [volunteer.id for volunteer in volunteers]
    assignment_stats = _get_volunteer_stats(db, volunteer_ids)

    result: list[VolunteerRead] = []
    for volunteer in volunteers:
        stats = assignment_stats.get(
            volunteer.id,
            {
                "assignment_count": 0,
                "volunteered_hours": 0.0,
                "last_event_title": None,
                "last_event_at": None,
            },
        )
        result.append(
            _apply_volunteer_stats(VolunteerRead.model_validate(volunteer), stats)
        )

    return result


@router.get("/{volunteer_id}/detail", response_model=VolunteerDetailRead)
def get_volunteer_detail(
    volunteer_id: str,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> VolunteerDetailRead:
    parsed_volunteer_id = _parse_volunteer_id(volunteer_id)
    volunteer = db.get(Volunteer, parsed_volunteer_id)
    if not volunteer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Volunteer not found"
        )

    return _build_volunteer_detail(db, volunteer)


@router.post("/{volunteer_id}/groups", response_model=VolunteerDetailRead)
def assign_group_to_volunteer(
    volunteer_id: str,
    payload: VolunteerGroupAssignRequest,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> VolunteerDetailRead:
    parsed_volunteer_id = _parse_volunteer_id(volunteer_id)
    parsed_event_id = _parse_event_id(payload.event_id)

    volunteer = db.get(Volunteer, parsed_volunteer_id)
    if not volunteer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Volunteer not found"
        )

    event = db.get(Event, parsed_event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )

    existing_invitation = db.scalar(
        select(Invitation).where(
            Invitation.event_id == event.id,
            Invitation.volunteer_id == volunteer.id,
        )
    )
    if existing_invitation and (
        existing_invitation.response == InvitationResponse.accepted
        or existing_invitation.is_staffed
    ):
        return _build_volunteer_detail(db, volunteer)

    selected_count = db.scalar(
        select(func.count(Invitation.id)).where(
            Invitation.event_id == event.id,
            Invitation.is_staffed.is_(True),
        )
    )
    if (selected_count or 0) >= event.slots_needed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="L'evento selezionato e gia pieno",
        )

    conflicting_event = db.scalar(
        select(Event)
        .join(Invitation, Invitation.event_id == Event.id)
        .where(
            Invitation.volunteer_id == volunteer.id,
            (Invitation.response == InvitationResponse.accepted)
            | (Invitation.is_staffed.is_(True)),
            Event.id != event.id,
            Event.starts_at < event.ends_at,
            Event.ends_at > event.starts_at,
        )
    )
    if conflicting_event:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Il contatto e gia associato a un altro evento nello stesso orario",
        )

    if existing_invitation:
        existing_invitation.response = InvitationResponse.accepted
        existing_invitation.is_staffed = False
        existing_invitation.responded_at = datetime.now(UTC)
        db.add(existing_invitation)
    else:
        invitation = Invitation(
            event_id=event.id,
            volunteer_id=volunteer.id,
            token_nonce=uuid.uuid4().hex,
            response=InvitationResponse.accepted,
            responded_at=datetime.now(UTC),
            expires_at=datetime.now(UTC)
            + timedelta(hours=settings.invitation_token_ttl_hours),
        )
        db.add(invitation)
    db.commit()

    return _build_volunteer_detail(db, volunteer)


@router.post("/import", response_model=VolunteerImportResult)
def import_volunteers(
    payload: VolunteerImportRequest,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> VolunteerImportResult:
    skipped: list[VolunteerImportSkipped] = []

    requested_phones = {
        item.phone_e164.strip()
        for item in payload.volunteers
        if item.phone_e164.strip()
    }
    existing_by_phone: dict[str, Volunteer] = {}
    if requested_phones:
        existing_models = db.scalars(
            select(Volunteer).where(Volunteer.phone_e164.in_(requested_phones))
        ).all()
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
