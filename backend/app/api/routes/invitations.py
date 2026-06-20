import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_staff
from app.core.config import settings
from app.core.database import get_db
from app.models.event import Event
from app.models.invitation import Invitation, InvitationResponse
from app.models.staff_user import StaffUser
from app.models.volunteer import Volunteer
from app.schemas.invitation import (
    InvitationCreate,
    InvitationRead,
    InvitationReplyRequest,
    InvitationStatusUpdate,
    PublicInvitationRead,
)
from app.services.invitation_tokens import invitation_token_service

router = APIRouter()


def _build_invitation_read(invitation: Invitation) -> InvitationRead:
    token = invitation_token_service.sign(str(invitation.id), invitation.token_nonce)
    return InvitationRead(
        id=str(invitation.id),
        event_id=str(invitation.event_id),
        volunteer_id=str(invitation.volunteer_id),
        response=invitation.response,
        note=invitation.note,
        responded_at=invitation.responded_at,
        expires_at=invitation.expires_at,
        signed_token=token,
        response_url=f"{settings.public_base_url}/r/{token}",
    )


@router.post(
    "/events/{event_id}/invitations",
    response_model=list[InvitationRead],
    status_code=status.HTTP_201_CREATED,
)
def create_invitations(
    event_id: str,
    payload: InvitationCreate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[InvitationRead]:
    try:
        parsed_event_id = uuid.UUID(event_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid event id"
        ) from exc

    event = db.get(Event, parsed_event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )

    expiry_hours = payload.expires_in_hours or settings.invitation_token_ttl_hours
    expires_at = datetime.now(UTC) + timedelta(hours=expiry_hours)

    created: list[Invitation] = []
    for volunteer_id in payload.volunteer_ids:
        try:
            parsed_volunteer_id = uuid.UUID(volunteer_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid volunteer id: {volunteer_id}",
            ) from exc

        volunteer = db.get(Volunteer, parsed_volunteer_id)
        if not volunteer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Volunteer {volunteer_id} not found",
            )

        existing = db.scalar(
            select(Invitation).where(
                Invitation.event_id == event.id, Invitation.volunteer_id == volunteer.id
            )
        )
        if existing:
            created.append(existing)
            continue

        invitation = Invitation(
            event_id=event.id,
            volunteer_id=volunteer.id,
            token_nonce=uuid.uuid4().hex,
            expires_at=expires_at,
        )
        db.add(invitation)
        created.append(invitation)

    db.commit()
    for invitation in created:
        db.refresh(invitation)
    return [_build_invitation_read(invitation) for invitation in created]


@router.get("/events/{event_id}/invitations", response_model=list[InvitationRead])
def list_event_invitations(
    event_id: str,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> list[InvitationRead]:
    try:
        parsed_event_id = uuid.UUID(event_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid event id"
        ) from exc

    event = db.get(Event, parsed_event_id)
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Event not found"
        )

    invitations = db.scalars(
        select(Invitation)
        .where(Invitation.event_id == event.id)
        .order_by(Invitation.created_at.desc())
    ).all()
    return [_build_invitation_read(invitation) for invitation in invitations]


@router.patch(
    "/events/{event_id}/invitations/{invitation_id}", response_model=InvitationRead
)
def update_invitation_status(
    event_id: str,
    invitation_id: str,
    payload: InvitationStatusUpdate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> InvitationRead:
    if payload.response not in {
        InvitationResponse.accepted,
        InvitationResponse.declined,
    }:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only accepted or declined responses are allowed.",
        )

    try:
        parsed_event_id = uuid.UUID(event_id)
        parsed_invitation_id = uuid.UUID(invitation_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid id"
        ) from exc

    invitation = db.scalar(
        select(Invitation).where(
            Invitation.id == parsed_invitation_id,
            Invitation.event_id == parsed_event_id,
        )
    )
    if not invitation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found"
        )

    invitation.response = payload.response
    invitation.responded_at = datetime.now(UTC)
    if payload.response == InvitationResponse.declined:
        invitation.is_staffed = False

    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    return _build_invitation_read(invitation)


def _read_public_invitation(db: Session, token: str) -> Invitation:
    payload = invitation_token_service.verify(token)
    try:
        invitation_id = uuid.UUID(payload["invitation_id"])
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid invitation token payload",
        ) from exc

    invitation = db.scalar(
        select(Invitation)
        .where(Invitation.id == invitation_id)
        .options(joinedload(Invitation.event), joinedload(Invitation.volunteer))
    )
    if not invitation or invitation.token_nonce != payload["nonce"]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found"
        )
    if invitation.expires_at <= datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_410_GONE, detail="Invitation expired"
        )
    return invitation


@router.get("/public/invitations/{token}", response_model=PublicInvitationRead)
def get_public_invitation(
    token: str, db: Session = Depends(get_db)
) -> PublicInvitationRead:
    try:
        invitation = _read_public_invitation(db, token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    return PublicInvitationRead(
        invitation_id=str(invitation.id),
        event_title=invitation.event.title,
        event_location=invitation.event.location,
        event_starts_at=invitation.event.starts_at,
        event_ends_at=invitation.event.ends_at,
        volunteer_name=invitation.volunteer.full_name,
        response=invitation.response,
        note=invitation.note,
        expires_at=invitation.expires_at,
    )


@router.post("/public/invitations/{token}/reply", response_model=PublicInvitationRead)
def reply_to_invitation(
    token: str,
    payload: InvitationReplyRequest,
    db: Session = Depends(get_db),
) -> PublicInvitationRead:
    if payload.response not in {
        InvitationResponse.accepted,
        InvitationResponse.declined,
    }:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only accepted or declined responses are allowed.",
        )

    try:
        invitation = _read_public_invitation(db, token)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    invitation.response = payload.response
    invitation.note = payload.note
    invitation.responded_at = datetime.now(UTC)
    db.add(invitation)
    db.commit()
    db.refresh(invitation)

    return PublicInvitationRead(
        invitation_id=str(invitation.id),
        event_title=invitation.event.title,
        event_location=invitation.event.location,
        event_starts_at=invitation.event.starts_at,
        event_ends_at=invitation.event.ends_at,
        volunteer_name=invitation.volunteer.full_name,
        response=invitation.response,
        note=invitation.note,
        expires_at=invitation.expires_at,
    )
