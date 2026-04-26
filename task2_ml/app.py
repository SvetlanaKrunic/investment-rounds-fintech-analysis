"""
app.py
------
FastAPI application exposing the trained ML model via REST API.

Endpoints:
    POST /predict          → predict round for a single company record
    GET  /model/info       → model metadata (classes, metrics)
    GET  /health           → liveness check

Run:
    uvicorn app:app --reload --port 8000

Docs (auto-generated):
    http://localhost:8000/docs     ← Swagger UI
    http://localhost:8000/redoc   ← ReDoc
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from predict import predict_single

META_PATH = Path(__file__).parent / "model" / "model_meta.json"

# ── App setup ──
app = FastAPI(
    title       = "Investment Rounds Classifier",
    description = "Predicts the funding round type (angel/seed/a/b/c/d/e) for a startup.",
    version     = "1.0.0",
)


# ── Request / Response schemas ──

class PredictionRequest(BaseModel):
    """
    Input schema for a single prediction request.
    Mirrors the CSV columns (excluding 'round' which is what we predict).
    All fields match the original dataset structure.
    """

    raisedAmt      : float = Field(...,  gt=0,     description="Amount raised in this round (> 0)")
    fundedDate     : str   = Field(...,             description="Date funded, format: '1-Jan-08'")
    category       : str   = Field(...,             description="Company category, e.g. 'web', 'software'")
    state          : str   = Field(...,             description="US state code, e.g. 'CA', 'NY'")
    city           : str   = Field(...,             description="City name")
    raisedCurrency : str   = Field("USD",           description="Currency of raisedAmt")
    numEmps        : Optional[float] = Field(None,  description="Number of employees (optional)")
    permalink      : Optional[str]  = Field(None,   description="Company permalink (ignored in model)")
    company        : Optional[str]  = Field(None,   description="Company name (ignored in model)")

    @field_validator("raisedCurrency")
    @classmethod
    def validate_currency(cls, v: str) -> str:
        allowed = {"USD", "EUR", "CAD"}
        if v.upper() not in allowed:
            raise ValueError(f"raisedCurrency must be one of {allowed}")
        return v.upper()

    model_config = {
        "json_schema_extra": {
            "example": {
                "raisedAmt":      5000000,
                "fundedDate":     "1-Jan-08",
                "category":       "web",
                "state":          "CA",
                "city":           "San Francisco",
                "raisedCurrency": "USD",
                "numEmps":        50,
            }
        }
    }


class PredictionResponse(BaseModel):
    predicted_round : str
    probabilities   : dict[str, float]


class ModelInfo(BaseModel):
    classes         : list[str]
    feature_columns : list[str]
    test_f1_macro   : float
    test_accuracy   : float
    training_rows   : int
    tuning_enabled  : bool


# ── Helpers ──

@lru_cache(maxsize=1)
def _load_meta() -> dict:
    """Cache model metadata – read once from disk."""
    if not META_PATH.exists():
        raise FileNotFoundError("model_meta.json not found. Run train.py first.")
    return json.loads(META_PATH.read_text())


# ── Endpoints ──

@app.get("/health", tags=["Ops"])
def health() -> dict:
    """Liveness probe – returns 200 if the service is running."""
    return {"status": "ok"}


@app.get(
    "/model/info",
    response_model = ModelInfo,
    tags           = ["Model"],
    summary        = "Model metadata",
    description    = "Returns the trained model's classes, feature list, and test metrics.",
)
def model_info() -> ModelInfo:
    try:
        meta = _load_meta()
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))
    return ModelInfo(**meta)


@app.post(
    "/predict",
    response_model = PredictionResponse,
    tags           = ["Inference"],
    summary        = "Predict funding round",
    description    = "Given a company's funding details, predicts which round type it is.",
)
def predict(request: PredictionRequest) -> PredictionResponse:
    """
    Accepts a JSON body with company funding data and returns:
    - predicted_round: the most likely round label
    - probabilities:   confidence scores for each class
    """
    try:
        result = predict_single(request.model_dump())
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Prediction failed: {str(e)}")

    return PredictionResponse(**result)