from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Church(Base):
    __tablename__ = "churches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    users: Mapped[list["ChurchUser"]] = relationship(back_populates="church")
    cameras: Mapped[list["Camera"]] = relationship(back_populates="church")


class ChurchUser(Base):
    """Role-ready staff membership; authentication is intentionally not implemented yet."""

    __tablename__ = "church_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    church_id: Mapped[int] = mapped_column(ForeignKey("churches.id"), nullable=False)
    auth_subject: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="viewer", nullable=False)
    church: Mapped[Church] = relationship(back_populates="users")


class Camera(Base):
    __tablename__ = "cameras"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    church_id: Mapped[int | None] = mapped_column(ForeignKey("churches.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    permission_granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    permission_granted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    church: Mapped[Church | None] = relationship(back_populates="cameras")
    sessions: Mapped[list["DetectionSession"]] = relationship(back_populates="camera")


class DetectionSession(Base):
    __tablename__ = "detection_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    camera_id: Mapped[int] = mapped_column(ForeignKey("cameras.id"), nullable=False)
    source_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    unique_people_estimate: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    peak_people_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    camera: Mapped[Camera] = relationship(back_populates="sessions")
