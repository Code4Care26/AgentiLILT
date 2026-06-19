import uuid
from datetime import datetime

from pydantic import BaseModel


class MessageLogRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID | None
    volunteer_id: uuid.UUID | None
    to_phone: str
    recipient_name: str | None
    body: str
    kind: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
