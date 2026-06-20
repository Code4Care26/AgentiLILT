from fastapi import APIRouter, Depends

from app.api.deps import get_current_staff
from app.models.staff_user import StaffUser
from app.schemas.email import EmailSendRequest, EmailSendResult
from app.services.email import email_service

router = APIRouter()


@router.post("/send", response_model=EmailSendResult)
def send_email(
    payload: EmailSendRequest,
    _: StaffUser = Depends(get_current_staff),
) -> EmailSendResult:
    return email_service.send_email(payload)
