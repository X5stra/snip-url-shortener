"""HTTP contract: status codes, payloads, and the redirect click log."""

from datetime import datetime

import pytest


def _create(client, url: str = "https://example.com/docs", alias: str | None = None):
    body: dict[str, str] = {"url": url}
    if alias is not None:
        body["alias"] = alias
    return client.post("/api/links", json=body)


class TestCreate:
    def test_generates_a_code_and_a_short_url(self, client) -> None:
        response = _create(client, "https://example.com/docs?q=1")
        assert response.status_code == 201
        body = response.json()
        assert body["url"] == "https://example.com/docs?q=1"
        assert body["click_count"] == 0
        assert len(body["code"]) == 7
        assert body["short_url"] == f"http://testserver/{body['code']}"
        datetime.fromisoformat(body["created_at"])

    def test_uses_a_custom_alias(self, client) -> None:
        response = _create(client, alias="launch-notes")
        assert response.status_code == 201
        assert response.json()["code"] == "launch-notes"

    def test_blank_alias_is_treated_as_omitted(self, client) -> None:
        response = _create(client, alias="   ")
        assert response.status_code == 201
        assert response.json()["code"] != ""

    def test_same_destination_can_be_shortened_twice(self, client) -> None:
        first = _create(client).json()["code"]
        second = _create(client).json()["code"]
        assert first != second

    def test_duplicate_alias_is_a_conflict(self, client) -> None:
        assert _create(client, alias="taken").status_code == 201
        response = _create(client, url="https://example.com/other", alias="taken")
        assert response.status_code == 409
        assert response.json()["detail"] == "That alias is already in use"

    @pytest.mark.parametrize(
        "url",
        [
            "not a url",
            "ftp://example.com/file",
            "javascript:alert(1)",
            "http://",
            "https://user:secret@example.com/private",
            "https://example.com/a b",
        ],
    )
    def test_invalid_url_is_422(self, client, url: str) -> None:
        response = _create(client, url=url)
        assert response.status_code == 422

    @pytest.mark.parametrize("alias", ["ab", "-bad", "has space", "api", "DOCS", "static"])
    def test_invalid_alias_is_422(self, client, alias: str) -> None:
        assert _create(client, alias=alias).status_code == 422

    def test_unknown_field_is_rejected(self, client) -> None:
        response = client.post("/api/links", json={"url": "https://example.com", "name": "nope"})
        assert response.status_code == 422

    def test_missing_url_is_422(self, client) -> None:
        assert client.post("/api/links", json={}).status_code == 422

    def test_url_longer_than_2048_characters_is_422(self, client) -> None:
        url = "https://example.com/" + ("a" * 3000)
        assert _create(client, url=url).status_code == 422

    def test_trims_the_url_and_keeps_the_query_string(self, client) -> None:
        response = _create(client, url="  https://example.com/a?b=1#frag  ")
        assert response.status_code == 201
        assert response.json()["url"] == "https://example.com/a?b=1#frag"


class TestRedirect:
    def test_redirects_and_records_referrer_and_user_agent(self, client) -> None:
        code = _create(client, url="https://example.com/landing?ok=1", alias="hop").json()["code"]
        response = client.get(
            f"/{code}",
            headers={"Referer": "https://news.example/story", "User-Agent": "SnipTest/1.0"},
            follow_redirects=False,
        )
        assert response.status_code == 302
        assert response.headers["location"] == "https://example.com/landing?ok=1"

        stats = client.get(f"/api/links/{code}").json()
        assert stats["click_count"] == 1
        assert stats["recent_clicks"][0]["referrer"] == "https://news.example/story"
        assert stats["recent_clicks"][0]["user_agent"] == "SnipTest/1.0"
        datetime.fromisoformat(stats["recent_clicks"][0]["clicked_at"])

    def test_missing_headers_are_stored_as_null(self, client) -> None:
        code = _create(client, alias="bare").json()["code"]
        # TestClient sends its own user agent, so override it with an empty value.
        response = client.get(f"/{code}", headers={"User-Agent": ""}, follow_redirects=False)
        assert response.status_code == 302
        click = client.get(f"/api/links/{code}").json()["recent_clicks"][0]
        assert click["referrer"] is None
        assert click["user_agent"] is None

    def test_each_visit_counts(self, client) -> None:
        code = _create(client, alias="counter").json()["code"]
        for index in range(3):
            client.get(f"/{code}", headers={"User-Agent": f"visit-{index}"}, follow_redirects=False)
        stats = client.get(f"/api/links/{code}?recent=2").json()
        assert stats["click_count"] == 3
        assert len(stats["recent_clicks"]) == 2
        assert stats["recent_clicks"][0]["user_agent"] == "visit-2"
        assert stats["recent_clicks"][1]["user_agent"] == "visit-1"

    def test_unknown_code_is_404(self, client) -> None:
        response = client.get("/missing", follow_redirects=False)
        assert response.status_code == 404
        assert response.json()["detail"] == "Short link not found"

    @pytest.mark.parametrize("path", ["/ab", "/has.dot", "/favicon.ico"])
    def test_paths_that_are_not_codes_are_404(self, client, path: str) -> None:
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 404


class TestStatsAndList:
    def test_list_is_newest_first_and_includes_click_counts(self, client) -> None:
        older = _create(client, url="https://example.com/older", alias="older").json()
        newer = _create(client, url="https://example.com/newer", alias="newer").json()
        client.get("/older", follow_redirects=False)

        listed = client.get("/api/links").json()
        assert [item["code"] for item in listed] == [newer["code"], older["code"]]
        by_code = {item["code"]: item["click_count"] for item in listed}
        assert by_code == {"older": 1, "newer": 0}

    def test_unknown_link_stats_are_404(self, client) -> None:
        response = client.get("/api/links/missing")
        assert response.status_code == 404
        assert response.json()["detail"] == "Short link not found"

    def test_list_limit_is_bounded(self, client) -> None:
        assert client.get("/api/links?limit=0").status_code == 422
        assert client.get("/api/links?limit=501").status_code == 422
        _create(client, alias="one")
        _create(client, alias="two")
        assert len(client.get("/api/links?limit=1").json()) == 1


class TestDelete:
    def test_delete_removes_the_link_and_frees_the_alias(self, client) -> None:
        _create(client, alias="temp")
        client.get("/temp", follow_redirects=False)

        response = client.delete("/api/links/temp")
        assert response.status_code == 204
        assert response.content == b""
        assert client.get("/api/links/temp").status_code == 404
        assert client.get("/temp", follow_redirects=False).status_code == 404
        assert _create(client, alias="temp").status_code == 201

    def test_delete_missing_link_is_404(self, client) -> None:
        response = client.delete("/api/links/missing")
        assert response.status_code == 404
        assert response.json()["detail"] == "Short link not found"


class TestMeta:
    def test_health(self, client) -> None:
        assert client.get("/api/health").json() == {"status": "ok"}

    def test_openapi_documents_the_api(self, client) -> None:
        response = client.get("/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        assert schema["info"]["title"] == "Snip"
        assert "/api/links" in schema["paths"]
        assert "/api/links/{code}" in schema["paths"]
        assert "/{code}" in schema["paths"]
        assert "get" in schema["paths"]["/{code}"]

    def test_docs_are_served(self, client) -> None:
        response = client.get("/docs")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
