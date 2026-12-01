"""JSON API for creating, listing, inspecting, and deleting short links."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Link
from app.schemas import ClickRead, LinkCreate, LinkRead, LinkStats
from app.services import (
    AliasTakenError,
    CodeAllocationError,
    click_count,
    create_link,
    delete_link,
    get_link_by_code,
    list_links,
    list_recent_clicks,
)

router = APIRouter(prefix="/links", tags=["links"])

_NOT_FOUND = "Short link not found"


def _to_read(request: Request, link: Link, clicks: int) -> LinkRead:
    base = str(request.base_url).rstrip("/")
    return LinkRead(
        code=link.code,
        url=link.url,
        short_url=f"{base}/{link.code}",
        created_at=link.created_at,
        click_count=clicks,
    )


@router.post(
    "",
    response_model=LinkRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a short link",
    responses={
        409: {"description": "The custom alias is already taken"},
        422: {"description": "The URL or alias is not acceptable"},
    },
)
def create_short_link(
    payload: LinkCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> LinkRead:
    """Store a URL and return its short code. Alias is optional."""
    try:
        link = create_link(db, url=payload.url, alias=payload.alias)
    except AliasTakenError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That alias is already in use",
        ) from None
    except CodeAllocationError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not allocate a short code",
        ) from None
    return _to_read(request, link, 0)


@router.get(
    "",
    response_model=list[LinkRead],
    summary="List short links",
)
def list_short_links(
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[LinkRead]:
    """Newest links first, each with a total click count."""
    return [_to_read(request, link, count) for link, count in list_links(db, limit=limit)]


@router.get(
    "/{code}",
    response_model=LinkStats,
    summary="Get one short link and its recent clicks",
    responses={404: {"description": "Unknown short code"}},
)
def get_short_link(
    code: str,
    request: Request,
    recent: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> LinkStats:
    """Return the link, the total click count, and the newest clicks."""
    link = get_link_by_code(db, code)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NOT_FOUND)
    summary = _to_read(request, link, click_count(db, link))
    clicks = [
        ClickRead(clicked_at=click.clicked_at, referrer=click.referrer, user_agent=click.user_agent)
        for click in list_recent_clicks(db, link, limit=recent)
    ]
    return LinkStats(**summary.model_dump(), recent_clicks=clicks)


@router.delete(
    "/{code}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a short link",
    responses={404: {"description": "Unknown short code"}},
)
def delete_short_link(code: str, db: Session = Depends(get_db)) -> Response:
    """Delete the link and its click history."""
    link = get_link_by_code(db, code)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NOT_FOUND)
    delete_link(db, link)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
