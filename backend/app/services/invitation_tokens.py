from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import settings


class InvitationTokenService:
    def __init__(self) -> None:
        self.serializer = URLSafeTimedSerializer(settings.invitation_token_secret)
        self.salt = settings.invitation_token_salt
        self.max_age_seconds = settings.invitation_token_ttl_hours * 3600

    def sign(self, invitation_id: str, nonce: str) -> str:
        return self.serializer.dumps({"invitation_id": invitation_id, "nonce": nonce}, salt=self.salt)

    def verify(self, token: str) -> dict[str, str]:
        try:
            payload = self.serializer.loads(token, salt=self.salt, max_age=self.max_age_seconds)
        except SignatureExpired as exc:
            raise ValueError("Invitation token has expired") from exc
        except BadSignature as exc:
            raise ValueError("Invitation token is invalid") from exc

        invitation_id = payload.get("invitation_id")
        nonce = payload.get("nonce")
        if not invitation_id or not nonce:
            raise ValueError("Invitation token payload is malformed")
        return {"invitation_id": invitation_id, "nonce": nonce}


invitation_token_service = InvitationTokenService()
