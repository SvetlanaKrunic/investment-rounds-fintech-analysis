"""
preprocessing.py
----------------
Centralized feature engineering and preprocessing pipeline.

Keeping all transformations here (instead of scattered across train/predict)
ensures that training and inference always apply identical transformations -
the most common source of "training-serving skew" bugs in production ML.
"""

import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OrdinalEncoder, StandardScaler
from sklearn.impute import SimpleImputer


# ── Target configuration ──────────────────────────────────────────────────────

# All round types are kept - no classes are dropped.
# 'unattributed' and 'debt_round' are structurally different but we let the
# model learn from all available data. SMOTE will handle class imbalance.
TARGET_COL = "round"


# ── Column groups ─────────────────────────────────────────────────────────────

# Dropped before training:
#   - permalink / company : pure identifiers, would cause data leakage
#   - fundedDate          : raw string, replaced by funded_year + funded_month
DROP_COLS = ["permalink", "company", "fundedDate"]

# Numeric columns – both may have missing values
# numEmps: 61% missing → median imputation
# raisedAmt: no missing values in this dataset, but imputation is safe to include
NUMERIC_COLS = ["raisedAmt", "numEmps"]

# Categorical columns – imputed with most_frequent (mode), then ordinal encoded.
# raisedCurrency is kept because:
#   - This is a snapshot; a full dataset of 100k+ rows likely has more currencies
#   - Currency may carry signal (EUR companies may differ by round distribution)
#   - OrdinalEncoder with handle_unknown='use_encoded_value' handles unseen
#     currencies at inference without error
# city has 193 unique values but still carries geographic signal.
# OrdinalEncoder is preferred over OneHotEncoder for tree-based models
# because it avoids high-dimensional sparse matrices.
CATEGORICAL_COLS = ["category", "city", "state", "raisedCurrency"]

# Engineered columns produced in engineer_features()
ENGINEERED_COLS = ["funded_year", "funded_month", "log_raisedAmt"]


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Create new features from raw columns.

    Must be called identically during training and inference.

    Parameters
    ----------
    df : pd.DataFrame
        Raw input dataframe. Must contain 'fundedDate' and 'raisedAmt'.

    Returns
    -------
    pd.DataFrame
        Copy of df with added engineered columns.
    """
    df = df.copy()

    # ── Date features ──────────────────────────────────────────────────────
    # fundedDate format in CSV: '1-May-07' → parse with strptime format
    funded = pd.to_datetime(df["fundedDate"], format="%d-%b-%y", errors="coerce")

    # funded_year: captures macro-economic funding climate
    # (dot-com era, 2008 crisis, post-2010 growth all look different)
    df["funded_year"] = funded.dt.year.astype("float32")

    # funded_month: captures seasonality in VC cycles
    # (Q1 and Q4 historically show higher deal volumes)
    df["funded_month"] = funded.dt.month.astype("float32")

    # ── Amount features ────────────────────────────────────────────────────
    # raisedAmt is heavily right-skewed:
    #   angel median ~$800k vs series D median ~$30M
    # Log1p transform compresses the scale and makes class boundaries
    # more linearly separable for the tree splits.
    df["log_raisedAmt"] = np.log1p(
        pd.to_numeric(df["raisedAmt"], errors="coerce")
    ).astype("float32")

    return df


def build_preprocessor() -> ColumnTransformer:
    """
    Build the sklearn ColumnTransformer.

    Three sub-pipelines:
      numeric     : median imputation → StandardScaler
      categorical : most_frequent imputation → OrdinalEncoder
      engineered  : median imputation → StandardScaler

    Median imputation strategy:
      - Robust to outliers (vs mean)
      - Correct for skewed distributions like numEmps and raisedAmt
      - Fitted on training data only, applied identically at inference

    most_frequent imputation for categoricals:
      - Fills missing city/category/state with the most common value
      - Better than a constant 'unknown' which would create a spurious
        artificial category that never appeared in training at inference time
    """

    numeric_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        # StandardScaler: zero mean, unit variance.
        # Harmless for XGBoost (tree splits are scale-invariant)
        # but required for any future linear model swap.
        ("scaler",  StandardScaler()),
    ])

    categorical_pipeline = Pipeline([
        # most_frequent: fills with mode of each column independently.
        # Fitted on train set, applied at inference → no leakage.
        ("imputer", SimpleImputer(strategy="most_frequent")),
        # OrdinalEncoder: integer codes per category.
        # handle_unknown='use_encoded_value' + unknown_value=-1:
        #   any category seen at inference but not in training → gets code -1
        #   instead of raising an error. Critical for robustness in production.
        ("encoder", OrdinalEncoder(
            handle_unknown="use_encoded_value",
            unknown_value=-1,
        )),
    ])

    engineered_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler",  StandardScaler()),
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline,     NUMERIC_COLS),
            ("cat", categorical_pipeline, CATEGORICAL_COLS),
            ("eng", engineered_pipeline,  ENGINEERED_COLS),
        ],
        remainder="drop",              # all unlisted columns are silently dropped
        verbose_feature_names_out=False,
    )

    return preprocessor


def load_and_prepare(csv_path: str) -> tuple[pd.DataFrame, pd.Series]:
    """
    Load CSV, engineer features, return feature matrix and target.

    All round types are kept (no filtering).
    Features are engineered before raw date/identifier columns are dropped.

    Returns
    -------
    X : pd.DataFrame  – feature matrix (not yet preprocessed by ColumnTransformer)
    y : pd.Series     – target labels (string round names)
    """
    df = pd.read_csv(csv_path)

    # Engineer new features while raw columns are still present
    df = engineer_features(df)

    # Drop identifier and raw columns that must not reach the model
    df = df.drop(columns=DROP_COLS, errors="ignore")

    X = df.drop(columns=[TARGET_COL])
    y = df[TARGET_COL]

    return X, y