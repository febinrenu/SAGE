# Operations

## Run locally

```bash
make setup
cp .env.example .env
make ingest-from-snapshot   # parse the knowledge base and rebuild the evidence store, no key
make serve
curl -s localhost:8000/api/v1/ready
```

The default profile is `extractive`, which needs no API key. `make ingest` only parses the
documents; with no claims loaded, `/ask` answers 503 "no evidence loaded".

The web app runs separately (`make web-setup`, then `make web-dev`, on port 3000); see
`frontend/README.md`.

## Docker

```bash
docker compose up --build
docker compose --profile ollama up --build   # also starts a local model server
```

Compose uses the development settings and the extractive profile, stores the SQLite database in
a named volume, and parses the knowledge base on start (`SAGE_INGEST_ON_START=true`). The image
downloads the embedding model at build time.

Verified on 15 November 2026 (Docker Desktop 29.6 on Windows): `docker compose build` builds both
images (API about 430 MB, web app about 330 MB), `docker compose up` brings both containers to
healthy, the API reports ready, and a question asked through the web app is answered with
citations. An earlier attempt failed only because the machine's Docker Engine settings forced
container DNS to public resolvers the containers could not reach. If a build fails resolving
`pypi.org` or `registry.npmjs.org`, remove any `"dns"` entry from Docker Desktop's Docker Engine
settings so containers use Docker's own resolver.

## PostgreSQL

SQLite is the default. Set `DATABASE_URL` to a PostgreSQL URL to use PostgreSQL. This was checked
on PostgreSQL 16: the database-backed tests (integration, API and security, 189 tests) pass,
and loading the committed snapshot reproduces the same fact states and the same conflict counts
as on SQLite. To run the tests against another database, set `SAGE_TEST_DATABASE_URL`; CI does
this in its `postgres` job, which passes on GitHub on every push.

## Production settings

`config.settings.prod` refuses to start without `SECRET_KEY`, `ALLOWED_HOSTS` and
`SAGE_API_KEYS`. The image's default command uses it and serves with gunicorn on port 8000.

## Environment variables

| Variable | Purpose |
|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.dev`, `.test` or `.prod` |
| `SECRET_KEY`, `ALLOWED_HOSTS` | required in production |
| `DATABASE_URL` | SQLite by default; PostgreSQL with `postgres://...` |
| `SAGE_API_KEYS` | comma-separated bearer keys; empty disables authentication |
| `SAGE_CORS_ORIGINS` | comma-separated allowed origins |
| `SAGE_LOG_LEVEL` | `INFO` by default |
| `SAGE_LLM_PROFILE`, `SAGE_INGEST_LLM_PROFILE`, `SAGE_ANSWER_LLM_PROFILE` | provider profiles |
| `GROQ_API_KEY_1` to `GROQ_API_KEY_4`, `NVIDIA_API_KEY`, `GEMINI_API_KEY` | provider keys (NVIDIA and Gemini optional) |
| `SAGE_ALLOW_PROFILE_OVERRIDE` | lets a request choose its model profile (`options.profile`); on by default in development, off in production |
| `SAGE_BUILD_SHA` | optional build identifier (for example the git commit) shown by the overview route |

## Retrieval index

The index is built in process on first use (or by the first call to `/api/v1/ready`) from the
public passages in the database. BM25 is computed on the fly; passage embeddings come from a
content-addressed cache under `data/derived/cache/`, so only text not seen before reaches the
model. The first build on a fresh checkout embeds every passage (a minute or two on CPU);
later builds reuse the cache. `/api/v1/ready` reports `no public passages are indexed; run
ingestion first` until ingestion has run, and recovers by itself afterwards.

## Logs

One JSON object per line on stderr, with `ts`, `level`, `logger`, `message` and, inside a
request, `request_id`. `sage.access` logs one line per request (method, path, status,
duration). Find everything about one request by grepping its id.

## Throttling

The limiter is in process memory. Run one worker if you need an exact limit; with several
workers each enforces the limit on its own.

## Checks

`make check` runs lint, type checking, the import contracts and the tests. CI runs the same
steps plus the knowledge-base hash check, `pip-audit` and the secret scan, with no API keys.
