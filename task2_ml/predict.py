"""
predict.py
----------
Standalone inference script – loads trained model and predicts round type.

Can be used:
  - From CLI with a JSON input
  - Imported by app.py for API inference (uses predict_single / predict_batch)

Usage (CLI):
    python predict.py --input '{"raisedAmt": 5000000, "numEmps": 50, "category": "web",
                                "city": "San Francisco", "state": "CA",
                                "fundedDate": "1-Jan-08", "raisedCurrency": "USD"}'

    python predict.py --csv ../data/python_task_data.csv  # batch predict on full file
"""

import argparse
import json
import os
from pathlib import Path

import joblib
import pandas as pd

from preprocessing import DROP_COLS, TARGET_COL, engineer_features

MODEL_DIR  = Path(__file__).parent / "model"
MODEL_PATH = MODEL_DIR / "model.pkl"
LE_PATH    = MODEL_DIR / "label_encoder.pkl"
META_PATH  = MODEL_DIR / "model_meta.json"

# HuggingFace repo where model artifacts are stored.
# Format: "username/repo-name"
# Set HF_REPO env variable to override, or update this default.
# SvetlanaKrunic/VegaIT_InvestmentRounds
HF_REPO = os.environ.get("HF_REPO", "SvetlanaKrunic/VegaIT_InvestmentRounds")


def _download_from_huggingface() -> None:
    """
    Downloads model artifacts from HuggingFace Hub into the local model/ folder.
    Called automatically if model files are not found locally.

    Requires: pip install huggingface_hub
    Upload artifacts first with: python train.py --upload
    """
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        raise ImportError(
            "huggingface_hub not installed. Run: pip install huggingface_hub"
        )

    print(f"[INFO] Downloading model from HuggingFace: {HF_REPO}")
    MODEL_DIR.mkdir(exist_ok=True)

    for filename in ["model.pkl", "label_encoder.pkl", "model_meta.json"]:
        local_path = hf_hub_download(
            repo_id   = HF_REPO,
            filename  = filename,
            local_dir = str(MODEL_DIR),
        )
        print(f"[INFO] Downloaded: {filename} → {local_path}")


def _load_artifacts() -> tuple:
    """
    Load model pipeline and label encoder.
    If not found locally, automatically downloads from HuggingFace Hub.
    """
    if not MODEL_PATH.exists():
        print("[INFO] Local model not found. Attempting HuggingFace download...")
        _download_from_huggingface()

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Model not found at {MODEL_PATH}.\n"
            f"Options:\n"
            f"  1. Train locally:         python train.py --data ../data/python_task_data.csv\n"
            f"  2. Set HF_REPO env var:   HF_REPO=username/repo-name\n"
        )

    model = joblib.load(MODEL_PATH)
    le    = joblib.load(LE_PATH)
    return model, le


def predict_single(input_dict: dict) -> dict:
    """
    Predict round type for a single input record.

    Parameters
    ----------
    input_dict : dict
        Raw input fields (same columns as CSV, excluding 'round').

    Returns
    -------
    dict with keys:
        predicted_round : str   – predicted class label
        probabilities   : dict  – {class: probability} for all classes
    """
    model, le = _load_artifacts()

    # Wrap in DataFrame – sklearn pipelines expect 2D input
    df = pd.DataFrame([input_dict])

    # Apply same feature engineering as training
    df = engineer_features(df)

    # Drop columns the pipeline doesn't expect (identifiers, raw date)
    df = df.drop(columns=[c for c in DROP_COLS if c in df.columns], errors="ignore")
    df = df.drop(columns=[TARGET_COL], errors="ignore")

    # Predict class
    pred_enc  = model.predict(df)[0]
    pred_label = le.inverse_transform([pred_enc])[0]

    # Predict probabilities (if classifier supports it)
    try:
        proba = model.predict_proba(df)[0]
        prob_dict = {cls: round(float(p), 4) for cls, p in zip(le.classes_, proba)}
    except AttributeError:
        prob_dict = {}

    return {
        "predicted_round": pred_label,
        "probabilities":   prob_dict,
    }


def predict_batch(csv_path: str) -> pd.DataFrame:
    """
    Predict round type for all rows in a CSV file.

    Parameters
    ----------
    csv_path : str  Path to CSV file.

    Returns
    -------
    pd.DataFrame with original data + 'predicted_round' column.
    """
    model, le = _load_artifacts()

    df = pd.read_csv(csv_path)
    df_feat = engineer_features(df.copy())
    df_feat = df_feat.drop(columns=[c for c in DROP_COLS if c in df_feat.columns], errors="ignore")
    df_feat = df_feat.drop(columns=[TARGET_COL], errors="ignore")

    preds_enc   = model.predict(df_feat)
    preds_label = le.inverse_transform(preds_enc)

    df["predicted_round"] = preds_label
    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run inference on investment round data.")
    group  = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--input",
        type=str,
        help="JSON string of a single input record.",
    )
    group.add_argument(
        "--csv",
        type=str,
        help="Path to CSV file for batch prediction.",
    )
    args = parser.parse_args()

    if args.input:
        record = json.loads(args.input)
        result = predict_single(record)
        print(f"\nPredicted round : {result['predicted_round']}")
        print("Probabilities   :")
        for cls, prob in sorted(result["probabilities"].items(), key=lambda x: -x[1]):
            bar = "█" * int(prob * 30)
            print(f"  {cls:12s} {prob:.4f}  {bar}")

    elif args.csv:
        results_df = predict_batch(args.csv)
        # Show first 10 predictions
        print("\nBatch predictions (first 10 rows):")
        print(results_df[["company", "round", "predicted_round"]].head(10).to_string(index=False))
        # Accuracy on rows that have ground truth
        if "round" in results_df.columns:
            mask = results_df["round"].notna()
            acc  = (results_df.loc[mask, "round"] == results_df.loc[mask, "predicted_round"]).mean()
            print(f"\nAccuracy on rows with known round: {acc:.4f}")