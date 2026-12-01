"""FastAPI application: JSON API, redirect, and (later) the static UI."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.database import init_db
from app.routers import links, redirects
from app.schemas import Health


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Create tables on startup. SQLite is a file, so this is cheap and safe to repeat."""
    init_db()
    yield


app = FastAPI(
    title="Snip",
    version=__version__,
    summary="URL shortener with click analytics.",
    description=(
        "Create a short link for a long URL, share it, and inspect every click. "
        "Snip is a small FastAPI application backed by SQLite."
    ),
    lifespan=lifespan,
)


@app.get("/", include_in_schema=False)
def root() -> dict[str, str]:
    """Placeholder until the static UI is mounted. Points at the useful URLs."""
    return {"name": "Snip", "docs": "/docs", "health": "/api/health"}


@app.get("/api/health", tags=["meta"], summary="Health check", response_model=Health)
def health() -> Health:
    """Liveness check used by Docker and by anyone poking the API."""
    return Health(status="ok")


app.include_router(links.router, prefix="/api")
app.include_router(redirects.router)
