"""Short-code rules: what may be chosen, and how a code is generated."""

import re
import secrets

from app.models import CODE_MAX_LENGTH

# Crockford-like alphabet: no 0/O or 1/l, so a code read aloud is unambiguous.
ALPHABET = "23456789abcdefghijkmnopqrstuvwxyz"
ALIAS_MIN_LENGTH = 3
_ALIAS_BODY = rf"[A-Za-z0-9][A-Za-z0-9_-]{{{ALIAS_MIN_LENGTH - 1},{CODE_MAX_LENGTH - 1}}}"
ALIAS_PATTERN = re.compile(rf"^{_ALIAS_BODY}$")

# These clash with real routes. Compared case-insensitively.
RESERVED_CODES = frozenset({"api", "docs", "redoc", "health", "static"})


def validate_alias(value: str) -> str:
    """Return a cleaned custom alias, or raise ValueError with a message for the client."""
    cleaned = value.strip()
    if cleaned == "":
        raise ValueError("Alias cannot be blank")
    if ALIAS_PATTERN.fullmatch(cleaned) is None:
        raise ValueError(
            f"Alias must be {ALIAS_MIN_LENGTH}-{CODE_MAX_LENGTH} characters "
            "and use only letters, numbers, '_' or '-'"
        )
    if cleaned.lower() in RESERVED_CODES:
        raise ValueError("This alias is reserved")
    return cleaned


def is_code_syntax(value: str) -> bool:
    """True when a path segment could be a short code. Used to 404 junk paths quietly."""
    return ALIAS_PATTERN.fullmatch(value) is not None


def generate_code(length: int = 7) -> str:
    """Return a random short code. Retries if it happens to spell a reserved word."""
    if length < ALIAS_MIN_LENGTH or length > CODE_MAX_LENGTH:
        raise ValueError(f"code length must be between {ALIAS_MIN_LENGTH} and {CODE_MAX_LENGTH}")
    for _ in range(32):
        code = "".join(secrets.choice(ALPHABET) for _ in range(length))
        if code.lower() not in RESERVED_CODES:
            return code
    raise RuntimeError("could not generate a short code")
