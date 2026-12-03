"""Tests verifying the trained XGBoost model, SHAP TreeExplainer, and evaluation report."""

import json
from pathlib import Path
import joblib
import numpy as np
import pytest
import shap
import xgboost as xgb

from ml.explainability.shap_explainer import MolecularShapExplainer
from ml.features.extractor import MOE_INTERACTION_FEATURE_NAMES, MolecularFeatureExtractor

REPO_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIRS = [REPO_ROOT / "ml" / "models", REPO_ROOT / "backend"]
REPORT_PATH = REPO_ROOT / "ml" / "evaluation_report.json"


@pytest.mark.parametrize("model_dir", MODEL_DIRS)
def test_saved_model_and_explainer_load(model_dir: Path):
    model = joblib.load(model_dir / "xgb_pairwise.pkl")
    explainer = joblib.load(model_dir / "shap_explainer.pkl")
    feature_names = joblib.load(model_dir / "feature_names.pkl")

    assert isinstance(model, xgb.XGBClassifier)
    assert isinstance(explainer, shap.TreeExplainer)
    assert list(feature_names) == MOE_INTERACTION_FEATURE_NAMES
    assert model.n_features_in_ == 18
    assert list(model.classes_) == [0, 1, 2]

    params = model.get_params()
    assert params["n_estimators"] == 150
    assert params["max_depth"] == 6
    assert params["learning_rate"] == 0.2
    assert params["min_child_weight"] == 5
    assert params["gamma"] == 0.4
    assert params["colsample_bytree"] == 0.3


def test_end_to_end_inference_and_shap_explanation():
    atorvastatin = "CC(C)C1=C(C(=C(N1CCC(CC(CC(=O)O)O)O)C2=CC=C(C=C2)F)C3=CC=CC=C3)C(=O)NC4=CC=CC=C4"
    theophylline = "CN1C2=C(C(=O)N(C1=O)C)NC=N2"

    df_feats = MolecularFeatureExtractor.extract_dataframe(atorvastatin, theophylline)
    explainer_wrapper = MolecularShapExplainer()

    probs = explainer_wrapper.model.predict_proba(df_feats)[0]
    pred = int(explainer_wrapper.model.predict(df_feats)[0])
    assert probs.shape == (3,)
    assert np.isclose(probs.sum(), 1.0, atol=1e-5)
    assert pred in (0, 1, 2)

    attributions = explainer_wrapper.explain_instance(df_feats.to_numpy()[0], target_class=pred)
    assert len(attributions) == 18
    assert {a["feature"] for a in attributions} == set(MOE_INTERACTION_FEATURE_NAMES)
    assert any(abs(a["impact"]) > 0 for a in attributions)


def test_evaluation_report_structure():
    assert REPORT_PATH.exists(), f"Missing evaluation report at {REPORT_PATH}"
    report = json.loads(REPORT_PATH.read_text(encoding="utf-8"))

    evals = report["evaluations"]
    assert evals["validation"]["n_samples"] == 848803
    assert evals["internal_testing"]["n_samples"] == 281019
    assert evals["external_testing"]["n_samples"] == 1922
    for split_name in ("validation", "internal_testing", "external_testing"):
        cm = evals[split_name]["confusion_matrix"]
        assert len(cm) == 3 and all(len(row) == 3 for row in cm)
