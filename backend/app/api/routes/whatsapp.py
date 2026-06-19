from typing import Annotated

from fastapi import APIRouter, Body, Depends

from app.api.deps import get_current_staff
from app.models.staff_user import StaffUser
from app.schemas.whatsapp import (
    WhatsAppMessageCreate,
    WhatsAppMessageRead,
    WhatsAppMessagesRead,
)
from app.services.whatsapp import whatsapp_service

router = APIRouter()


@router.post("/messages", response_model=WhatsAppMessagesRead)
def receive_whatsapp_messages(
    payloads: Annotated[list[WhatsAppMessageCreate], Body(min_length=1, max_length=500)],
    _: StaffUser = Depends(get_current_staff),
) -> WhatsAppMessagesRead:
    sent_messages = whatsapp_service.send_text_messages(payloads)
    return WhatsAppMessagesRead(
        messages=[
            WhatsAppMessageRead(
                received=meta_response.ok,
                message=payload.message,
                meta_request=meta_request,
                meta_response=meta_response,
            )
            for payload, meta_request, meta_response in sent_messages
        ],
    )
