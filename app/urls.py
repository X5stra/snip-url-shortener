"""Validation for the URLs Snip is willing to store and redirect to."""

from urllib.parse import urlsplit

from app.models import URL_MAX_LENGTH


def validate_url(value: str) -> str:
    """Accept an absolute http(s) URL and return it unchanged apart from trimmed ends.

    The scheme check is what stops a shortener from becoming an open redirect to
    ``javascript:`` or ``data:`` URLs.
    """
    cleaned = value.strip()
    if len(cleaned) > URL_MAX_LENGTH:
        raise ValueError(f"URL must be at most {URL_MAX_LENGTH} characters")

    parts = urlsplit(cleaned)
    if parts.scheme.lower() not in {"http", "https"}:
        raise ValueError("URL must start with http:// or https://")
    if any(char.isspace() for char in cleaned):
        raise ValueError("URL must not contain whitespace")
    if parts.username is not None or parts.password is not None:
        raise ValueError("URL must not include credentials")
    if not parts.hostname:
        raise ValueError("URL must include a host")
    return cleaned
