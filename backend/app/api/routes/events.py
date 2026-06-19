import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.models.event import Event
from app.models.staff_user import StaffUser
from app.schemas.event import EventCreate, EventRead

router = APIRouter()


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
    try:
        parsed_event_id = uuid.UUID(event_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid event id") from exc

    event = db.get(Event, parsed_event_id)
    if not event:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    return EventRead.model_validate(event)
