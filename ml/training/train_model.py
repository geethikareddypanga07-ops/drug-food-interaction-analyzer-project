"""Train the multiclass XGBoost interaction classifier and SHAP TreeExplainer on 00_training.csv."""

import gc
import time
import zipfile
from pathlib import Path
from typing import Tuple

import joblib
import numpy as np
import pandas as pd
import shap
import xgboost as xgb

from ml.features.extractor import MOE_INTERACTION_FEATURE_NAMES

BASE_DIR = Path(__file__).resolve().parents[2]
TRAIN_ZIP_PATH = BASE_DIR / "data" / "train_and_external.zip"
TRAIN_CSV_MEMBER = "00_training.csv"

# Tuned hyperparameters from the reference paper's XGB-tuned.sav
PAPER_XGB_PARAMS = {
    "n_estimators": 150,
    "max_depth": 6,
    "learning_rate": 0.2,
    "min_child_weight": 5,
    "gamma": 0.4,
    "colsample_bytree": 0.3,
    "objective": "multi:softprob",
    "num_class": 3,
    "eval_metric": "mlogloss",
    "tree_method": "hist",
    "random_state": 42,
    "n_jobs": -1,
}


def load_training_dataset(
    zip_path: Path = TRAIN_ZIP_PATH, member: str = TRAIN_CSV_MEMBER
) -> Tuple[pd.DataFrame, np.ndarray]:
    """Loads ONLY 00_training.csv with float32 features for memory efficiency."""
    if not zip_path.exists():
        raise FileNotFoundError(f"Training archive not found: {zip_path}")

    usecols = ["LABEL"] + list(MOE_INTERACTION_FEATURE_NAMES)
    dtypes = {col: np.float32 for col in MOE_INTERACTION_FEATURE_NAMES}
    dtypes["LABEL"] = np.int8

    print(f"Loading training dataset '{member}' from {zip_path}...")
    with zipfile.ZipFile(zip_path) as zf:
        with zf.open(member) as fh:
            df = pd.read_csv(fh, usecols=usecols, dtype=dtypes)

    # Enforce exact column order
    X = df[MOE_INTERACTION_FEATURE_NAMES]
    y = df["LABEL"].to_numpy(dtype=np.int32)

    del df
    gc.collect()

    unique_classes = sorted(np.unique(y).tolist())
    if unique_classes != [0, 1, 2]:
        raise ValueError(f"Expected classes [0, 1, 2], got {unique_classes}")

    return X, y


def train_interaction_classifier() -> None:
    t0 = time.perf_counter()
    X_train, y_train = load_training_dataset()

    counts = pd.Series(y_train).value_counts().sort_index().to_dict()
    print(f"Training rows: {len(X_train):,} | Features: {X_train.shape[1]}")
    print(f"Class distribution (0, 1, 2): {counts}")

    print("Training XGBClassifier with paper-tuned hyperparameters...")
    model = xgb.XGBClassifier(**PAPER_XGB_PARAMS)
    model.fit(X_train, y_train)
    train_secs = time.perf_counter() - t0
    print(f"Model training finished in {train_secs:.2f}s.")

    # Free training array memory before creating TreeExplainer
    del X_train, y_train
    gc.collect()

    print("Creating real shap.TreeExplainer...")
    explainer = shap.TreeExplainer(model)

    feature_names = list(MOE_INTERACTION_FEATURE_NAMES)
    target_dirs = [BASE_DIR / "ml" / "models", BASE_DIR / "backend"]
    for out_dir in target_dirs:
        out_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(model, out_dir / "xgb_pairwise.pkl")
        joblib.dump(explainer, out_dir / "shap_explainer.pkl")
        joblib.dump(feature_names, out_dir / "feature_names.pkl")
        print(f"Saved artifacts to {out_dir}")


if __name__ == "__main__":
    train_interaction_classifier()
