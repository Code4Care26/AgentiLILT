import uuid

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class EventFinalVolunteer(TimestampMixin, Base):
    __tablename__ = "event_final_volunteers"
    __table_args__ = (UniqueConstraint("event_id", "volunteer_id", name="uq_event_final_volunteer"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="CASCADE"), nullable=False
    )
    volunteer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("volunteers.id", ondelete="CASCADE"), nullable=False
    )

    event = relationship("Event", back_populates="final_volunteers")
    volunteer = relationship("Volunteer", back_populates="final_event_selections")
