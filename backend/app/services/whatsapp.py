import json

import httpx

from app.core.config import settings
from app.schemas.whatsapp import (
    MetaWhatsAppApiResponse,
    MetaWhatsAppApiRequest,
    MetaWhatsAppMessagePayload,
    MetaWhatsAppTextPayload,
    WhatsAppMessageCreate,
)

META_WHATSAPP_API_VERSION = "v25.0"


class WhatsAppService:

    def send_text_message(
        self, message: WhatsAppMessageCreate
    ) -> tuple[MetaWhatsAppApiRequest, MetaWhatsAppApiResponse]:
        request = self._build_text_message_request(message.to, message.message)
        headers = {
            "Authorization": f"Bearer {settings.whatsapp_access_token}",
            "Content-Type": "application/json",
        }

        try:
            response = httpx.post(
                request.url,
                headers=headers,
                json=request.payload.model_dump(),
                timeout=10,
            )
        except httpx.RequestError as exc:
            meta_response = MetaWhatsAppApiResponse(
                status_code=0,
                ok=False,
                body=str(exc),
            )
            print("Meta WhatsApp API response:")
            print(json.dumps(meta_response.model_dump(), indent=2))
            return request, meta_response

        try:
            response_body = response.json()
        except ValueError:
            response_body = response.text or None

        meta_response = MetaWhatsAppApiResponse(
            status_code=response.status_code,
            ok=response.is_success,
            body=response_body,
        )

        print("Meta WhatsApp API response:")
        print(json.dumps(meta_response.model_dump(), indent=2))
        return request, meta_response

    def _build_text_message_request(
        self, to: str, message: str
    ) -> MetaWhatsAppApiRequest:
        url = f"https://graph.facebook.com/{META_WHATSAPP_API_VERSION}/{settings.whatsapp_phone_number_id}/messages"
        payload = MetaWhatsAppMessagePayload(
            messaging_product="whatsapp",
            to=to,
            type="text",
            text=MetaWhatsAppTextPayload(body=message),
        )
        request = MetaWhatsAppApiRequest(method="POST", url=url, payload=payload)

        print("Meta WhatsApp API request:")
        print(json.dumps(request.model_dump(), indent=2))

        return request


whatsapp_service = WhatsAppService()
