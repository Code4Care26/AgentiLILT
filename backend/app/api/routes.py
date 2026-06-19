from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, EmailStr

router = APIRouter()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = 'bearer'
    user: dict[str, str]


class Volunteer(BaseModel):
    id: str
    name: str
    phone: str
    email: Optional[str] = None
    whatsapp_opt_in: bool
    tags: list[str] = []


class EventSummary(BaseModel):
    id: str
    title: str
    type: str
    location: str
    date: str
    start_time: str
    end_time: str
    slots_needed: int
    status: str
    accepted_count: int = 0


class InvitationDetail(BaseModel):
    token: str
    event_id: str
    volunteer_name: str
    event_title: str
    response: str
    expires_at: str


class InvitationResponseRequest(BaseModel):
    response: str
    note: Optional[str] = None


class ReportSummary(BaseModel):
    total_hours: int
    completed_events: int
    active_volunteers: int


DEMO_TOKEN = 'demo-token'

VOLUNTEERS = [
    Volunteer(
        id='vol-1',
        name='Giulia Rinaldi',
        phone='+393331112233',
        email='giulia@example.com',
        whatsapp_opt_in=True,
        tags=['tour', 'milano'],
    ),
    Volunteer(
        id='vol-2',
        name='Marco Conti',
        phone='+393339998887',
        email='marco@example.com',
        whatsapp_opt_in=True,
        tags=['fundraising'],
    ),
]

EVENTS = [
    EventSummary(
        id='evt-open',
        title='Tour della Prevenzione - Milano',
        type='tour_prevenzione',
        location='Milano',
        date='2026-07-15',
        start_time='09:00',
        end_time='17:00',
        slots_needed=2,
        status='open',
        accepted_count=1,
    ),
    EventSummary(
        id='evt-draft',
        title='Raccolta fondi - Como',
        type='raccolta_fondi',
        location='Como',
        date='2026-08-03',
        start_time='10:00',
        end_time='15:00',
        slots_needed=4,
        status='draft',
        accepted_count=0,
    ),
]

INVITATIONS = {
    'demo-accept': InvitationDetail(
        token='demo-accept',
        event_id='evt-open',
        volunteer_name='Giulia Rinaldi',
        event_title='Tour della Prevenzione - Milano',
        response='pending',
        expires_at='2026-07-10T18:00:00Z',
    ),
    'demo-decline': InvitationDetail(
        token='demo-decline',
        event_id='evt-open',
        volunteer_name='Marco Conti',
        event_title='Tour della Prevenzione - Milano',
        response='pending',
        expires_at='2026-07-10T18:00:00Z',
    ),
}


@router.post('/auth/login', response_model=LoginResponse)
def login(payload: LoginRequest) -> LoginResponse:
    if payload.email != 'staff@lilt.it' or payload.password != 'demo':
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid credentials')

    return LoginResponse(
        access_token=DEMO_TOKEN,
        user={'email': payload.email, 'name': 'LILT Staff'},
    )


@router.get('/volunteers', response_model=list[Volunteer])
def list_volunteers() -> list[Volunteer]:
    return VOLUNTEERS


@router.get('/events', response_model=list[EventSummary])
def list_events() -> list[EventSummary]:
    return EVENTS


@router.get('/events/{event_id}', response_model=EventSummary)
def get_event(event_id: str) -> EventSummary:
    for event in EVENTS:
        if event.id == event_id:
            return event

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Event not found')


@router.get('/invitations/{token}', response_model=InvitationDetail)
def get_invitation(token: str) -> InvitationDetail:
    if token == 'demo-expired':
        raise HTTPException(status_code=status.HTTP_410_GONE, detail='Invitation expired')

    invitation = INVITATIONS.get(token)
    if invitation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Invitation not found')

    return invitation


@router.post('/invitations/{token}/respond', response_model=InvitationDetail)
def respond_to_invitation(token: str, payload: InvitationResponseRequest) -> InvitationDetail:
    invitation = get_invitation(token)
    updated = invitation.model_copy(update={'response': payload.response})
    INVITATIONS[token] = updated
    return updated


@router.get('/reports/hours', response_model=ReportSummary)
def get_hours_report() -> ReportSummary:
    return ReportSummary(total_hours=24, completed_events=1, active_volunteers=2)


@router.get('/meta/bootstrap')
def bootstrap_meta() -> dict[str, str]:
    return {'generated_at': datetime.now(timezone.utc).isoformat()}
