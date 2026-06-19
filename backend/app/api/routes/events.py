import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.models.event import Event
from app.models.event_final_volunteer import EventFinalVolunteer
from app.models.invitation import Invitation, InvitationResponse
from app.models.message_log import MessageLog
from app.models.staff_user import StaffUser
from app.schemas.event import EventCreate, EventRead
from app.schemas.event_final_volunteer import EventFinalVolunteerRead, EventFinalVolunteerUpdate
from app.schemas.message_log import MessageLogRead

router = APIRouter()


def _parse_event_id(event_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(event_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid event id") from exc


def _get_event_or_404(db: Session, event_id: uuid.UUID) -> Event:
    event = db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    return event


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
    events = db.scalars(select(Event).order_by(Event.starts_at.desc())).all()
    return [EventRead.model_validate(e) for e in events]


@router.get("/{event_id}", response_model=EventRead)
def get_event(
    event_id: str,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> EventRead:
    parsed_event_id = _parse_event_id(event_id)
    event = _get_event_or_404(db, parsed_event_id)
    return EventRead.model_validate(event)


@router.get("/{event_id}/messages", response_model=list[MessageLogRead])
def list_event_messages(
    event_id: str,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[MessageLogRead]:
    parsed_event_id = _parse_event_id(event_id)
    event = _get_event_or_404(db, parsed_event_id)
    messages = db.scalars(
        select(MessageLog)
        .where(MessageLog.event_id == event.id)
        .order_by(MessageLog.created_at.desc())
    ).all()
    return [MessageLogRead.model_validate(m) for m in messages]


@router.get("/{event_id}/final-volunteers", response_model=list[EventFinalVolunteerRead])
def list_event_final_volunteers(
    event_id: str,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[EventFinalVolunteerRead]:
    parsed_event_id = _parse_event_id(event_id)
    event = _get_event_or_404(db, parsed_event_id)
    final_volunteers = db.scalars(
        select(EventFinalVolunteer)
        .where(EventFinalVolunteer.event_id == event.id)
        .order_by(EventFinalVolunteer.created_at.asc())
    ).all()
    return [EventFinalVolunteerRead.model_validate(selection) for selection in final_volunteers]


@router.put("/{event_id}/final-volunteers", response_model=list[EventFinalVolunteerRead])
def update_event_final_volunteers(
    event_id: str,
    payload: EventFinalVolunteerUpdate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[EventFinalVolunteerRead]:
    parsed_event_id = _parse_event_id(event_id)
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

    accepted_volunteer_ids = set(
        db.scalars(
            select(Invitation.volunteer_id).where(
                Invitation.event_id == event.id,
                Invitation.response == InvitationResponse.accepted,
            )
        ).all()
    )
    invalid_volunteer_ids = [
        volunteer_id
        for volunteer_id, parsed_volunteer_id in zip(unique_volunteer_ids, parsed_volunteer_ids, strict=False)
        if parsed_volunteer_id not in accepted_volunteer_ids
    ]
    if invalid_volunteer_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Final volunteers must be chosen from accepted invitations.",
        )

    db.execute(delete(EventFinalVolunteer).where(EventFinalVolunteer.event_id == event.id))

    selections: list[EventFinalVolunteer] = []
    for parsed_volunteer_id in parsed_volunteer_ids:
        selection = EventFinalVolunteer(event_id=event.id, volunteer_id=parsed_volunteer_id)
        db.add(selection)
        selections.append(selection)

    db.commit()
    for selection in selections:
        db.refresh(selection)
    return [EventFinalVolunteerRead.model_validate(selection) for selection in selections]
