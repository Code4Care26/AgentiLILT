import json

import httpx

from app.core.config import settings
from app.schemas.whatsapp import (
    MetaWhatsAppApiResponse,
    MetaWhatsAppDryRunRequest,
    MetaWhatsAppMessagePayload,
    MetaWhatsAppTextPayload,
)

META_WHATSAPP_API_VERSION = "v25.0"


class WhatsAppService:
    def build_text_message_request(self, to: str, message: str) -> MetaWhatsAppDryRunRequest:
        url = f"https://graph.facebook.com/{META_WHATSAPP_API_VERSION}/{settings.whatsapp_phone_number_id}/messages"
        payload = MetaWhatsAppMessagePayload(
            messaging_product="whatsapp",
            to=to,
            type="text",
            text=MetaWhatsAppTextPayload(body=message),
        )
        request = MetaWhatsAppDryRunRequest(method="POST", url=url, payload=payload)

        print("Meta WhatsApp API dry-run request:")
        print(json.dumps(request.model_dump(), indent=2))

        return request

    def send_text_message(self, to: str, message: str) -> tuple[MetaWhatsAppDryRunRequest, MetaWhatsAppApiResponse]:
        request = self.build_text_message_request(to, message)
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


whatsapp_service = WhatsAppService()
