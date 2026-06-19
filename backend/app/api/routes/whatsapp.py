from typing import Annotated

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.models.message_log import MessageLog
from app.models.staff_user import StaffUser
from app.schemas.whatsapp import (
    WhatsAppMessageCreate,
    WhatsAppMessageRead,
    WhatsAppMessagesRead,
)
from app.services.whatsapp import whatsapp_service
import uuid

router = APIRouter()


def _safe_uuid(value: str | None) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


@router.post("/messages", response_model=WhatsAppMessagesRead)
def receive_whatsapp_messages(
    payloads: Annotated[
        list[WhatsAppMessageCreate], Body(min_length=1, max_length=500)
    ],
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> WhatsAppMessagesRead:
    payloads_requests_responses = whatsapp_service.send_text_messages(payloads)

    for payload, meta_request, meta_response in payloads_requests_responses:
        db.add(
            MessageLog(
                event_id=_safe_uuid(payload.event_id),
                volunteer_id=_safe_uuid(payload.volunteer_id),
                to_phone=payload.to,
                recipient_name=payload.recipient_name,
                body=payload.message,
                kind=payload.kind,
                status="sent" if meta_response.ok else "failed",
            )
        )
    db.commit()

    return WhatsAppMessagesRead(
        messages=[
            WhatsAppMessageRead(
                received=meta_response.ok,
                message=payload.message,
                meta_request=meta_request,
                meta_response=meta_response,
            )
            for payload, meta_request, meta_response in payloads_requests_responses
        ],
    )
