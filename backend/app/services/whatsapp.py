import json

from app.core.config import settings
from app.schemas.whatsapp import (
    MetaWhatsAppDryRunRequest,
    MetaWhatsAppMessagePayload,
    MetaWhatsAppTextPayload,
)

DUMMY_RECEIVER_NUMBER = "39XXXXXXXXXX"
META_WHATSAPP_API_VERSION = "v25.0"


class WhatsAppService:
    def build_text_message_request(self, message: str) -> MetaWhatsAppDryRunRequest:
        url = f"https://graph.facebook.com/{META_WHATSAPP_API_VERSION}/{settings.whatsapp_phone_number_id}/messages"
        payload = MetaWhatsAppMessagePayload(
            messaging_product="whatsapp",
            to=DUMMY_RECEIVER_NUMBER,
            type="text",
            text=MetaWhatsAppTextPayload(body=message),
        )
        request = MetaWhatsAppDryRunRequest(method="POST", url=url, payload=payload)

        print("Meta WhatsApp API dry-run request:")
        print(json.dumps(request.model_dump(), indent=2))

        return request


whatsapp_service = WhatsAppService()
