# ClinicalTrials Intelligence Platform

Search, compare and analyze real clinical trials from [ClinicalTrials.gov](https://clinicaltrials.gov).

[![CI](https://github.com/PavanPancholi/clinicaltrials-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/PavanPancholi/clinicaltrials-platform/actions/workflows/ci.yml)

![Search results with three trials picked for comparison](docs/images/search.png)

| Compare | Dashboard |
|---|---|
| ![Three trials side by side with their timelines](docs/images/compare.png) | ![Trends, phases and sponsors](docs/images/dashboard.png) |

ClinicalTrials.gov answers "find me this trial" well, but not "how do these four trials differ?" or "how has
enrollment in this disease changed?". This platform copies trials into its own database so those questions
have quick answers.

## What it does

- **Search** with stemming, phrases and exclusions, plus filters for status, phase, country, dates, size and sponsor
- **Compare** two to four trials side by side, with differences highlighted and timelines on one axis
- **Dashboard** of enrollment trends, phases, sponsors and countries for any search
- **Collections** of saved trials with private notes
- **Plain-English questions** answered from the stored trials, with a quote for every source (optional, off by default)
- **PDF reports** of a comparison or a collection
- **Background imports** from ClinicalTrials.gov with live progress, and a nightly refresh of saved trials
- **Three roles**: viewers search and save, researchers also import, admins also manage users
- **REST API** with interactive documentation at `/api/docs`

## Performance

Measured on 100,000 synthetic trials (4 cores, PostgreSQL 16, requests in process without a network):

| | Median | 95th percentile |
|---|---:|---:|
| Find two words with an `ILIKE` scan (SQL only) | 1,007 ms | 1,290 ms |
| Find two words with the full-text index (SQL only) | **2 ms** | 3 ms |
| Dashboard over all trials, computed | 706 ms | 797 ms |
| Dashboard over all trials, from the Redis cache | **4 ms** | 8 ms |
| Complete search request, two words | 11 ms | 14 ms |

The two ways of searching are not identical: `ILIKE` looks for the letters anywhere in the title and summary,
while the index matches whole words and their stems in more fields. Repeat the measurements with
[`backend/benchmarks/run.py`](backend/benchmarks/run.py).

## Run it

You need Docker.

```bash
git clone https://github.com/PavanPancholi/clinicaltrials-platform
cd clinicaltrials-platform
docker compose up --build --detach --wait

# Load real trials (about 10 seconds) and create an admin account
docker compose exec api python -m app.cli import "type 2 diabetes" --max 1000
docker compose exec api python -m app.cli create-admin you@example.com
```

Open <http://localhost:8080>. API documentation is at <http://localhost:8080/api/docs>.

Stop it with `docker compose down`. Your data is kept; add `--volumes` to delete it too.

For a public deployment, copy `.env.example` to `.env`, fill it in, and put HTTPS in front.

### Switch on plain-English questions (optional)

This feature uses the [Claude API](https://platform.claude.com), which bills you per question. With the default
model, Claude Haiku 5.5, a question should cost well under one cent; that is an estimate from list prices, not a
measurement. Create a key, then:

```bash
echo "CTIP_ANTHROPIC_API_KEY=your-key" >> .env
docker compose up --detach --wait
```

An "Ask" page appears for everyone, and logged-in users can ask. Limits of 30 questions a day per user and 200 for
the whole site keep costs bounded. Without a key, everything else works as before.

## Architecture

```mermaid
flowchart LR
  browser([Browser]) --> web[nginx + React]
  web --> api[FastAPI]
  api --> db[(PostgreSQL)]
  api --> redis[(Redis)]
  redis --> worker[Celery worker]
  worker --> db
  worker --> ctgov[ClinicalTrials.gov API]
  api -.->|optional| claude[Claude API]
```

[docs/architecture.md](docs/architecture.md) explains each design decision, what it costs, and the known limits.

| Part | Built with |
|---|---|
| API | Python, FastAPI, SQLAlchemy, Alembic, Pydantic |
| Data | PostgreSQL full-text search, Redis |
| Background work | Celery |
| Questions | Claude API with structured outputs and citations |
| Frontend | React, TypeScript, TanStack Query, Recharts |
| Quality | Pytest, Vitest, mypy, Ruff, ESLint, GitHub Actions |

## Develop

You need [uv](https://docs.astral.sh/uv/), Node 22, and PostgreSQL and Redis on their default ports. The
database user is `ctip` with password `ctip`, and it owns the databases `ctip` and `ctip_test`.

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload               # http://localhost:8000
uv run celery -A app.worker.celery_app worker      # in a second terminal, for imports

cd frontend
npm install
npm run dev                                        # http://localhost:5173
```

```bash
cd backend && uv run pytest     # unit tests, and integration tests on real PostgreSQL and Redis
cd frontend && npm test
```

Pushing a tag such as `v1.0.0` publishes both images to the GitHub Container Registry.

## Data and medical disclaimer

Trial records come from ClinicalTrials.gov, a service of the U.S. National Library of Medicine, which does not
endorse this project. Records are written by study sponsors and may be out of date. This project is for research
and education. It is not medical advice.
