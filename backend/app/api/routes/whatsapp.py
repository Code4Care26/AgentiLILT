from fastapi import APIRouter, Depends

from app.api.deps import get_current_staff
from app.models.staff_user import StaffUser
from app.schemas.whatsapp import WhatsAppMessageCreate, WhatsAppMessageRead
from app.services.whatsapp import whatsapp_service

router = APIRouter()


@router.post("/message", response_model=WhatsAppMessageRead)
def receive_whatsapp_message(
    payload: WhatsAppMessageCreate,
    _: StaffUser = Depends(get_current_staff),
) -> WhatsAppMessageRead:
    meta_request, meta_response = whatsapp_service.send_text_message(payload.to, payload.message)
    return WhatsAppMessageRead(
        received=meta_response.ok,
        message=payload.message,
        meta_request=meta_request,
        meta_response=meta_response,
    )
