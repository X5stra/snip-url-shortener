"""Persistence models for short links and the clicks they receive."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

CODE_MAX_LENGTH = 32
URL_MAX_LENGTH = 2048
HEADER_MAX_LENGTH = 512


def utcnow() -> datetime:
    """Current time in UTC. Used as the Python-side default for new rows."""
    return datetime.now(UTC)


class Link(Base):
    """A long URL and the short code that points at it."""

    __tablename__ = "links"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(CODE_MAX_LENGTH), unique=True, index=True)
    url: Mapped[str] = mapped_column(String(URL_MAX_LENGTH))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        index=True,
    )

    clicks: Mapped[list["Click"]] = relationship(
        back_populates="link",
        cascade="all, delete-orphan",
    )


class Click(Base):
    """One visit to a short link."""

    __tablename__ = "clicks"

    id: Mapped[int] = mapped_column(primary_key=True)
    link_id: Mapped[int] = mapped_column(ForeignKey("links.id", ondelete="CASCADE"), index=True)
    clicked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        index=True,
    )
    referrer: Mapped[str | None] = mapped_column(String(HEADER_MAX_LENGTH), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(HEADER_MAX_LENGTH), nullable=True)

    link: Mapped[Link] = relationship(back_populates="clicks")
