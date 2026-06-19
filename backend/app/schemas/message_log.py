import uuid
from datetime import datetime

from pydantic import BaseModel


class MessageLogRead(BaseModel):
    id: uuid.UUID
    recipient_id: uuid.UUID
    recipient_type: str
    to_phone: list[str] | None
    recipient_name: str | None
    body: str
    kind: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
