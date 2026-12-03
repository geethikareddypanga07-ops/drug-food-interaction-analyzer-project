"""Evaluate the trained XGBoost model separately on validation, internal test, and external test sets."""

import gc
import json
import zipfile
from pathlib import Path
from typing import Any, Dict, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from ml.features.extractor import MOE_INTERACTION_FEATURE_NAMES

BASE_DIR = Path(__file__).resolve().parents[2]
MODEL_DIR = BASE_DIR / "ml" / "models"


def _load_split(source_path: Path, zip_member: str = "") -> Tuple[pd.DataFrame, np.ndarray]:
    """Loads a split using float32 features and exact 18-feature ordering."""
    usecols = ["LABEL"] + list(MOE_INTERACTION_FEATURE_NAMES)
    dtypes = {col: np.float32 for col in MOE_INTERACTION_FEATURE_NAMES}
    dtypes["LABEL"] = np.int8

    if zip_member:
        with zipfile.ZipFile(source_path) as zf:
            with zf.open(zip_member) as fh:
                df = pd.read_csv(fh, usecols=usecols, dtype=dtypes)
    else:
        df = pd.read_csv(source_path, usecols=usecols, dtype=dtypes)

    X = df[MOE_INTERACTION_FEATURE_NAMES]
    y = df["LABEL"].to_numpy(dtype=np.int32)
    del df
    gc.collect()
    return X, y


def evaluate_split(
    name: str,
    model: Any,
    source_path: Path,
    zip_member: str = "",
) -> Dict[str, Any]:
    """Computes classification metrics and confusion matrix on one dataset split."""
    print(f"\n--- Evaluating on {name} ({zip_member or source_path.name}) ---")
    X, y = _load_split(source_path, zip_member=zip_member)
    label_dist = {str(k): int(v) for k, v in pd.Series(y).value_counts().sort_index().items()}

    y_pred = model.predict(X)
    y_prob = model.predict_proba(X)

    acc = float(accuracy_score(y, y_pred))
    prec_macro = float(precision_score(y, y_pred, average="macro", zero_division=0))
    prec_weighted = float(precision_score(y, y_pred, average="weighted", zero_division=0))
    rec_macro = float(recall_score(y, y_pred, average="macro", zero_division=0))
    rec_weighted = float(recall_score(y, y_pred, average="weighted", zero_division=0))
    f1_macro = float(f1_score(y, y_pred, average="macro", zero_division=0))
    f1_weighted = float(f1_score(y, y_pred, average="weighted", zero_division=0))
    roc_auc = float(roc_auc_score(y, y_prob, multi_class="ovr", average="macro"))
    cm = confusion_matrix(y, y_pred, labels=[0, 1, 2]).tolist()

    cls_report = classification_report(y, y_pred, labels=[0, 1, 2], output_dict=True, zero_division=0)
    per_class = {
        str(lbl): {
            "precision": round(float(cls_report[str(lbl)]["precision"]), 4),
            "recall": round(float(cls_report[str(lbl)]["recall"]), 4),
            "f1_score": round(float(cls_report[str(lbl)]["f1-score"]), 4),
            "support": int(cls_report[str(lbl)]["support"]),
        }
        for lbl in [0, 1, 2]
    }

    print(f"Samples: {len(y):,} | Labels: {label_dist}")
    print(
        f"Accuracy: {acc:.4f} ({acc * 100:.2f}%) | "
        f"Macro F1: {f1_macro:.4f} | Weighted F1: {f1_weighted:.4f} | "
        f"ROC-AUC OvR: {roc_auc:.4f}"
    )
    print(f"Precision (Macro/Weighted): {prec_macro:.4f} / {prec_weighted:.4f}")
    print(f"Recall    (Macro/Weighted): {rec_macro:.4f} / {rec_weighted:.4f}")
    print("Confusion Matrix (rows=true 0,1,2 | cols=pred 0,1,2):")
    for row in cm:
        print(" ", row)

    result = {
        "n_samples": int(len(y)),
        "n_features": int(X.shape[1]),
        "label_distribution": label_dist,
        "accuracy": round(acc, 4),
        "precision_macro": round(prec_macro, 4),
        "precision_weighted": round(prec_weighted, 4),
        "recall_macro": round(rec_macro, 4),
        "recall_weighted": round(rec_weighted, 4),
        "f1_macro": round(f1_macro, 4),
        "f1_weighted": round(f1_weighted, 4),
        "roc_auc_ovr": round(roc_auc, 4),
        "confusion_matrix": cm,
        "per_class": per_class,
    }

    del X, y, y_pred, y_prob
    gc.collect()
    return result


def run_evaluation() -> Dict[str, Any]:
    model_path = MODEL_DIR / "xgb_pairwise.pkl"
    explainer_path = MODEL_DIR / "shap_explainer.pkl"
    features_path = MODEL_DIR / "feature_names.pkl"

    print(f"Loading model from {model_path}...")
    model = joblib.load(model_path)
    explainer = joblib.load(explainer_path)
    feature_names = list(joblib.load(features_path))

    if feature_names != MOE_INTERACTION_FEATURE_NAMES:
        raise ValueError("Saved feature_names.pkl does not match MOE_INTERACTION_FEATURE_NAMES")

    val_metrics = evaluate_split(
        "Validation",
        model,
        BASE_DIR / "data" / "01_validation.zip",
        zip_member="01_validation.csv",
    )
    internal_metrics = evaluate_split(
        "Internal Testing",
        model,
        BASE_DIR / "data" / "02_testing.zip",
        zip_member="02_testing.csv",
    )
    external_metrics = evaluate_split(
        "External Testing",
        model,
        BASE_DIR / "backend" / "03_external_test_set.csv",
    )

    # Compute XGBoost gain importance & real SHAP global summary on 500 external samples
    booster = model.get_booster()
    score_gain = booster.get_score(importance_type="gain")
    feat_importance = [
        {"feature": col, "importance_gain": round(float(score_gain.get(col, score_gain.get(f"f{i}", 0.0))), 4)}
        for i, col in enumerate(feature_names)
    ]
    feat_importance.sort(key=lambda x: x["importance_gain"], reverse=True)

    X_ext, _ = _load_split(BASE_DIR / "backend" / "03_external_test_set.csv")
    sample_X = X_ext.iloc[:500]
    shap_arr = np.asarray(explainer.shap_values(sample_X))
    if shap_arr.ndim == 3:
        if shap_arr.shape[1] == len(feature_names):
            # shape: (n_samples, n_features, n_classes)
            mean_abs_shap = np.mean(np.abs(shap_arr), axis=(0, 2))
        else:
            # shape: (n_classes, n_samples, n_features)
            mean_abs_shap = np.mean(np.abs(shap_arr), axis=(0, 1))
    else:
        mean_abs_shap = np.mean(np.abs(shap_arr), axis=0)

    shap_summary = [
        {"feature": col, "mean_abs_shap": round(float(mean_abs_shap[i]), 4)}
        for i, col in enumerate(feature_names)
    ]
    shap_summary.sort(key=lambda x: x["mean_abs_shap"], reverse=True)

    report = {
        "model_type": "XGBClassifier",
        "training_dataset": "00_training.csv (1,133,652 rows)",
        "classes": {
            "0": "Negative (Research Label)",
            "1": "Positive (Research Label)",
            "2": "Non-significant (Research Label)",
        },
        "label_terminology_note": (
            "Research dataset categories from the benchmark DrugBank/FooDB paper; "
            "not clinical severity ratings or medical safety classifications."
        ),
        "hyperparameters": {
            "n_estimators": 150,
            "max_depth": 6,
            "learning_rate": 0.2,
            "min_child_weight": 5,
            "gamma": 0.4,
            "colsample_bytree": 0.3,
            "objective": "multi:softprob",
            "num_class": 3,
            "eval_metric": "mlogloss",
        },
        "features": feature_names,
        "evaluations": {
            "validation": val_metrics,
            "internal_testing": internal_metrics,
            "external_testing": external_metrics,
        },
        "top_features_by_gain": feat_importance[:10],
        "top_features_by_shap_external_sample": shap_summary[:10],
    }

    report_path = BASE_DIR / "ml" / "evaluation_report.json"
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print(f"\nSaved complete evaluation report to {report_path}")
    return report


if __name__ == "__main__":
    run_evaluation()
