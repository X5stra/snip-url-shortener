"""URL and alias rules, without going through HTTP."""

import pytest

from app.codes import ALPHABET, RESERVED_CODES, generate_code, validate_alias
from app.urls import validate_url


class TestValidateUrl:
    @pytest.mark.parametrize(
        "url",
        [
            "https://example.com",
            "http://localhost:3000/path",
            "https://example.com/a/b?q=1&x=2#section",
            "https://127.0.0.1/health",
            "HTTP://EXAMPLE.COM/Docs",
        ],
    )
    def test_accepts_http_urls(self, url: str) -> None:
        assert validate_url(f"  {url}  ") == url

    @pytest.mark.parametrize(
        ("url", "message"),
        [
            ("not a url", "http:// or https://"),
            ("ftp://example.com/file", "http:// or https://"),
            ("javascript:alert(1)", "http:// or https://"),
            ("data:text/html,hi", "http:// or https://"),
            ("http://", "host"),
            ("https://", "host"),
            ("https://user:secret@example.com", "credentials"),
            ("https://example.com/a b", "whitespace"),
            ("https://example.com/" + ("a" * 3000), "2048"),
        ],
    )
    def test_rejects_bad_urls(self, url: str, message: str) -> None:
        with pytest.raises(ValueError, match=message):
            validate_url(url)


class TestValidateAlias:
    def test_strips_and_keeps_case(self) -> None:
        assert validate_alias("  Launch-Notes  ") == "Launch-Notes"

    @pytest.mark.parametrize(
        "alias",
        ["ab", "a", "-bad", "has space", "dot.name", "looks/like/path"],
    )
    def test_rejects_shape(self, alias: str) -> None:
        with pytest.raises(ValueError, match="Alias must be"):
            validate_alias(alias)

    @pytest.mark.parametrize("alias", sorted(RESERVED_CODES))
    def test_rejects_reserved_names_regardless_of_case(self, alias: str) -> None:
        with pytest.raises(ValueError, match="reserved"):
            validate_alias(alias.upper())


class TestGenerateCode:
    def test_uses_the_unambiguous_alphabet(self) -> None:
        code = generate_code(7)
        assert len(code) == 7
        assert set(code) <= set(ALPHABET)
        assert code.lower() not in RESERVED_CODES

    def test_rejects_lengths_outside_the_alias_rules(self) -> None:
        with pytest.raises(ValueError):
            generate_code(2)
