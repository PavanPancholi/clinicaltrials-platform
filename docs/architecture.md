# Architecture and design decisions

## Overview

```mermaid
flowchart LR
  browser([Browser]) -->|HTTP| web[nginx<br/>React app + proxy]
  web -->|/api| api[FastAPI]
  api --> db[(PostgreSQL)]
  api -->|cache, rate limits| redis[(Redis)]
  api -->|queue import| redis
  redis --> worker[Celery worker]
  beat[Celery beat<br/>nightly refresh] --> redis
  worker --> db
  worker -->|40 requests/min| ctgov[ClinicalTrials.gov API v2]
  api -.->|only when a trial<br/>is not stored yet| ctgov
```

The backend has three layers. `app/api` handles HTTP, `app/services` holds the logic and knows nothing
about HTTP, and `app/models.py` maps the tables. Celery tasks and the command line call the same services.

## What happens in an import

```mermaid
sequenceDiagram
  actor R as Researcher
  participant A as API
  participant Q as Redis queue
  participant W as Worker
  participant C as ClinicalTrials.gov
  participant D as PostgreSQL
  R->>A: POST /imports {condition}
  A->>D: insert job (queued)
  A->>Q: job ID
  A-->>R: 202 Accepted
  loop each page of 200 studies
    W->>C: GET /studies?pageToken=…
    C-->>W: JSON
    W->>D: upsert trials + progress, commit
  end
  W->>D: job succeeded
  W->>Q: increase cache version
  R->>A: GET /imports (polling)
```

## What happens to a question

```mermaid
sequenceDiagram
  actor U as User
  participant A as API
  participant M as Claude
  participant D as PostgreSQL
  U->>A: "How many phase 3 asthma trials are recruiting?"
  A->>M: question
  M-->>A: search filters (structured output)
  A->>A: validate filters
  A->>D: count, and fetch the 8 best matches
  A->>M: question + counts + 8 trials
  M-->>A: answer with citations
  A-->>U: answer, quotes, and a link to the search used
```

## Data model

```mermaid
erDiagram
  users ||--o{ refresh_tokens : has
  users ||--o{ collections : owns
  users |o--o{ import_jobs : requests
  collections ||--o{ collection_items : contains
  trials ||--o{ collection_items : "saved in"
  trials {
    string nct_id PK
    text brief_title
    text[] phases
    text[] conditions
    text[] countries
    jsonb interventions
    int enrollment_count
    date start_date
    tsvector search_vector
  }
```

## Decisions, and what they cost

**Copy trials into PostgreSQL instead of passing searches through to ClinicalTrials.gov.**
The upstream API allows roughly 50 requests a minute and cannot compute medians or trends. With local
data, search and analytics are fast and still work when the upstream is down. The cost is that data can
be out of date, so every trial shows when it was copied, and a nightly job refreshes saved trials.

**PostgreSQL full-text search instead of Elasticsearch.**
One database is enough at this size: a GIN index answers a two-word search over 100,000 trials in about
2 ms. It gives stemming, phrases and weighted ranking. It does not correct typos or know synonyms; those
would be reasons to add a search engine.

**Arrays for conditions, phases and countries instead of join tables.**
These lists arrive with a trial, are replaced with it, and have no attributes of their own. Arrays keep an
import to one upsert statement, and GIN indexes make them searchable. If conditions needed their own data,
such as a disease hierarchy, they should become a table.

**Synchronous SQLAlchemy instead of async.**
FastAPI runs these endpoints in a thread pool, and Celery can reuse the same service code. Async would
help with thousands of slow simultaneous connections, which this application does not have.

**Short access tokens in memory, and rotating refresh tokens in an HttpOnly cookie.**
JavaScript cannot read the long-lived token. Each refresh token works once; if a used one comes back, it
was copied, so the whole login is revoked. The role is read from the database on every request, not from
the token, so a role change works immediately at the cost of one primary-key lookup.

**A version number in every cache key instead of deleting keys.**
An import can change any dashboard result. Increasing one number makes all old entries unreachable, and
they expire on their own.

**Redis outages are not fatal.**
Without Redis, the cache computes every time and the rate limiter lets requests through. That puts
availability ahead of strict limits. Imports do need Redis, and answer 503.

**A sliding window for rate limits.**
Fixed one-minute counters allow twice the limit around each reset. Weighting the previous minute's counter
fixes that with two small keys per client.

**Import tasks can safely run twice.**
A task is acknowledged only after it finishes, so a crashed worker's job is delivered again. Upserts by NCT
ID make the repeat harmless, and finished jobs are skipped.

**Medians next to totals.**
Enrollment is very skewed. One registry with a million people outweighs thousands of ordinary trials, so
the dashboard also shows the median.

**The language model proposes a search and PostgreSQL does the counting.**
The model never writes SQL. It fills in the same filters a person can set, and they pass the same validation.
Counts come from the database, because models are unreliable at counting. Quotes come from the Claude API's
citations feature, which extracts them from the text it was sent, so a quote cannot be invented. The model can still
draw a wrong conclusion from a correct quote, which is why the page shows the quotes and the search that was used.

**Daily limits on questions fail closed.**
Every other use of Redis lets requests through during an outage. This one refuses, because it is the only cap on
spending.

## Complexity of the main queries

| Query | How | Cost |
|---|---|---|
| Text search | GIN index on `search_vector` | grows with matches, not with table size |
| Browse by date or size | B-tree in the same order as the sort | reads one page; counting the total scans an index |
| Deep pages | `OFFSET` | grows with the offset, so pages stop at 500 |
| Dashboard | aggregates over all matches | linear in matches, therefore cached |

## Known limits

- Questions have been tested against simulated Claude API responses only. How good the answers are has not been
  measured yet; that needs a set of questions with known answers.
- A question about details of many trials is answered from the 8 best matches, and the page says so.
- Filters on conditions work through text search, not through a controlled vocabulary such as MeSH.
- Rate limits are per IP address, so people behind one office network share a limit.
- There is no email verification or password reset, because the project has no mail service.
