import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import settings
from app.schemas.email import EmailSendRequest, EmailSendResult


class EmailService:
    """Send email through Gmail SMTP using an app password from settings."""

    def send_email(self, payload: EmailSendRequest) -> EmailSendResult:
        if not settings.smtp_username or not settings.smtp_app_password:
            return EmailSendResult(
                sent=False,
                accepted=[],
                error="SMTP credentials are not configured.",
            )

        message = self._build_message(payload)
        recipients = [
            str(address) for address in (*payload.to, *payload.cc, *payload.bcc)
        ]

        try:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(
                settings.smtp_host, settings.smtp_port, context=context, timeout=15
            ) as server:
                server.login(settings.smtp_username, settings.smtp_app_password)
                send_errors = server.send_message(message, to_addrs=recipients)
        except (smtplib.SMTPException, OSError) as exc:
            return EmailSendResult(sent=False, accepted=[], error=str(exc))

        refused = set(send_errors or {})
        accepted = [address for address in recipients if address not in refused]
        return EmailSendResult(
            sent=len(refused) == 0,
            accepted=accepted,
            error=None if not refused else f"Refused recipients: {', '.join(refused)}",
        )

    def _build_message(self, payload: EmailSendRequest) -> EmailMessage:
        from_email = settings.smtp_from_email or settings.smtp_username
        message = EmailMessage()
        message["From"] = f"{settings.smtp_from_name} <{from_email}>"
        message["To"] = ", ".join(str(address) for address in payload.to)
        if payload.cc:
            message["Cc"] = ", ".join(str(address) for address in payload.cc)
        message["Subject"] = payload.subject

        if payload.html:
            message.set_content("This message requires an HTML capable email client.")
            message.add_alternative(payload.body, subtype="html")
        else:
            message.set_content(payload.body)

        return message


email_service = EmailService()
