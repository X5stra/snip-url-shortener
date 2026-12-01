# Snip

[![CI](https://github.com/X5stra/snip-url-shortener/actions/workflows/ci.yml/badge.svg)](https://github.com/X5stra/snip-url-shortener/actions/workflows/ci.yml)

Snip is a small URL shortener. Paste a long link, get a short one, and see how many times it was opened. It is a single FastAPI app with a SQLite database and a plain HTML frontend, so the whole project can be read in an afternoon.

## Features

- Shorten an `http` or `https` URL, with an optional custom alias
- Generated codes avoid ambiguous characters (`0`/`O`, `1`/`l`)
- `GET /{code}` redirects and records the click (time, referrer, user agent)
- List every link with its click count, or inspect one link's recent clicks
- Delete a link and its click history
- A small web UI: shorten, copy, browse, delete
- Interactive OpenAPI docs at `/docs`

## Tech stack

- Python 3.11+
- [FastAPI](https://fastapi.tiangolo.com/) for the HTTP API and the docs
- [SQLAlchemy](https://www.sqlalchemy.org/) 2 with SQLite
- [Pydantic](https://docs.pydantic.dev/) for request validation
- HTML, CSS, and JavaScript served by FastAPI, with no build step
- pytest, Ruff, Docker, GitHub Actions

## Architecture

A request hits one of three edges: the static page, the JSON API, or the public redirect. All three sit in one process. Routes stay thin and call service functions, which own the SQL.

```mermaid
flowchart TD
  visitor[Visitor] -->|"GET /{code}"| redirect[Redirect route]
  you[Browser UI] -->|JSON| api[Links API]
  redirect --> service[Service layer]
  api --> service
  service --> links[(links)]
  service --> clicks[(clicks)]
```

`GET /{code}` looks up the code, writes a click row, and answers **302 Found**. A 301 would be cached by browsers, and later visits would never reach Snip, so the count would stall. The redirect only sends people to URLs that were accepted as `http` or `https`, which keeps `javascript:` and `data:` links out of the database.

ORM models and API schemas are separate. The tables can grow columns that the JSON does not have to expose.

SQLite foreign keys are off unless a connection turns them on. Snip sets `PRAGMA foreign_keys=ON` for every connection, and the ORM also cascades click rows when a link is deleted.

Endpoints that touch the database are plain `def` functions. FastAPI then runs them in a thread pool, so the synchronous SQLAlchemy calls do not block the event loop.

## Project layout

```
app/
  main.py            # app, static files, health check
  config.py          # DATABASE_URL, CODE_LENGTH
  database.py        # engine, sessions, SQLite pragmas
  models.py          # Link and Click tables
  schemas.py         # request and response models
  codes.py           # alias rules and code generation
  urls.py            # http(s) URL checks
  services.py        # create, list, click, delete
  routers/           # JSON routes and the redirect
  static/            # the browser UI
tests/               # pytest, against a temporary database
```

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. API docs are at http://127.0.0.1:8000/docs.

`make run`, `make test`, and `make lint` wrap the same commands.

Optional environment variables (see `.env.example`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./snip.db` | SQLAlchemy database URL |
| `CODE_LENGTH` | `7` | Length of generated codes, from 3 to 32 |

## Run with Docker

```bash
docker compose up --build
```

The app listens on port 8000. The SQLite file lives in the `snip-data` volume at `/data/snip.db`, so links survive a container restart. The image runs as a non-root user and includes a health check against `/api/health`.

## API

Create a link:

```bash
curl -s -X POST http://127.0.0.1:8000/api/links \
  -H 'content-type: application/json' \
  -d '{"url":"https://example.com/docs","alias":"docs-intro"}'
```

```json
{
  "code": "docs-intro",
  "url": "https://example.com/docs",
  "short_url": "http://127.0.0.1:8000/docs-intro",
  "created_at": "2026-12-01T04:32:00.000000Z",
  "click_count": 0
}
```

Omit `alias` to get a generated code. A taken alias is **409**. A bad URL or alias is **422**.

```bash
curl -s http://127.0.0.1:8000/api/links
curl -s http://127.0.0.1:8000/api/links/docs-intro
curl -s -o /dev/null -D - http://127.0.0.1:8000/docs-intro
curl -s -X DELETE http://127.0.0.1:8000/api/links/docs-intro
```

`GET /api/links/{code}` includes `click_count` and `recent_clicks` (referrer, user agent, timestamp). Timestamps are UTC. `?recent=10` changes how many clicks come back, up to 100. `GET /api/links?limit=50` returns up to 50 links, newest first (the cap is 500).

Unknown codes are **404**, including on the redirect. Alias rules: 3–32 characters, letters, numbers, `_` and `-`, and not a reserved name (`api`, `docs`, `redoc`, `health`, `static`).

## Tests

```bash
pytest
node --test tests/test_selection.mjs
ruff check .
ruff format --check .
```

The suite covers created links, duplicate aliases, invalid URLs (including `javascript:` and embedded credentials), unknown codes, click recording, list order, deletion, the OpenAPI document, and the static page. Tests use a temporary SQLite file so they do not touch a database you created by running the app.

## What I learned, and what I would do next

Building the redirect taught me to pick the status code from the behavior I wanted, not from habit. Permanent redirects look tidy and then silently drop analytics. The same pass made the URL check feel like a security boundary: a shortener will send people wherever it stored, so the scheme has to be decided before anything is saved.

I would add, in roughly this order:

- Accounts, so links belong to someone and the delete button is not public
- Postgres, once more than one process is writing clicks
- Rate limits and a maximum number of links, so the open API cannot be filled up
- Expiring links and a click cap
- Storing a parsed device instead of the raw User-Agent, and ignoring obvious bots

Snip is intentionally one user, one file, one process. Those limits are why the code stays short enough to explain.
