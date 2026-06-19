from fastapi import APIRouter, Depends

from app.api.deps import get_current_staff
from app.models.staff_user import StaffUser
from app.schemas.whatsapp import WhatsAppMessageCreate, WhatsAppMessageRead

router = APIRouter()


@router.post("/message", response_model=WhatsAppMessageRead)
def receive_whatsapp_message(
    payload: WhatsAppMessageCreate,
    _: StaffUser = Depends(get_current_staff),
) -> WhatsAppMessageRead:
    return WhatsAppMessageRead(received=True, message=payload.message)
