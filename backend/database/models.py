"""Phase 10B. Metadata only for documents and forms. No automatic persistence."""
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Record(Base):
    __abstract__ = True
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=sa.text("gen_random_uuid()"))
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), server_default=sa.func.now())


class User(Record):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(sa.String(254))
    password_hash: Mapped[str] = mapped_column(sa.Text)
    is_active: Mapped[bool] = mapped_column(server_default=sa.true())
    __table_args__ = (
        sa.CheckConstraint("email = lower(btrim(email)) AND email <> ''", name="normalized_email"),
        sa.UniqueConstraint("email", name="uq_user_email"),
    )


class UserProfile(Record):
    __tablename__ = "user_profiles"
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    display_name: Mapped[str | None] = mapped_column(sa.String(100))
    nationality_code: Mapped[str | None] = mapped_column(sa.String(3))


class VisaApplication(Record):
    __tablename__ = "visa_applications"
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("users.id", ondelete="CASCADE"), index=True)
    destination: Mapped[str] = mapped_column(sa.String(64))
    arrival: Mapped[date | None]
    departure: Mapped[date | None]
    status: Mapped[str] = mapped_column(sa.String(20), server_default="draft")
    __table_args__ = (
        sa.CheckConstraint("departure >= arrival", name="trip_order"),
        sa.CheckConstraint("status IN ('draft','in_review','ready','archived')", name="application_status"),
    )


class ApplicationRecord(Record):
    trip_destination: Mapped[str | None] = mapped_column(sa.String(64))
    trip_arrival: Mapped[date | None]
    trip_departure: Mapped[date | None]
    source_mode: Mapped[str | None] = mapped_column(sa.String(16))
    operation_id: Mapped[UUID | None]
    __abstract__ = True
    application_id: Mapped[UUID] = mapped_column(
        sa.ForeignKey("visa_applications.id", ondelete="CASCADE"), index=True)


class Document(ApplicationRecord):
    __tablename__ = "documents"
    document_type: Mapped[str] = mapped_column(sa.String(64))
    requires_review: Mapped[bool] = mapped_column(server_default=sa.true())


class ReadinessReport(ApplicationRecord):
    __tablename__ = "readiness_reports"
    preparedness_points: Mapped[Decimal] = mapped_column(sa.Numeric(5, 2))
    recommendations: Mapped[list[str]] = mapped_column(sa.ARRAY(sa.Text).with_variant(sa.JSON(), "sqlite"), default=list)
    __table_args__ = (sa.CheckConstraint("preparedness_points BETWEEN 0 AND 100", name="points_range"),)


class GeneratedForm(ApplicationRecord):
    __tablename__ = "generated_forms"
    form_type: Mapped[str] = mapped_column(sa.String(64))
    requires_review: Mapped[bool] = mapped_column(server_default=sa.true())


class ChatSession(Record):
    __tablename__ = "chat_sessions"
    user_id: Mapped[UUID] = mapped_column(sa.ForeignKey("users.id", ondelete="CASCADE"), index=True)
    destination: Mapped[str] = mapped_column(sa.String(64))


class ChatMessage(Record):
    __tablename__ = "chat_messages"
    session_id: Mapped[UUID] = mapped_column(sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"))
    sequence: Mapped[int]
    role: Mapped[str] = mapped_column(sa.String(12))
    content: Mapped[str] = mapped_column(sa.Text)
    __table_args__ = (
        sa.UniqueConstraint("session_id", "sequence", name="uq_message_order"),
        sa.CheckConstraint("sequence > 0", name="positive_sequence"),
        sa.CheckConstraint("role IN ('user','assistant')", name="message_role"),
    )


class TripPlan(Base):
    __tablename__ = "trip_plans"
    application_id: Mapped[UUID] = mapped_column(sa.ForeignKey("visa_applications.id",ondelete="CASCADE"),primary_key=True)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    payload: Mapped[dict] = mapped_column(sa.JSON())


class Expense(Base):
    __tablename__ = "trip_expenses"
    id: Mapped[UUID] = mapped_column(primary_key=True)
    application_id: Mapped[UUID] = mapped_column(sa.ForeignKey("visa_applications.id",ondelete="CASCADE"),index=True)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True))
    payload: Mapped[dict] = mapped_column(sa.JSON())
