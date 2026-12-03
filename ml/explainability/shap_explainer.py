"""SHAP TreeExplainer wrapper for multiclass XGBoost interaction predictions."""

from pathlib import Path
from typing import Any, Dict, List, Optional
import joblib
import numpy as np

BASE_DIR = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_DIR = BASE_DIR / "ml" / "models"


class MolecularShapExplainer:
    """Computes local per-feature SHAP attributions for the predicted interaction class."""

    def __init__(
        self,
        model_path: Optional[Path] = None,
        explainer_path: Optional[Path] = None,
        features_path: Optional[Path] = None,
    ):
        self.model = joblib.load(model_path or (DEFAULT_MODEL_DIR / "xgb_pairwise.pkl"))
        self.explainer = joblib.load(explainer_path or (DEFAULT_MODEL_DIR / "shap_explainer.pkl"))
        self.feature_names: List[str] = list(
            joblib.load(features_path or (DEFAULT_MODEL_DIR / "feature_names.pkl"))
        )

    def explain_instance(self, feature_vector: np.ndarray, target_class: Optional[int] = None) -> List[Dict[str, Any]]:
        """Computes local SHAP attributions for a single 18-feature pair vector."""
        vec = np.asarray(feature_vector, dtype=np.float32)
        if vec.ndim == 1:
            vec = vec.reshape(1, -1)

        pred_class = int(self.model.predict(vec)[0]) if target_class is None else int(target_class)
        shap_vals = self.explainer.shap_values(vec)
        shap_arr = np.asarray(shap_vals)

        n_features = len(self.feature_names)
        if shap_arr.ndim == 3:
            if shap_arr.shape[0] == 1 and shap_arr.shape[1] == n_features:
                # Modern SHAP shape: (n_samples, n_features, n_classes)
                class_shap = shap_arr[0, :, pred_class]
            elif shap_arr.shape[2] == n_features:
                # Legacy SHAP shape: (n_classes, n_samples, n_features)
                class_shap = shap_arr[pred_class, 0, :]
            else:
                class_shap = shap_arr.reshape(-1)[:n_features]
        elif shap_arr.ndim == 2:
            class_shap = shap_arr[0]
        else:
            class_shap = shap_arr.reshape(-1)

        attributions = []
        for i, name in enumerate(self.feature_names):
            imp = float(class_shap[i])
            attributions.append(
                {
                    "feature": name,
                    "impact": round(imp, 4),
                    "positive": imp > 0,
                }
            )

        attributions.sort(key=lambda x: abs(x["impact"]), reverse=True)
        return attributions


if __name__ == "__main__":
    expl = MolecularShapExplainer()
    print("SHAP explainer loaded successfully with", len(expl.feature_names), "features.")
