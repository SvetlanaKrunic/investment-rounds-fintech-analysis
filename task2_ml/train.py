"""
train.py
--------
Full training pipeline:
  1. Load & prepare data          (preprocessing.py)
  2. Stratified train/test split
  3. Handle class imbalance       (SMOTE on training fold only)
  4. Build sklearn Pipeline       (preprocessor → XGBoost classifier)
  5. Hyperparameter tuning        (RandomizedSearchCV with StratifiedKFold)
  6. Evaluate on held-out test set
  7. Persist model artifacts      (joblib → model/)

Usage:
    python train.py --data ../data/python_task_data.csv
    python train.py --data ../data/python_task_data.csv --no-tune
    python train.py --data ../data/python_task_data.csv --upload --hf-repo username/repo
"""

import argparse
import json
import os
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.metrics import classification_report
from sklearn.model_selection import (
    RandomizedSearchCV,
    StratifiedKFold,
    train_test_split,
)
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBClassifier

from preprocessing import build_preprocessor, load_and_prepare

warnings.filterwarnings("ignore")

MODEL_DIR  = Path(__file__).parent / "model"
MODEL_PATH = MODEL_DIR / "model.pkl"
LE_PATH    = MODEL_DIR / "label_encoder.pkl"
META_PATH  = MODEL_DIR / "model_meta.json"


def _safe_smote_k(y_train: np.ndarray) -> int:
    """
    Compute the largest k_neighbors value that SMOTE can safely use.

    SMOTE requires at least k_neighbors+1 samples in the minority class.
    If k=5 (default) but a class has only 3 samples in the train fold,
    SMOTE raises a ValueError. This function prevents that.

    Returns the minimum of 5 and (min_class_count - 1), floored at 1.
    """
    from collections import Counter
    min_count = min(Counter(y_train).values())
    # k must be < min_count, and at least 1
    return max(1, min(5, min_count - 1))


def train(csv_path: str, tune: bool = True) -> None:
    """
    End-to-end training function.

    Parameters
    ----------
    csv_path : str   Path to the raw CSV file.
    tune     : bool  Whether to run RandomizedSearchCV (True) or use defaults.
    """
    MODEL_DIR.mkdir(exist_ok=True)

    # ── 1. Load data ──────────────────────────────────────────────────────
    print("[1/6] Loading and preparing data...")
    X, y = load_and_prepare(csv_path)
    print(f"      Dataset shape  : {X.shape}")
    print(f"      Classes        : {sorted(y.unique())}")
    print(f"      Distribution   :\n{y.value_counts().to_string()}\n")

    # ── 2. Encode target labels ───────────────────────────────────────────
    # XGBoost requires integer class indices, not strings.
    # LabelEncoder maps alphabetically: 'a'→0, 'angel'→1, 'b'→2, ...
    # Saved to disk so inference can inverse_transform back to string labels.
    le    = LabelEncoder()
    y_enc = le.fit_transform(y)
    print(f"[2/6] Label encoding: {dict(zip(le.classes_, le.transform(le.classes_)))}\n")

    # ── 3. Stratified train/test split ────────────────────────────────────
    # stratify=y_enc: each class keeps its natural proportion in both splits.
    # test_size=0.2: 80/20 is standard for datasets of this size (~1400 rows).
    X_train, X_test, y_train, y_test = train_test_split(
        X, y_enc, test_size=0.2, random_state=42, stratify=y_enc
    )
    print(f"[3/6] Train: {len(X_train)} rows  |  Test: {len(X_test)} rows\n")

    # ── 4. Build pipeline ─────────────────────────────────────────────────
    # ImbPipeline from imbalanced-learn extends sklearn Pipeline to support
    # resamplers like SMOTE. Crucially, SMOTE runs inside the pipeline,
    # meaning it only sees training data during each CV fold – never
    # validation data. This prevents data leakage from oversampling.
    #
    # Pipeline order:
    #   1. preprocessor  : imputation + scaling + encoding (ColumnTransformer)
    #   2. smote         : synthesize minority class samples in feature space
    #   3. classifier    : XGBoost multi-class classifier
    #
    # k_neighbors is computed dynamically to avoid SMOTE errors when
    # a minority class has very few samples in a training fold.
    preprocessor = build_preprocessor()
    k = _safe_smote_k(y_train)
    print(f"[4/6] SMOTE k_neighbors = {k} (based on smallest class in train set)")

    pipeline = ImbPipeline([
        ("preprocessor", preprocessor),
        ("smote",        SMOTE(random_state=42, k_neighbors=k)),
        ("classifier",   XGBClassifier(
            objective    = "multi:softmax",
            num_class    = len(le.classes_),
            eval_metric  = "mlogloss",
            random_state = 42,
            n_jobs       = -1,
            verbosity    = 0,
        )),
    ])

    # ── 5. Hyperparameter tuning ──────────────────────────────────────────
    if tune:
        print("      Running RandomizedSearchCV (~2 min)...")

        param_dist = {
            # n_estimators: number of boosting rounds
            # more rounds → better fit, but risks overfitting
            "classifier__n_estimators":     [100, 200, 300, 400],
            # max_depth: maximum tree depth per round
            # deeper → more complex, more prone to overfit
            "classifier__max_depth":        [3, 4, 5, 6],
            # learning_rate: step size per boosting round (shrinkage)
            # lower → more robust, needs more estimators to compensate
            "classifier__learning_rate":    [0.01, 0.05, 0.1, 0.2],
            # colsample_bytree: fraction of features used per tree
            # < 1.0 reduces correlation between trees (bagging effect)
            "classifier__colsample_bytree": [0.6, 0.8, 1.0],
            # subsample: fraction of rows sampled per tree
            # < 1.0 reduces overfitting via row-level bagging
            "classifier__subsample":        [0.6, 0.8, 1.0],
            # min_child_weight: minimum sum of instance weight in a leaf
            # higher → more conservative splits, less overfit on small classes
            "classifier__min_child_weight": [1, 3, 5],
        }

        # StratifiedKFold: each fold preserves class proportions.
        # n_splits=5: 5-fold CV is standard for datasets under 10k rows.
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

        search = RandomizedSearchCV(
            pipeline,
            param_distributions = param_dist,
            n_iter              = 30,         # 30 random combinations out of full grid
            cv                  = cv,
            scoring             = "f1_macro", # macro F1: all classes weighted equally
            n_jobs              = -1,         # use all CPU cores
            random_state        = 42,
            verbose             = 1,
        )
        search.fit(X_train, y_train)
        best_model = search.best_estimator_
        print(f"\n      Best CV F1 (macro) : {search.best_score_:.4f}")
        print(f"      Best params        : {search.best_params_}\n")

    else:
        print("      Skipping HPO – training with default XGBoost params...")
        pipeline.fit(X_train, y_train)
        best_model = pipeline

    # ── 6. Evaluate on held-out test set ─────────────────────────────────
    # Test set was never seen during training or HPO – unbiased estimate.
    print("[5/6] Evaluating on test set...")
    y_pred = best_model.predict(X_test)

    # Decode integer predictions back to human-readable class names
    y_test_labels = le.inverse_transform(y_test)
    y_pred_labels = le.inverse_transform(y_pred)

    print("\nClassification Report:\n")
    print(classification_report(
        y_test_labels,
        y_pred_labels,
        target_names=le.classes_,
        digits=4,
    ))

    report_dict = classification_report(
        y_test_labels, y_pred_labels,
        target_names=le.classes_,
        output_dict=True,
    )

    # ── 7. Persist artifacts ──────────────────────────────────────────────
    print("[6/6] Saving model artifacts...")
    joblib.dump(best_model, MODEL_PATH)
    joblib.dump(le,         LE_PATH)

    # model_meta.json: consumed by app.py for /model/info endpoint
    meta = {
        "classes":         le.classes_.tolist(),
        "feature_columns": X.columns.tolist(),
        "test_f1_macro":   round(report_dict["macro avg"]["f1-score"], 4),
        "test_accuracy":   round(report_dict["accuracy"], 4),
        "training_rows":   len(X_train),
        "tuning_enabled":  tune,
    }
    META_PATH.write_text(json.dumps(meta, indent=2))

    print(f"\n  model.pkl         → {MODEL_PATH}")
    print(f"  label_encoder.pkl → {LE_PATH}")
    print(f"  model_meta.json   → {META_PATH}")
    print(f"\n  Test accuracy : {meta['test_accuracy']:.4f}")
    print(f"  Test F1 macro : {meta['test_f1_macro']:.4f}")
    print("\nTraining complete.")


def _upload_to_huggingface(repo_id: str) -> None:
    """
    Upload trained model artifacts to HuggingFace Hub.

    Prerequisites:
        pip install huggingface_hub
        huggingface-cli login        (run once in terminal, saves token)

    Parameters
    ----------
    repo_id : str  e.g. 'your-username/investment-rounds-classifier'
    """
    try:
        from huggingface_hub import HfApi
    except ImportError:
        print("[ERROR] Run: pip install huggingface_hub")
        return

    api = HfApi()
    api.create_repo(repo_id=repo_id, exist_ok=True, private=True)

    print(f"\n[HuggingFace] Uploading to: https://huggingface.co/{repo_id}")
    for artifact in [MODEL_PATH, LE_PATH, META_PATH]:
        if artifact.exists():
            api.upload_file(
                path_or_fileobj = str(artifact),
                path_in_repo    = artifact.name,
                repo_id         = repo_id,
            )
            print(f"  ✓ {artifact.name}")
        else:
            print(f"  ✗ Not found: {artifact.name}")

    print(f"\n  https://huggingface.co/{repo_id}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train investment round classifier.")
    parser.add_argument(
        "--data",
        type=str,
        default=str(Path(__file__).parent.parent / "data" / "python_task_data.csv"),
        help="Path to python_task_data.csv",
    )
    parser.add_argument(
        "--no-tune",
        action="store_true",
        help="Skip RandomizedSearchCV (faster, uses default XGBoost params)",
    )
    parser.add_argument(
        "--upload",
        action="store_true",
        help="Upload model artifacts to HuggingFace Hub after training",
    )
    parser.add_argument(
        "--hf-repo",
        type=str,
        default=os.environ.get("HF_REPO", "SvetlanaKrunic/VegaIT_InvestmentRounds"),
        help="HuggingFace repo ID, e.g. 'username/VegaIT_InvestmentRounds'",
    )
    args = parser.parse_args()

    train(csv_path=args.data, tune=not args.no_tune)

    if args.upload:
        _upload_to_huggingface(args.hf_repo)