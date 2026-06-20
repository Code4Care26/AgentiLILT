import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_staff
from app.core.database import get_db
from app.models.message_log import MessageLog
from app.models.staff_user import StaffUser
from app.schemas.whatsapp import (
    WhatsAppBulkMessagesCreate,
    WhatsAppMessageCreate,
    WhatsAppMessageRead,
    WhatsAppMessagesRead,
)
from app.services.whatsapp import whatsapp_service

router = APIRouter()


def _parse_event_id(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid event id",
        ) from exc


@router.post("/messages", response_model=WhatsAppMessagesRead)
def send_whatsapp_messages(
    payload: WhatsAppBulkMessagesCreate,
    db: Session = Depends(get_db),
    _: StaffUser = Depends(get_current_staff),
) -> WhatsAppMessagesRead:

    if payload.event_id is not None:
        recipient_id = _parse_event_id(payload.event_id)
        recipient_type = "event"
        to_phone = [message.to for message in payload.recipients]
        recipient_name = payload.event_name
    else:
        if len(payload.recipients) != 1:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Non-event WhatsApp sends must contain exactly one message",
            )
        recipient = payload.recipients[0]
        recipient_id = recipient.volunteer_id
        recipient_type = "volunteer"
        to_phone = [recipient.to]
        recipient_name = recipient.recipient_name

    log = MessageLog(
        recipient_id=recipient_id,
        recipient_type=recipient_type,
        to_phone=to_phone,
        recipient_name=recipient_name,
        body=payload.message,
        kind=payload.kind,
        status="queued",
    )

    db.add(log)
    db.flush()

    messages_read: list[WhatsAppMessageRead] = []
    for recipient in payload.recipients:
        message = WhatsAppMessageCreate(
            to=recipient.to,
            volunteer_id=recipient.volunteer_id,
            recipient_name=recipient.recipient_name,
            message=payload.message,
        )
        request, response = whatsapp_service.send_text_message(message)
        message_read = WhatsAppMessageRead(
            received=response.ok,
            message=message.message,
            meta_request=request,
            meta_response=response,
        )
        messages_read.append(message_read)

    response = WhatsAppMessagesRead(messages=messages_read)

    log.status = (
        "sent" if all(message.received for message in response.messages) else "failed"
    )
    db.commit()

    return response
