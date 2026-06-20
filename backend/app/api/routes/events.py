import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.models.event import Event, EventStatus
from app.models.invitation import Invitation, InvitationResponse
from app.models.message_log import MessageLog
from app.models.staff_user import StaffUser
from app.schemas.event import EventCreate, EventRead, EventStatusUpdate, EventUpdate
from app.schemas.event_final_volunteer import (
    EventFinalVolunteerRead,
    EventFinalVolunteerUpdate,
)
from app.schemas.message_log import MessageLogRead

router = APIRouter()


def _parse_event_id(event_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(event_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid event id"
        ) from exc


def _get_event_or_404(db: Session, event_id: uuid.UUID) -> Event:
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )
    return event


def _complete_past_open_events(db: Session) -> None:
    past_open_events = db.scalars(
        select(Event).where(
            Event.status == EventStatus.open,
            Event.ends_at < datetime.now(UTC),
        )
    ).all()
    if not past_open_events:
        return

    for event in past_open_events:
        event.status = EventStatus.completed
        db.add(event)
    db.commit()


@router.post("", response_model=EventRead, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> EventRead:
    if payload.ends_at <= payload.starts_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Event end time must be after start time.",
        )

    event = Event(
        title=payload.title,
        description=payload.description,
        location=payload.location,
        starts_at=payload.starts_at,
        ends_at=payload.ends_at,
        slots_needed=payload.slots_needed,
        status=payload.status,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return EventRead.model_validate(event)


@router.get("", response_model=list[EventRead])
def list_events(
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[EventRead]:
    _complete_past_open_events(db)
    events = db.scalars(select(Event).order_by(Event.starts_at.desc())).all()
    return [EventRead.model_validate(e) for e in events]


@router.get("/{event_id}", response_model=EventRead)
def get_event(
    event_id: str,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> EventRead:
    parsed_event_id = _parse_event_id(event_id)
    _complete_past_open_events(db)
    event = _get_event_or_404(db, parsed_event_id)
    return EventRead.model_validate(event)


@router.patch("/{event_id}", response_model=EventRead)
def update_event(
    event_id: str,
    payload: EventUpdate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> EventRead:
    parsed_event_id = _parse_event_id(event_id)
    _complete_past_open_events(db)
    event = _get_event_or_404(db, parsed_event_id)

    if event.status != EventStatus.draft:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft events can be edited.",
        )

    if payload.ends_at <= payload.starts_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Event end time must be after start time.",
        )

    event.title = payload.title
    event.description = payload.description
    event.location = payload.location
    event.starts_at = payload.starts_at
    event.ends_at = payload.ends_at
    event.slots_needed = payload.slots_needed

    db.add(event)
    db.commit()
    db.refresh(event)
    return EventRead.model_validate(event)


@router.patch("/{event_id}/status", response_model=EventRead)
def update_event_status(
    event_id: str,
    payload: EventStatusUpdate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> EventRead:
    parsed_event_id = _parse_event_id(event_id)
    _complete_past_open_events(db)
    event = _get_event_or_404(db, parsed_event_id)
    if payload.status != EventStatus.open:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only opening an event is supported.",
        )
    if event.status != EventStatus.draft:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft events can be opened.",
        )

    staffed_total = (
        db.scalar(
            select(func.count(Invitation.id)).where(
                Invitation.event_id == event.id,
                Invitation.is_staffed.is_(True),
            )
        )
        or 0
    )
    if staffed_total != event.slots_needed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Event staff must be complete before opening.",
        )

    event.status = EventStatus.open
    db.add(event)
    db.commit()
    db.refresh(event)
    return EventRead.model_validate(event)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: str,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> Response:
    parsed_event_id = _parse_event_id(event_id)
    _complete_past_open_events(db)
    event = _get_event_or_404(db, parsed_event_id)
    if event.status != EventStatus.draft:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only draft events can be deleted.",
        )

    db.delete(event)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{event_id}/messages", response_model=list[MessageLogRead])
def list_event_messages(
    event_id: str,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[MessageLogRead]:
    parsed_event_id = _parse_event_id(event_id)
    _complete_past_open_events(db)
    event = _get_event_or_404(db, parsed_event_id)
    messages = db.scalars(
        select(MessageLog)
        .where(
            MessageLog.recipient_id == event.id, MessageLog.recipient_type == "event"
        )
        .order_by(MessageLog.created_at.desc())
    ).all()
    return [MessageLogRead.model_validate(m) for m in messages]


@router.get(
    "/{event_id}/final-volunteers", response_model=list[EventFinalVolunteerRead]
)
def list_event_final_volunteers(
    event_id: str,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[EventFinalVolunteerRead]:
    parsed_event_id = _parse_event_id(event_id)
    _complete_past_open_events(db)
    event = _get_event_or_404(db, parsed_event_id)
    staffed = db.scalars(
        select(Invitation)
        .where(Invitation.event_id == event.id, Invitation.is_staffed.is_(True))
        .order_by(Invitation.created_at.asc())
    ).all()
    return [
        EventFinalVolunteerRead(
            id=inv.id,
            event_id=inv.event_id,
            volunteer_id=inv.volunteer_id,
        )
        for inv in staffed
    ]


@router.put(
    "/{event_id}/final-volunteers", response_model=list[EventFinalVolunteerRead]
)
def update_event_final_volunteers(
    event_id: str,
    payload: EventFinalVolunteerUpdate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[EventFinalVolunteerRead]:
    parsed_event_id = _parse_event_id(event_id)
    _complete_past_open_events(db)
    event = _get_event_or_404(db, parsed_event_id)

    unique_volunteer_ids = list(dict.fromkeys(payload.volunteer_ids))
    if len(unique_volunteer_ids) > event.slots_needed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Cannot select more than {event.slots_needed} final volunteer(s).",
        )

    parsed_volunteer_ids: list[uuid.UUID] = []
    for volunteer_id in unique_volunteer_ids:
        try:
            parsed_volunteer_ids.append(uuid.UUID(volunteer_id))
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid volunteer id: {volunteer_id}",
            ) from exc

    target_ids = set(parsed_volunteer_ids)

    # All invitations for this event keyed by volunteer id.
    invitations = db.scalars(
        select(Invitation).where(Invitation.event_id == event.id)
    ).all()
    invitation_by_volunteer = {inv.volunteer_id: inv for inv in invitations}

    # Selected volunteers must have an accepted invitation for this event.
    invalid = [
        str(vid)
        for vid in target_ids
        if vid not in invitation_by_volunteer
        or invitation_by_volunteer[vid].response != InvitationResponse.accepted
    ]
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Final volunteers must be chosen from accepted invitations.",
        )

    # Flip the is_staffed flag to match the requested selection.
    for inv in invitations:
        inv.is_staffed = inv.volunteer_id in target_ids
        db.add(inv)

    db.commit()

    staffed = [inv for inv in invitations if inv.is_staffed]
    for inv in staffed:
        db.refresh(inv)
    return [
        EventFinalVolunteerRead(
            id=inv.id,
            event_id=inv.event_id,
            volunteer_id=inv.volunteer_id,
        )
        for inv in staffed
    ]
