"""Service behavior that is easier to see without HTTP: collisions and cascades."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import HEADER_MAX_LENGTH, Click
from app.services import AliasTakenError, create_link, delete_link, record_click


def test_custom_alias_is_stored_and_a_duplicate_is_rejected(db: Session) -> None:
    link = create_link(db, url="https://example.com/a", alias="notes")
    assert link.code == "notes"
    assert link.url == "https://example.com/a"

    with pytest.raises(AliasTakenError) as exc_info:
        create_link(db, url="https://example.com/b", alias="notes")
    assert exc_info.value.alias == "notes"


def test_generated_code_retries_when_the_first_choice_is_taken(
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    taken = create_link(db, url="https://example.com/a", alias=None)
    codes = iter([taken.code, "freshcode"])
    monkeypatch.setattr("app.services.generate_code", lambda length=7: next(codes))

    link = create_link(db, url="https://example.com/b", alias=None)
    assert link.code == "freshcode"


def test_record_click_clips_long_headers_and_blank_referrers(db: Session) -> None:
    link = create_link(db, url="https://example.com", alias="clip")
    click = record_click(
        db,
        link,
        referrer="   ",
        user_agent="agent-" + ("x" * 1000),
    )
    assert click.referrer is None
    assert click.user_agent is not None
    assert len(click.user_agent) == HEADER_MAX_LENGTH
    assert click.user_agent.startswith("agent-")


def test_delete_link_removes_its_clicks(db: Session) -> None:
    link = create_link(db, url="https://example.com", alias="gone")
    record_click(db, link, referrer="https://news.example", user_agent="pytest")
    delete_link(db, link)

    remaining = db.scalar(select(func.count()).select_from(Click))
    assert remaining == 0
