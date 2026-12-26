"""Measures what the search index and the Redis cache are worth.

    CTIP_DATABASE_URL=postgresql+psycopg://ctip:ctip@localhost:5432/ctip_bench \
        python -m benchmarks.run --trials 100000

Requests go through the whole FastAPI application in process, so times include validation and JSON
but no network. Reported: median and 95th percentile.
"""

import argparse
import logging
import statistics
import time
from collections.abc import Callable

from fastapi.testclient import TestClient
from sqlalchemy import ColumnElement, func, or_, select

from app.api.deps import limit_requests
from app.db import SessionLocal
from app.main import app
from app.models import Trial
from app.redis import get_redis
from app.schemas.trials import TrialFilters
from app.services.trials import build_conditions
from benchmarks.synthetic import fill


def measure(
    run: Callable[[], object], repeats: int, before: Callable[[], object] = lambda: None
) -> str:
    before()
    run()  # warm up connections and PostgreSQL's page cache
    times = []
    for _ in range(repeats):
        before()
        started = time.perf_counter()
        run()
        times.append((time.perf_counter() - started) * 1000)
    p95 = statistics.quantiles(times, n=20)[-1]
    return f"{statistics.median(times):8.1f} ms {p95:8.1f} ms"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=100_000)
    parser.add_argument("--repeats", type=int, default=30)
    args = parser.parse_args()
    fill(args.trials)
    logging.disable(logging.CRITICAL)
    app.dependency_overrides[limit_requests] = lambda: None

    with TestClient(app) as api, SessionLocal() as db:

        def get(path: str) -> Callable[[], object]:
            def run() -> None:
                assert api.get("/api/v1" + path).status_code == 200

            return run

        def count_matches(*where: ColumnElement[bool]) -> Callable[[], object]:
            """Count matches, which has to look at every one: no early exit after 20 rows."""

            def run() -> None:
                db.scalar(select(func.count()).select_from(Trial).where(*where))
                db.rollback()

            return run

        by_scan = count_matches(
            *(
                or_(Trial.brief_title.ilike(w), Trial.brief_summary.ilike(w))
                for w in ("%alomab%", "%melanoma%")
            )
        )
        by_index = count_matches(*build_conditions(TrialFilters(q="alomab melanoma")))

        clear = get_redis().flushdb
        rows = {
            "Find two words, ILIKE scan (SQL only)": measure(by_scan, 10),
            "Find two words, GIN index (SQL only)": measure(by_index, args.repeats),
            "Search for two words": measure(get("/trials?q=alomab+melanoma"), args.repeats),
            "Search with 3 filters": measure(
                get("/trials?q=alomab&status=RECRUITING&phase=PHASE2"), args.repeats
            ),
            "Browse, no filters": measure(get("/trials?sort=updated"), args.repeats),
            "Dashboard, all trials, not cached": measure(
                get("/analytics/overview"), max(args.repeats // 3, 5), clear
            ),
            "Dashboard, one drug, not cached": measure(
                get("/analytics/overview?q=alomab"), args.repeats, clear
            ),
            "Dashboard, all trials, cached": measure(get("/analytics/overview"), args.repeats),
        }
    print(f"{args.trials:,} synthetic trials\n{'':44}{'median':>11} {'p95':>11}")
    for name, result in rows.items():
        print(f"{name:44}{result}")


if __name__ == "__main__":
    main()
