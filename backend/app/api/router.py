from fastapi import APIRouter

from app.api.routes import auth, email, events, invitations, volunteers, whatsapp

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(volunteers.router, prefix="/volunteers", tags=["volunteers"])
api_router.include_router(events.router, prefix="/events", tags=["events"])
api_router.include_router(invitations.router, tags=["invitations"])
api_router.include_router(whatsapp.router, prefix="/whatsapp", tags=["whatsapp"])
api_router.include_router(email.router, prefix="/email", tags=["email"])
