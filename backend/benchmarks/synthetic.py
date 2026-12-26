"""Fills a database with invented trials, for measuring performance at a realistic size.

The text is random words, so results say nothing about medicine. Never run it on a database that
holds real trials; it refuses to.
"""

import random
from datetime import date, timedelta
from typing import Any

from sqlalchemy import func, insert, select, text

from app.db import SessionLocal
from app.models import Trial

CONDITIONS = [
    f"{kind} {site}"
    for kind in ("Chronic", "Acute", "Advanced", "Recurrent", "Pediatric", "Metastatic")
    for site in ("Asthma", "Diabetes", "Lymphoma", "Hepatitis", "Migraine", "Arthritis", "Melanoma")
]
DRUGS = [
    a + b
    for a in ("Alo", "Bexa", "Cori", "Dura", "Emo", "Fena")
    for b in ("mab", "tinib", "statin", "cillin")
]
COUNTRIES = [
    "United States",
    "France",
    "Canada",
    "China",
    "Germany",
    "Spain",
    "Brazil",
    "India",
    "Peru",
]
STATUSES = ["COMPLETED"] * 5 + ["RECRUITING"] * 2 + ["TERMINATED", "UNKNOWN", "NOT_YET_RECRUITING"]
PHASES = [["PHASE1"], ["PHASE2"], ["PHASE3"], ["PHASE4"], ["PHASE1", "PHASE2"], ["NA"], ["NA"]]
WORDS = [
    f"{a}{b}"
    for a in ("tre", "pla", "ran", "cli", "obs", "mea", "sur")
    for b in ("vent", "dose", "ment", "group", "week", "score")
]


def make_row(rng: random.Random, number: int) -> dict[str, Any]:
    condition, drug = rng.choice(CONDITIONS), rng.choice(DRUGS)
    start = date(2002, 1, 1) + timedelta(days=rng.randrange(8800))
    return {
        "nct_id": f"NCT{number:08d}",
        "brief_title": f"{drug} in {condition}: {' '.join(rng.choices(WORDS, k=6))}",
        "brief_summary": " ".join(rng.choices([*WORDS, condition], k=120)),
        "overall_status": rng.choice(STATUSES),
        "study_type": "INTERVENTIONAL",
        "phases": rng.choice(PHASES),
        "sponsor_name": f"Synthetic Sponsor {int(rng.paretovariate(0.7)) % 3000}",
        "sponsor_class": rng.choice(["INDUSTRY", "OTHER", "OTHER", "NIH"]),
        "conditions": [condition],
        "keywords": rng.choices(WORDS, k=4),
        "countries": sorted(rng.sample(COUNTRIES, rng.choice([1, 1, 1, 2, 4]))),
        "location_count": rng.randrange(1, 60),
        "interventions": [{"type": "DRUG", "name": drug, "description": None}],
        "primary_outcomes": [{"measure": "Score", "time_frame": "12 weeks"}],
        "enrollment_count": int(rng.lognormvariate(4.2, 1.3)),
        "enrollment_type": "ACTUAL" if start.year < 2023 else "ESTIMATED",
        "start_date": start,
        "completion_date": start + timedelta(days=rng.randrange(100, 2500)),
        "last_update_posted": start + timedelta(days=rng.randrange(0, 2500)),
        "has_results": rng.random() < 0.2,
    }


def fill(count: int) -> None:
    rng = random.Random(7)
    with SessionLocal() as db:
        existing = db.scalar(select(func.count()).select_from(Trial))
        if existing == count:
            return
        if existing:
            raise SystemExit("This database already holds trials. Use an empty one.")
        for start in range(0, count, 2000):
            db.execute(insert(Trial), [make_row(rng, i) for i in range(start, start + 2000)])
        db.commit()
        db.execute(text("ANALYZE trials"))
        db.commit()
