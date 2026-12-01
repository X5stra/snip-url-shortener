"""Request and response bodies for the JSON API."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from app.codes import validate_alias
from app.urls import validate_url


def ensure_utc(value: datetime) -> datetime:
    """SQLite hands back naive datetimes. Treat those as UTC and say so in JSON."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class LinkCreate(BaseModel):
    """Body of POST /api/links."""

    model_config = ConfigDict(extra="forbid")

    url: str = Field(
        description="Absolute http or https URL to shorten.",
        examples=["https://example.com/docs/getting-started"],
    )
    alias: str | None = Field(
        default=None,
        description="Optional custom short code. Omit it and Snip will generate one.",
        examples=["launch-notes"],
    )

    @field_validator("url")
    @classmethod
    def _url(cls, value: str) -> str:
        return validate_url(value)

    @field_validator("alias", mode="before")
    @classmethod
    def _blank_alias(cls, value: object) -> object:
        if isinstance(value, str) and value.strip() == "":
            return None
        return value

    @field_validator("alias")
    @classmethod
    def _alias(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_alias(value)


class ClickRead(BaseModel):
    """One recorded visit."""

    clicked_at: datetime
    referrer: str | None = None
    user_agent: str | None = None

    @field_serializer("clicked_at")
    def _clicked_at(self, value: datetime) -> datetime:
        return ensure_utc(value)


class LinkRead(BaseModel):
    """A short link as the API returns it."""

    code: str
    url: str
    short_url: str
    created_at: datetime
    click_count: int

    @field_serializer("created_at")
    def _created_at(self, value: datetime) -> datetime:
        return ensure_utc(value)


class LinkStats(LinkRead):
    """A short link plus its most recent clicks."""

    recent_clicks: list[ClickRead]


class Health(BaseModel):
    """Response of GET /api/health."""

    status: str
