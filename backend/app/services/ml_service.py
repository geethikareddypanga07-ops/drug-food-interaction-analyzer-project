"""Real ML inference service with training-data applicability checks and corrected research labels."""

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import joblib
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/
REPO_ROOT = BASE_DIR.parent
CATALOG_DIR = REPO_ROOT / "data" / "catalog"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml.features.extractor import (  # noqa: E402
    MOE_INTERACTION_FEATURE_NAMES,
    MolecularFeatureExtractor,
)
from app.services.enzyme_service import CYP_DEFINITIONS, enzyme_service  # noqa: E402
from app.services.molecular_service import (  # noqa: E402
    CompoundResolutionError,
    molecular_service,
)

DRUG_13_COLS: List[str] = [
    "MRVSA9",
    "MRVSA8",
    "MRVSA0",
    "MRVSA2",
    "PEOEVSA12",
    "PEOEVSA10",
    "PEOEVSA5",
    "PEOEVSA9",
    "slogPVSA2",
    "slogPVSA0",
    "slogPVSA9",
    "EstateVSA7",
    "EstateVSA2",
]

RESEARCH_CLASS_METADATA: Dict[int, Dict[str, Any]] = {
    0: {
        "predicted_class": "CLASS 0",
        "class_name": "Class 0: Negative",
        "predicted_outcome": "Class 0: Negative (Research Dataset Label)",
        "severity_code": "class_0_negative",
        "detected": True,
        "explanation": (
            "Dataset category '0' (Negative) from the reference DrugBank/FooDB study. "
            "In the original paper's wording this corresponds to 'should not be taken with', "
            "but it is a computational research dataset label — not a clinical severity rating or medical diagnosis."
        ),
    },
    1: {
        "predicted_class": "CLASS 1",
        "class_name": "Class 1: Positive",
        "predicted_outcome": "Class 1: Positive (Research Dataset Label)",
        "severity_code": "class_1_positive",
        "detected": False,
        "explanation": (
            "Dataset category '1' (Positive) from the reference DrugBank/FooDB study. "
            "In the original paper's wording this corresponds to 'could be taken with'; "
            "this is a research dataset category and does NOT certify clinical compatibility or safety."
        ),
    },
    2: {
        "predicted_class": "CLASS 2",
        "class_name": "Class 2: Non-Significant",
        "predicted_outcome": "Class 2: Non-Significant (Research Dataset Label)",
        "severity_code": "class_2_non_significant",
        "detected": False,
        "explanation": (
            "Dataset category '2' (Non-significant) from the reference DrugBank/FooDB study. "
            "This is a research dataset label and does NOT prove the absence of a clinical interaction."
        ),
    },
}

MOE_FEATURE_DESCRIPTIONS: Dict[str, str] = {
    "MTPSA+MTPSA": "Sum of drug and compound topological polar surface areas (MTPSA)",
    "MRVSA9": "Drug molar refractivity VSA bin 9 ([4.0, inf))",
    "MRVSA8": "Drug molar refractivity VSA bin 8 ([3.8, 4.0))",
    "MRVSA0": "Drug molar refractivity VSA bin 0 ((-inf, 1.29))",
    "MRVSA2": "Drug molar refractivity VSA bin 2 ([1.82, 2.24))",
    "VSAEstate10+VSAEstate10": "Sum of drug and compound VSA_EState bin 10 descriptors",
    "EstateVSA0*LabuteASA": "Product of drug EstateVSA bin 0 and compound Labute ASA",
    "PEOEVSA12": "Drug partial-charge (PEOE) VSA bin 12 ([0.25, 0.30))",
    "PEOEVSA10": "Drug partial-charge (PEOE) VSA bin 10 ([0.15, 0.20))",
    "PEOEVSA5": "Drug partial-charge (PEOE) VSA bin 5 ([-0.10, -0.05))",
    "PEOEVSA9": "Drug partial-charge (PEOE) VSA bin 9 ([0.10, 0.15))",
    "slogPVSA2": "Drug SlogP VSA bin 2 ([-0.2, 0.0))",
    "slogPVSA0": "Drug SlogP VSA bin 0 ((-inf, -0.4))",
    "slogPVSA9": "Drug SlogP VSA bin 9 ([0.4, 0.5))",
    "VSAEstate7+VSAEstate7": "Sum of drug and compound VSA_EState bin 7 descriptors",
    "EstateVSA7": "Drug EState VSA bin 7 ([2.05, 4.69))",
    "EstateVSA2": "Drug EState VSA bin 2 ([0.29, 0.717))",
    "EstateVSA1*VSAEstate8": "Product of drug EstateVSA bin 1 and compound VSA_EState bin 8",
}

APPLICABILITY_DISCLAIMER = (
    "Benchmark evaluation metrics on the original dataset do not guarantee prediction accuracy "
    "for arbitrary or unseen compounds."
)


def _hash_18_features(extracted: Dict[str, float]) -> int:
    key = ",".join(f"{round(float(extracted[col]), 3):.3f}" for col in MOE_INTERACTION_FEATURE_NAMES)
    digest = hashlib.blake2b(key.encode("ascii"), digest_size=8).digest()
    return int.from_bytes(digest, "little")


class MLService:
    """Loads the trained XGBoost classifier, SHAP TreeExplainer, and training reference bounds."""

    def __init__(self) -> None:
        self.model = None
        self.explainer = None
        self.feature_names: List[str] = []
        self.feature_bounds: Dict[str, Dict[str, float]] = {}
        self.drug_13_signatures: Set[Tuple[float, ...]] = set()
        self.training_pair_hashes: Optional[np.ndarray] = None
        self._load_artifacts()

    def _resolve_artifact_dir(self) -> Path:
        candidates = [REPO_ROOT / "ml" / "models", BASE_DIR]
        for folder in candidates:
            if (
                (folder / "xgb_pairwise.pkl").exists()
                and (folder / "shap_explainer.pkl").exists()
                and (folder / "feature_names.pkl").exists()
            ):
                return folder
        raise RuntimeError(
            "Trained model artifacts (xgb_pairwise.pkl, shap_explainer.pkl, feature_names.pkl) "
            "were not found in ml/models/ or backend/."
        )

    def _load_artifacts(self) -> None:
        artifact_dir = self._resolve_artifact_dir()
        self.model = joblib.load(artifact_dir / "xgb_pairwise.pkl")
        self.explainer = joblib.load(artifact_dir / "shap_explainer.pkl")
        self.feature_names = list(joblib.load(artifact_dir / "feature_names.pkl"))
        if self.feature_names != MOE_INTERACTION_FEATURE_NAMES:
            raise RuntimeError(
                "Loaded feature_names.pkl does not match MOE_INTERACTION_FEATURE_NAMES."
            )

        ref_path = CATALOG_DIR / "training_reference.json"
        if ref_path.exists():
            ref = json.loads(ref_path.read_text(encoding="utf-8"))
            self.feature_bounds = ref.get("feature_bounds", {})
            self.drug_13_signatures = {
                tuple(round(float(x), 3) for x in sig)
                for sig in ref.get("drug_13_signatures", [])
            }

        hashes_path = CATALOG_DIR / "training_pair_hashes.npy"
        if hashes_path.exists():
            self.training_pair_hashes = np.load(hashes_path, mmap_mode="r")

    def _assess_applicability(
        self,
        extracted: Dict[str, float],
        drug_data_source: str,
        food_data_source: str,
    ) -> Dict[str, Any]:
        """Checks training-set feature coverage without altering model probabilities."""
        if not self.feature_bounds:
            return {
                "status": "Coverage unknown",
                "is_out_of_range": False,
                "drug_profile_in_training": False,
                "exact_18_feature_pair_match": False,
                "out_of_minmax_features": [],
                "out_of_p99_features": [],
                "message": (
                    "Training distribution reference statistics were not loaded. "
                    + APPLICABILITY_DISCLAIMER
                ),
            }

        drug_sig = tuple(round(float(extracted[c]), 3) for c in DRUG_13_COLS)
        drug_in_training = drug_sig in self.drug_13_signatures

        exact_pair_match = False
        if self.training_pair_hashes is not None and len(self.training_pair_hashes) > 0:
            h = np.uint64(_hash_18_features(extracted))
            idx = int(np.searchsorted(self.training_pair_hashes, h))
            exact_pair_match = bool(
                idx < len(self.training_pair_hashes) and self.training_pair_hashes[idx] == h
            )

        out_of_minmax: List[Dict[str, Any]] = []
        out_of_p99: List[Dict[str, Any]] = []
        for col in MOE_INTERACTION_FEATURE_NAMES:
            val = float(extracted[col])
            b = self.feature_bounds[col]
            if val < b["min"] or val > b["max"]:
                out_of_minmax.append(
                    {
                        "feature": col,
                        "value": round(val, 3),
                        "train_min": b["min"],
                        "train_max": b["max"],
                    }
                )
            elif val < b["p01"] or val > b["p99"]:
                out_of_p99.append(
                    {
                        "feature": col,
                        "value": round(val, 3),
                        "train_p01": b["p01"],
                        "train_p99": b["p99"],
                    }
                )

        if out_of_minmax:
            status = "Outside observed training feature range"
            feat_list = ", ".join(item["feature"] for item in out_of_minmax[:4])
            msg = (
                f"{len(out_of_minmax)} feature(s) fall outside the observed [min, max] range of "
                f"00_training.csv ({feat_list}). The model is extrapolating beyond training bounds. "
                + APPLICABILITY_DISCLAIMER
            )
        elif exact_pair_match:
            status = "Exact training-data compound match"
            msg = (
                "The 18-feature molecular vector matches a vector present in 00_training.csv "
                "(anonymous 2D MOE vectors; stereoisomers with identical 2D descriptors share a signature). "
                + APPLICABILITY_DISCLAIMER
            )
        elif (
            not out_of_p99
            and drug_in_training
            and food_data_source not in ("User SMILES",)
        ):
            status = "Similar chemical feature range"
            msg = (
                "All 18 features fall within the core 1st–99th percentile range of 00_training.csv "
                "and the drug's 13-feature MOE profile appears in 00_training.csv, though this exact "
                "drug-compound pair was not matched in training rows. "
                + APPLICABILITY_DISCLAIMER
            )
        elif not out_of_p99 and drug_data_source not in ("User SMILES",) and food_data_source not in ("User SMILES",):
            status = "Similar chemical feature range"
            msg = (
                "All 18 features lie within the core 1st–99th percentile range of 00_training.csv, "
                "but this drug's 13-feature profile was not among the 655 drugs in 00_training.csv. "
                + APPLICABILITY_DISCLAIMER
            )
        else:
            status = "Coverage unknown"
            reason = (
                f"{len(out_of_p99)} feature(s) lie in the extreme <1st or >99th percentile tail"
                if out_of_p99
                else "Custom SMILES or unverified training-set representation"
            )
            msg = (
                f"Coverage unknown ({reason}). "
                + APPLICABILITY_DISCLAIMER
            )

        return {
            "status": status,
            "is_out_of_range": len(out_of_minmax) > 0,
            "drug_profile_in_training": drug_in_training,
            "exact_18_feature_pair_match": exact_pair_match,
            "out_of_minmax_features": out_of_minmax,
            "out_of_p99_features": out_of_p99,
            "message": msg,
        }

    def _extract_shap_for_row(
        self, shap_arr: np.ndarray, row_idx: int, extracted: Dict[str, float], pred_class: int
    ) -> tuple[List[Dict[str, Any]], float]:
        n_features = len(self.feature_names)
        if shap_arr.ndim == 3:
            if shap_arr.shape[1] == n_features:
                class_shap = shap_arr[row_idx, :, pred_class]
            elif shap_arr.shape[2] == n_features:
                class_shap = shap_arr[pred_class, row_idx, :]
            else:
                class_shap = shap_arr[row_idx].reshape(-1)[:n_features]
        elif shap_arr.ndim == 2:
            class_shap = shap_arr[row_idx]
        else:
            class_shap = shap_arr.reshape(-1)[:n_features]

        expected_vals = np.asarray(self.explainer.expected_value).reshape(-1)
        base_value = (
            float(expected_vals[pred_class])
            if pred_class < len(expected_vals)
            else float(expected_vals[0])
        )

        attributions: List[Dict[str, Any]] = []
        for idx, feat_name in enumerate(self.feature_names):
            impact = float(class_shap[idx])
            attributions.append(
                {
                    "feature": feat_name,
                    "impact": round(impact, 6),
                    "positive": impact > 0,
                    "feature_value": extracted[feat_name],
                    "baseline_value": round(base_value, 6),
                    "description": MOE_FEATURE_DESCRIPTIONS.get(feat_name, feat_name),
                }
            )

        attributions.sort(key=lambda item: abs(item["impact"]), reverse=True)
        return attributions, round(base_value, 6)

    def _run_batch_inference(
        self,
        drug_smiles: str,
        compound_smiles_list: List[str],
        drug_data_source: str,
        compound_data_sources: List[str],
    ) -> List[Dict[str, Any]]:
        """Runs the 18-feature RDKit extractor, XGBoost, TreeExplainer, and applicability checks."""
        extracted_list = [
            MolecularFeatureExtractor.extract_features_dict(drug_smiles, comp_smi)
            for comp_smi in compound_smiles_list
        ]
        X_df = pd.DataFrame(extracted_list, columns=self.feature_names).astype(np.float32)

        probs_all = self.model.predict_proba(X_df)
        preds_all = self.model.predict(X_df)
        shap_arr = np.asarray(self.explainer.shap_values(X_df))

        results: List[Dict[str, Any]] = []
        for row_idx, extracted in enumerate(extracted_list):
            probs = probs_all[row_idx]
            p0, p1, p2 = float(probs[0]), float(probs[1]), float(probs[2])
            pred_id = int(preds_all[row_idx])
            confidence = round(float(probs[pred_id]), 6)
            meta = RESEARCH_CLASS_METADATA[pred_id]
            attributions, base_value = self._extract_shap_for_row(
                shap_arr, row_idx, extracted, pred_id
            )
            applicability = self._assess_applicability(
                extracted,
                drug_data_source=drug_data_source,
                food_data_source=compound_data_sources[row_idx],
            )
            results.append(
                {
                    "predicted_class_id": pred_id,
                    "predicted_class": meta["predicted_class"],
                    "class_name": meta["class_name"],
                    "predicted_outcome": meta["predicted_outcome"],
                    "class_explanation": meta["explanation"],
                    "severity_code": meta["severity_code"],
                    "detected": meta["detected"],
                    "confidence": confidence,
                    "research_probabilities": {
                        "class_0_negative": round(p0, 6),
                        "class_1_positive": round(p1, 6),
                        "class_2_non_significant": round(p2, 6),
                    },
                    "extracted_features": extracted,
                    "applicability": applicability,
                    "shap_attributions": attributions,
                    "top_contributing_features": attributions[:5],
                    "base_value": base_value,
                }
            )
        return results

    def _build_drug_provenance(self, drug_smiles: str, drug_meta: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "name": drug_meta.get("name"),
            "kind": "drug",
            "smiles": drug_smiles,
            "pubchem_cid": drug_meta.get("pubchem_cid"),
            "drugbank_id": drug_meta.get("drugbank_id"),
            "drugcentral_id": drug_meta.get("drugcentral_id"),
            "cas_rn": drug_meta.get("cas_rn"),
            "inchikey": drug_meta.get("inchikey"),
            "in_training_drug_profiles": drug_meta.get("in_training_drug_profiles"),
            "source_id": drug_meta.get("source_id"),
            "data_source": drug_meta.get("data_source", "Unknown"),
            "resolution_status": drug_meta.get("resolution_status", "resolved"),
        }

    def predict_interaction(
        self, drug_name: str, food_name: str, dose_level: str = "standard"
    ) -> Dict[str, Any]:
        """Runs SMILES/constituent resolution, 18-MOE extraction, XGBoost, SHAP, and coverage audit."""
        if self.model is None or self.explainer is None:
            self._load_artifacts()

        drug_smiles, drug_meta = molecular_service.resolve_drug(drug_name)
        drug_props = molecular_service.compute_descriptors(drug_smiles)
        drug_sdf = molecular_service.get_3d_sdf(drug_smiles)
        drug_prov = self._build_drug_provenance(drug_smiles, drug_meta)

        food_smiles, food_meta = molecular_service.resolve_food_or_constituent(food_name)

        cyp_pathways = enzyme_service.evaluate_cyp_pathways(
            drug_name.strip().lower(), food_name.strip().lower()
        )
        cyp_feature_list = [
            {
                "enzyme": sym,
                "name": CYP_DEFINITIONS.get(sym, {}).get("name", sym),
                "drug_substrate": bool(pdata.get("drug_substrate", False)),
                "food_inhibitor": bool(pdata.get("food_inhibitor", False)),
                "food_inducer": bool(pdata.get("food_inducer", False)),
                "clash": bool(pdata.get("clash", False)),
                "relevance": pdata.get("relevance", "Low"),
                "clinical_mechanism": pdata.get("clinical_mechanism", ""),
            }
            for sym, pdata in cyp_pathways.items()
        ]
        affected_enzymes = [k for k, v in cyp_pathways.items() if v.get("clash")]

        drug_telemetry = {
            "mw": drug_props["mw"],
            "logp": drug_props["logp"],
            "hbd": drug_props["hbd"],
            "hba": drug_props["hba"],
            "tpsa": drug_props["tpsa"],
            "rotatable_bonds": drug_props["rotatable_bonds"],
            "heavy_atom_count": drug_props["heavy_atom_count"],
            "formal_charge": drug_props["formal_charge"],
            "smiles": drug_smiles,
            "formula": drug_props.get("formula"),
            "inchi": drug_props.get("inchi"),
            "inchikey": drug_props.get("inchikey"),
            "pubchem_cid": str(drug_meta.get("pubchem_cid", "")),
            "chemical_class": drug_meta.get("drug_class", "Pharmaceutical"),
        }

        disclaimer = (
            "Research-model prediction based on chemical structure. This is not a clinical "
            "diagnosis or medical recommendation. A Positive (Class 1) or Non-Significant (Class 2) "
            "prediction does not guarantee safety."
        )

        # ─────────────────────────────────────────────────────────────
        # BRANCH A: WHOLE FOOD -> PREDICT EACH CONSTITUENT INDIVIDUALLY
        # ─────────────────────────────────────────────────────────────
        if food_meta.get("kind") == "whole_food":
            raw_constituents = food_meta.get("constituents", [])
            if not raw_constituents:
                raise CompoundResolutionError(
                    f"Whole food '{food_meta['name']}' ({food_meta.get('data_source', 'Phenol-Explorer 3.6')}) "
                    "has no chemical constituent SMILES data available, so no molecular prediction can be made."
                )

            # Runtime safety deduplication by canonical SMILES
            seen_canon: Set[str] = set()
            unique_constituents: List[Dict[str, Any]] = []
            runtime_dups = 0
            for c_meta in raw_constituents:
                csmi = c_meta.get("canonical_smiles") or MolecularFeatureExtractor._parse_mol(
                    c_meta["smiles"], role="food"
                )
                if not isinstance(csmi, str):
                    from rdkit import Chem

                    csmi = Chem.MolToSmiles(csmi, canonical=True)
                if csmi in seen_canon:
                    runtime_dups += 1
                    continue
                seen_canon.add(csmi)
                unique_constituents.append(c_meta)

            batch_preds = self._run_batch_inference(
                drug_smiles,
                [c["smiles"] for c in unique_constituents],
                drug_data_source=drug_prov["data_source"],
                compound_data_sources=[
                    c.get("data_source", "Phenol-Explorer 3.6") for c in unique_constituents
                ],
            )

            constituent_predictions: List[Dict[str, Any]] = []
            for c_meta, pred in zip(unique_constituents, batch_preds):
                constituent_predictions.append(
                    {
                        "food_name": food_meta["name"],
                        "constituent_name": c_meta["constituent_name"],
                        "smiles": c_meta["smiles"],
                        "source_id": c_meta.get("source_id"),
                        "cas_number": c_meta.get("cas_number"),
                        "compound_group": c_meta.get("compound_group"),
                        "mean_content": c_meta.get("mean_content"),
                        "units": c_meta.get("units"),
                        "data_source": c_meta.get("data_source", "Phenol-Explorer 3.6"),
                        "predicted_class_id": pred["predicted_class_id"],
                        "predicted_class": pred["predicted_class"],
                        "class_name": pred["class_name"],
                        "class_explanation": pred["class_explanation"],
                        "confidence": pred["confidence"],
                        "research_probabilities": pred["research_probabilities"],
                        "extracted_features": pred["extracted_features"],
                        "applicability": pred["applicability"],
                        "top_contributing_features": pred["top_contributing_features"],
                        "shap_attributions": pred["shap_attributions"],
                    }
                )

            missing_cnt = int(food_meta.get("excluded_missing_smiles_count", 0))
            missing_names = food_meta.get("excluded_missing_smiles_names", [])
            dup_cnt = int(food_meta.get("duplicate_smiles_removed_count", 0)) + runtime_dups
            total_reported = int(
                food_meta.get(
                    "total_reported_constituents",
                    len(constituent_predictions) + missing_cnt + dup_cnt,
                )
            )

            status_counts: Dict[str, int] = {}
            for cp in constituent_predictions:
                st = cp["applicability"]["status"]
                status_counts[st] = status_counts.get(st, 0) + 1

            wf_explanation = (
                f"{food_meta['name']} is a whole food with {len(constituent_predictions)} unique "
                f"SMILES constituents analyzed from {food_meta.get('data_source', 'Phenol-Explorer 3.6')} "
                f"({missing_cnt} constituent(s) excluded due to missing SMILES; "
                f"{dup_cnt} duplicate structure(s) skipped). "
                "The research XGBoost model evaluates each constituent molecule separately and does NOT "
                "generate an overall food-level class, confidence, or safety verdict."
            )

            food_prov = {
                "name": food_meta["name"],
                "kind": "whole_food",
                "scientific_name": food_meta.get("scientific_name"),
                "food_group": food_meta.get("food_group"),
                "source_id": food_meta.get("source_id"),
                "data_source": food_meta.get("data_source", "Phenol-Explorer 3.6"),
                "total_reported_constituents": total_reported,
                "constituent_count": len(constituent_predictions),
                "excluded_missing_smiles_count": missing_cnt,
                "excluded_missing_smiles_names": missing_names,
                "duplicate_smiles_removed_count": dup_cnt,
                "coverage_summary": status_counts,
                "source_limitations": (
                    "Phenol-Explorer 3.6 covers dietary polyphenols and phenolic acids only; "
                    "non-phenolic nutrients, minerals, and compounds without verified SMILES are "
                    "not included. Constituent concentrations are not weighted by the XGBoost model."
                ),
                "resolution_status": "resolved",
            }

            wf_applicability = {
                "status": (
                    "Outside observed training feature range"
                    if status_counts.get("Outside observed training feature range", 0) > 0
                    else (
                        "Coverage unknown"
                        if status_counts.get("Coverage unknown", 0) > 0
                        else "Similar chemical feature range"
                    )
                ),
                "is_out_of_range": status_counts.get("Outside observed training feature range", 0) > 0,
                "drug_profile_in_training": drug_prov.get("in_training_drug_profiles"),
                "constituent_status_counts": status_counts,
                "message": (
                    f"Per-constituent training coverage summary across {len(constituent_predictions)} "
                    f"constituents: {status_counts}. " + APPLICABILITY_DISCLAIMER
                ),
            }

            return {
                "analysis_mode": "whole_food_constituents",
                "is_whole_food": True,
                "drug": drug_meta.get("name", drug_name.strip().title()),
                "food": food_meta["name"],
                "drug_smiles": drug_smiles,
                "food_smiles": "",
                "drug_sdf": drug_sdf,
                "food_sdf": "",
                "drug_provenance": drug_prov,
                "food_provenance": food_prov,
                "predicted_class_id": None,
                "predicted_class": "MULTI-CONSTITUENT",
                "class_name": "Whole Food — Constituent-Level Predictions Only",
                "class_explanation": wf_explanation,
                "predicted_outcome": f"Constituent-Level Predictions ({len(constituent_predictions)} compounds)",
                "confidence": None,
                "severity_index": None,
                "risk_score": None,
                "has_interaction": None,
                "description": wf_explanation,
                "class_probabilities": None,
                "research_probabilities": None,
                "extracted_features": {},
                "applicability": wf_applicability,
                "top_contributing_features": [],
                "shap_attributions": [],
                "constituent_count": len(constituent_predictions),
                "constituent_predictions": constituent_predictions,
                "cyp_pathways": cyp_pathways,
                "cyp_features": cyp_feature_list,
                "affected_enzymes": affected_enzymes,
                "cyp_clash_detected": len(affected_enzymes) > 0,
                "telemetry": {"drug": drug_telemetry, "food": None},
                "alternatives": [],
                "interaction": {
                    "detected": None,
                    "class_number": None,
                    "class_label": "Whole Food — Constituent-Level Predictions Only",
                    "severity": "whole_food_constituents",
                    "confidence": None,
                    "predicted_class": "MULTI-CONSTITUENT",
                    "outcome": f"{len(constituent_predictions)} constituent-level predictions",
                    "explanation": wf_explanation,
                    "evidence_level": "Phenol-Explorer 3.6 Constituents + XGBoost 3-Class Research Model",
                    "clinical_relevance": (
                        "Whole-food screening evaluates each chemical constituent individually; "
                        "no aggregate food-level class, confidence, or safety verdict is generated."
                    ),
                },
                "mechanism": {
                    "enzymes": affected_enzymes,
                    "pathways": ["18 RDKit MOE Descriptors evaluated per food constituent"],
                    "description": wf_explanation,
                },
                "features": {
                    "constituent_count": len(constituent_predictions),
                    "excluded_missing_smiles_count": missing_cnt,
                    "duplicate_smiles_removed_count": dup_cnt,
                    "intake_level_ignored_by_model": dose_level,
                },
                "explainability": {
                    "method": "Per-Constituent SHAP TreeExplainer",
                    "note": "Each constituent carries its own model-explanation SHAP values.",
                },
                "evidence": [],
                "recommendations": [],
                "model_info": {
                    "type": "TRAINED",
                    "label": "XGBoost + RDKit MOE (Constituent-Level Research Pipeline)",
                    "version": "v3.2.0-research",
                    "disclaimer": disclaimer,
                },
            }

        # ─────────────────────────────────────────────────────────────
        # BRANCH B: SINGLE CHEMICAL COMPOUND
        # ─────────────────────────────────────────────────────────────
        if not food_smiles:
            raise CompoundResolutionError(f"No valid SMILES resolved for '{food_name}'.")

        pred = self._run_batch_inference(
            drug_smiles,
            [food_smiles],
            drug_data_source=drug_prov["data_source"],
            compound_data_sources=[food_meta.get("data_source", "Unknown")],
        )[0]
        food_props = molecular_service.compute_descriptors(food_smiles)
        food_sdf = molecular_service.get_3d_sdf(food_smiles)

        food_prov = {
            "name": food_meta.get("name", food_name.strip().title()),
            "kind": "compound",
            "smiles": food_smiles,
            "pubchem_cid": food_meta.get("pubchem_cid"),
            "cas_number": food_meta.get("cas_number"),
            "source_id": food_meta.get("source_id"),
            "data_source": food_meta.get("data_source", "Unknown"),
            "resolution_status": food_meta.get("resolution_status", "resolved"),
        }

        research_probs = pred["research_probabilities"]
        negative_prob_pct = round(research_probs["class_0_negative"] * 100.0, 2)
        pred_class_id = pred["predicted_class_id"]

        return {
            "analysis_mode": "single_compound",
            "is_whole_food": False,
            "drug": drug_meta.get("name", drug_name.strip().title()),
            "food": food_meta.get("name", food_name.strip().title()),
            "drug_smiles": drug_smiles,
            "food_smiles": food_smiles,
            "drug_sdf": drug_sdf,
            "food_sdf": food_sdf,
            "drug_provenance": drug_prov,
            "food_provenance": food_prov,
            "predicted_class_id": pred_class_id,
            "predicted_class": pred["predicted_class"],
            "class_name": pred["class_name"],
            "class_explanation": pred["class_explanation"],
            "predicted_outcome": pred["predicted_outcome"],
            "confidence": pred["confidence"],
            "severity_index": negative_prob_pct,
            "risk_score": negative_prob_pct,
            "has_interaction": pred["detected"],
            "description": pred["class_explanation"],
            "class_probabilities": research_probs,
            "research_probabilities": research_probs,
            "extracted_features": pred["extracted_features"],
            "applicability": pred["applicability"],
            "top_contributing_features": pred["top_contributing_features"],
            "shap_attributions": pred["shap_attributions"],
            "constituent_count": 1,
            "constituent_predictions": [],
            "cyp_pathways": cyp_pathways,
            "cyp_features": cyp_feature_list,
            "affected_enzymes": affected_enzymes,
            "cyp_clash_detected": len(affected_enzymes) > 0,
            "telemetry": {
                "drug": drug_telemetry,
                "food": {
                    "mw": food_props["mw"],
                    "logp": food_props["logp"],
                    "hbd": food_props["hbd"],
                    "hba": food_props["hba"],
                    "tpsa": food_props["tpsa"],
                    "rotatable_bonds": food_props["rotatable_bonds"],
                    "heavy_atom_count": food_props["heavy_atom_count"],
                    "formal_charge": food_props["formal_charge"],
                    "smiles": food_smiles,
                    "formula": food_props.get("formula"),
                    "inchi": food_props.get("inchi"),
                    "inchikey": food_props.get("inchikey"),
                    "pubchem_cid": str(food_meta.get("pubchem_cid", "")),
                    "chemical_class": food_meta.get("chemical_class", "Dietary Compound"),
                },
            },
            "alternatives": [],
            "interaction": {
                "detected": pred["detected"],
                "class_number": pred_class_id,
                "class_label": pred["class_name"],
                "severity": pred["severity_code"],
                "confidence": pred["confidence"],
                "predicted_class": pred["predicted_class"],
                "outcome": pred["predicted_outcome"],
                "explanation": pred["class_explanation"],
                "evidence_level": "XGBoost 3-Class Research Model (Trained on 1,133,652 DrugBank/FooDB Pairs)",
                "clinical_relevance": (
                    f"Model softmax probability for {pred['class_name']}: "
                    f"{pred['confidence'] * 100:.2f}%. {pred['applicability']['status']}."
                ),
            },
            "mechanism": {
                "enzymes": affected_enzymes,
                "pathways": ["18 RDKit MOE Molecular Interaction Descriptors"],
                "description": pred["class_explanation"],
            },
            "features": {
                **pred["extracted_features"],
                "intake_level_ignored_by_model": dose_level,
            },
            "explainability": {
                "method": "SHAP TreeExplainer (Real XGBoost Margin Attribution)",
                "target_class": pred_class_id,
                "base_value": pred["base_value"],
                "top_contributing_features": pred["top_contributing_features"],
                "attributions": pred["shap_attributions"],
            },
            "evidence": [],
            "recommendations": [],
            "model_info": {
                "type": "TRAINED",
                "label": "XGBoost + RDKit MOE (Research Pipeline)",
                "version": "v3.2.0-research",
                "disclaimer": disclaimer,
            },
        }


ml_service = MLService()
