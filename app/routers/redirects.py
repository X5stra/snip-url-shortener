"""The public redirect. Registered last so it does not shadow /docs or /api."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.codes import is_code_syntax
from app.database import get_db
from app.services import get_link_by_code, record_click

router = APIRouter(tags=["redirect"])


@router.get(
    "/{code}",
    status_code=status.HTTP_302_FOUND,
    summary="Follow a short link",
    response_class=RedirectResponse,
    responses={
        302: {"description": "Temporary redirect to the original URL. The click is recorded."},
        404: {"description": "Unknown short code"},
    },
)
def follow_link(code: str, request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    """Redirect to the stored URL and record the visit.

    The redirect is temporary (302), not permanent (301). Browsers cache a 301
    and would stop asking Snip, so later clicks would never be counted.
    """
    if not is_code_syntax(code):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Short link not found")
    link = get_link_by_code(db, code)
    if link is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Short link not found")
    record_click(
        db,
        link,
        referrer=request.headers.get("referer"),
        user_agent=request.headers.get("user-agent"),
    )
    return RedirectResponse(url=link.url, status_code=status.HTTP_302_FOUND)
