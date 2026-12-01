"""The browser UI is static files served by the same app."""


def test_home_page_offers_the_shortener(client) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    page = response.text
    assert "<h1>Snip</h1>" in page
    assert 'id="create-form"' in page
    assert 'href="/docs"' in page


def test_static_assets_are_served(client) -> None:
    css = client.get("/static/styles.css")
    script = client.get("/static/app.js")
    selection = client.get("/static/selection.js")
    icon = client.get("/static/favicon.svg")

    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"]
    assert selection.status_code == 200
    assert "javascript" in selection.headers["content-type"]
    assert icon.status_code == 200
    assert "image/svg+xml" in icon.headers["content-type"]


def test_home_page_is_not_captured_by_the_redirect(client) -> None:
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 200
    assert "location" not in response.headers
