"""Link operations used by the HTTP layer. No request or response objects here."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.codes import generate_code
from app.config import get_settings
from app.models import HEADER_MAX_LENGTH, Click, Link

# How many times to try a fresh random code before giving up. A collision
# means the unique index rejected the insert, which is rare at length 7.
_ALLOCATION_ATTEMPTS = 8


class AliasTakenError(Exception):
    """The caller asked for an alias that is already a short code."""

    def __init__(self, alias: str) -> None:
        self.alias = alias
        super().__init__(alias)


class CodeAllocationError(Exception):
    """Random code generation could not find a free code."""


def get_link_by_code(db: Session, code: str) -> Link | None:
    """Return the link for an exact code, or None."""
    return db.scalar(select(Link).where(Link.code == code))


def create_link(db: Session, *, url: str, alias: str | None) -> Link:
    """Insert a link. Raises AliasTakenError or CodeAllocationError."""
    if alias is not None:
        if get_link_by_code(db, alias) is not None:
            raise AliasTakenError(alias)
        return _insert(db, code=alias, url=url)

    for _ in range(_ALLOCATION_ATTEMPTS):
        code = generate_code(get_settings().code_length)
        try:
            return _insert(db, code=code, url=url)
        except AliasTakenError:
            continue
    raise CodeAllocationError


def list_links(db: Session, *, limit: int) -> list[tuple[Link, int]]:
    """Return newest links first, each with its total click count."""
    stmt = (
        select(Link, func.count(Click.id))
        .outerjoin(Click)
        .group_by(Link.id)
        .order_by(Link.created_at.desc(), Link.id.desc())
        .limit(limit)
    )
    return [(link, int(count)) for link, count in db.execute(stmt).all()]


def click_count(db: Session, link: Link) -> int:
    """Total clicks stored for one link."""
    stmt = select(func.count(Click.id)).where(Click.link_id == link.id)
    return int(db.scalar(stmt) or 0)


def list_recent_clicks(db: Session, link: Link, *, limit: int) -> list[Click]:
    """Newest clicks first."""
    stmt = (
        select(Click)
        .where(Click.link_id == link.id)
        .order_by(Click.clicked_at.desc(), Click.id.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


def record_click(
    db: Session,
    link: Link,
    *,
    referrer: str | None,
    user_agent: str | None,
) -> Click:
    """Store one visit. Oversized headers are clipped to the column width."""
    click = Click(
        link_id=link.id,
        referrer=_clip(referrer),
        user_agent=_clip(user_agent),
    )
    db.add(click)
    db.commit()
    db.refresh(click)
    return click


def delete_link(db: Session, link: Link) -> None:
    """Delete a link and, through the relationship cascade, its clicks."""
    db.delete(link)
    db.commit()


def _insert(db: Session, *, code: str, url: str) -> Link:
    link = Link(code=code, url=url)
    db.add(link)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AliasTakenError(code) from None
    db.refresh(link)
    return link


def _clip(value: str | None) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if trimmed == "":
        return None
    return trimmed[:HEADER_MAX_LENGTH]
