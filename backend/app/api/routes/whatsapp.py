import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.models.message_log import MessageLog
from app.models.staff_user import StaffUser
from app.schemas.whatsapp import (
    WhatsAppMessagesCreate,
    WhatsAppMessageRead,
    WhatsAppMessagesRead,
)
from app.services.whatsapp import whatsapp_service

router = APIRouter()


def _parse_recipient_id(value: str | None) -> uuid.UUID:
    if not value:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Recipient id is required",
        )
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid recipient id",
        ) from exc


@router.post("/messages", response_model=WhatsAppMessagesRead)
def receive_whatsapp_messages(
    payload: WhatsAppMessagesCreate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> WhatsAppMessagesRead:
    is_event_message = payload.event_id is not None
    first_message = payload.messages[0]

    if is_event_message:
        recipient_id = payload.event_id
        recipient_type = "event"
        to_phone = [message.to for message in payload.messages]
        recipient_name = payload.event_name
    else:
        if len(payload.messages) != 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Non-event WhatsApp sends must contain exactly one message",
            )
        recipient_id = first_message.volunteer_id
        recipient_type = "volunteer"
        to_phone = [first_message.to]
        recipient_name = first_message.recipient_name

    log = MessageLog(
        recipient_id=_parse_recipient_id(recipient_id),
        recipient_type=recipient_type,
        to_phone=to_phone,
        recipient_name=recipient_name,
        body=first_message.message,
        kind=payload.kind,
        status="queued",
    )

    db.add(log)
    db.flush()

    payloads_requests_responses = whatsapp_service.send_text_messages(payload.messages)
    response = WhatsAppMessagesRead(
        messages=[
            WhatsAppMessageRead(
                received=meta_response.ok,
                message=message.message,
                meta_request=meta_request,
                meta_response=meta_response,
            )
            for message, meta_request, meta_response in payloads_requests_responses
        ],
    )
    log.status = (
        "sent" if all(message.received for message in response.messages) else "failed"
    )
    db.commit()

    return response
