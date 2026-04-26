"""
Task 3 Bonus: FastAPI endpoint that returns Series A funding round statistics.

All non-USD amounts are converted to USD using historical exchange rates
from frankfurter.app for the exact funded date of each transaction.

Endpoints:
    GET /series-a/total   → total raisedAmt in USD
    GET /series-a/stats   → total, average, count in USD, converted_rows, skipped
    GET /health           → liveness check

Run:
    uvicorn app:app --reload --port 8000

Docs:
    http://localhost:8000/docs
"""

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from calculate import calculate_series_a

app = FastAPI(
    title="Investment Rounds API",
    description=(
        "Series A funding round statistics. "
        "Non-USD amounts are converted to USD using historical exchange rates "
        "from frankfurter.app (rate for the exact funded date of each transaction)."
    ),
    version="1.0.0",
)

DEFAULT_CSV = Path(__file__).parent.parent / "data" / "python_task_data.csv"


# ─────────── Response models ───────────

class TotalResponse(BaseModel):
    total: float
    currency: str = "USD"
    converted_rows: int


class StatsResponse(BaseModel):
    total: float
    average: float
    count: int
    currency: str = "USD"
    converted_rows: int
    skipped: int


# ─────────── Caching ───────────
# File is read once on first request; result is served from cache after that.
# Note: frankfurter.app rates are also cached inside calculate.py via @lru_cache.

@lru_cache(maxsize=1)
def _cached_stats(filepath: str) -> dict:
    return calculate_series_a(filepath)


# ─────────── Helper ───────────

def _get_csv_path() -> str:
    path = Path(os.environ.get("DATA_PATH", str(DEFAULT_CSV)))
    if not path.exists():
        raise HTTPException(
            status_code=503,
            detail=f"Data file not found: {path}. Set DATA_PATH environment variable.",
        )
    return str(path)


# ─────────── Endpoints ───────────

@app.get("/health", summary="Health check", tags=["Ops"])
def health():
    return {"status": "ok"}


@app.get(
    "/series-a/total",
    response_model=TotalResponse,
    summary="Total Series A funding in USD",
    tags=["Statistics"],
)
def get_total():
    stats = _cached_stats(_get_csv_path())
    return TotalResponse(
        total          = stats["total"],
        converted_rows = stats["converted_rows"],
    )


@app.get(
    "/series-a/stats",
    response_model=StatsResponse,
    summary="Series A funding statistics in USD",
    tags=["Statistics"],
)
def get_stats():
    stats = _cached_stats(_get_csv_path())
    return StatsResponse(
        total          = stats["total"],
        average        = stats["average"],
        count          = stats["count"],
        converted_rows = stats["converted_rows"],
        skipped        = stats["skipped"],
    )