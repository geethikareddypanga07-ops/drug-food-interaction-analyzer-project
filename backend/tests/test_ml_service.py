"""Integration tests for DrugCentral/Phenol-Explorer catalogs, whole-food analysis, ambiguity, and ML inference."""

import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.database.session import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import AnalysisHistory  # noqa: E402
from app.services.ml_service import ml_service  # noqa: E402
from app.services.molecular_service import (  # noqa: E402
    AmbiguousCompoundError,
    CompoundResolutionError,
    CONSTITUENTS_CATALOG,
    DRUGS_CATALOG,
    FOODS_CATALOG,
)
from ml.features.extractor import MOE_INTERACTION_FEATURE_NAMES  # noqa: E402

client = TestClient(app)


def test_expanded_catalog_sizes_and_provenance():
    assert len(DRUGS_CATALOG) >= 4000
    assert len(FOODS_CATALOG) >= 450
    assert len(CONSTITUENTS_CATALOG) >= 490


@pytest.mark.parametrize(
    "drug,compound",
    [
        ("Warfarin", "Vitamin K"),
        ("Ibuprofen", "Caffeine"),
        ("Metformin", "Curcumin"),
        ("Ciprofloxacin", "Quercetin"),
        ("Simvastatin", "Naringin"),
    ],
)
def test_common_drugs_and_individual_compounds_use_real_xgboost_and_shap(drug: str, compound: str):
    resp = client.post(
        "/api/interactions/analyze",
        json={"drug_name": drug, "food_name": compound, "dose_level": "standard"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["analysis_mode"] == "single_compound"
    assert data["is_whole_food"] is False
    assert data["predicted_class_id"] in (0, 1, 2)
    assert data["predicted_class"] == f"CLASS {data['predicted_class_id']}"
    assert data["drug_provenance"]["data_source"]
    assert data["food_provenance"]["data_source"]

    probs = data["research_probabilities"]
    assert np.isclose(
        probs["class_0_negative"] + probs["class_1_positive"] + probs["class_2_non_significant"],
        1.0,
        atol=1e-4,
    )
    assert list(data["extracted_features"].keys()) == MOE_INTERACTION_FEATURE_NAMES
    assert len(data["shap_attributions"]) == 18
    assert len(data["top_contributing_features"]) == 5
    assert any(abs(item["impact"]) > 0 for item in data["shap_attributions"])
    assert data["alternatives"] == []
    assert data["evidence"] == []
    assert data["recommendations"] == []


def test_dose_level_does_not_alter_xgboost_prediction():
    trace = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Atorvastatin", "food_name": "Caffeine", "dose_level": "trace"},
    ).json()
    concentrated = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Atorvastatin", "food_name": "Caffeine", "dose_level": "concentrated"},
    ).json()

    assert trace["predicted_class_id"] == concentrated["predicted_class_id"]
    assert trace["confidence"] == concentrated["confidence"]
    assert trace["research_probabilities"] == concentrated["research_probabilities"]
    assert trace["shap_attributions"] == concentrated["shap_attributions"]
    assert trace["extracted_features"] == concentrated["extracted_features"]


@pytest.mark.parametrize(
    "whole_food,min_constituents",
    [
        ("Grapefruit", 15),
        ("Green Tea", 40),
        ("Apple [Dessert], whole, raw", 50),
    ],
)
def test_whole_food_evaluates_each_constituent_without_aggregate_prediction(
    whole_food: str, min_constituents: int
):
    resp = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Simvastatin", "food_name": whole_food},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["analysis_mode"] == "whole_food_constituents"
    assert data["is_whole_food"] is True
    # Must NEVER invent an overall food-level class or averaged probabilities
    assert data["predicted_class_id"] is None
    assert data["confidence"] is None
    assert data["research_probabilities"] is None
    assert data["class_probabilities"] is None

    assert data["constituent_count"] >= min_constituents
    preds = data["constituent_predictions"]
    assert len(preds) == data["constituent_count"]

    first = preds[0]
    assert first["food_name"]
    assert first["constituent_name"]
    assert first["smiles"]
    assert first["data_source"] == "Phenol-Explorer 3.6"
    assert first["predicted_class_id"] in (0, 1, 2)
    assert list(first["extracted_features"].keys()) == MOE_INTERACTION_FEATURE_NAMES
    assert len(first["shap_attributions"]) == 18
    assert len(first["top_contributing_features"]) == 5


def test_whole_food_with_no_constituent_data_returns_clear_422():
    resp = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Warfarin", "food_name": "Grass pea, whole, raw"},
    )
    assert resp.status_code == 422
    assert "no chemical constituent smiles data" in resp.json()["detail"].lower()


def test_unknown_drug_returns_422_without_default_fallback():
    with patch("app.services.molecular_service.requests.get", side_effect=RuntimeError("offline")):
        resp = client.post(
            "/api/interactions/analyze",
            json={"drug_name": "NotARealDrugXYZ123", "food_name": "Caffeine"},
        )
        assert resp.status_code == 422
        assert "notarealdrugxyz123" in resp.json()["detail"].lower()

        with pytest.raises(CompoundResolutionError):
            ml_service.predict_interaction("NotARealDrugXYZ123", "Caffeine")


def test_ambiguous_compound_and_food_names_return_candidates():
    with patch("app.services.molecular_service.requests.get", side_effect=RuntimeError("offline")):
        resp_food = client.post(
            "/api/interactions/analyze",
            json={"drug_name": "Warfarin", "food_name": "apple"},
        )
        assert resp_food.status_code == 422
        detail_food = resp_food.json()["detail"]
        assert detail_food["code"] == "AMBIGUOUS_COMPOUND"
        assert detail_food["role"] == "food"
        assert len(detail_food["candidates"]) >= 2

        resp_drug = client.post(
            "/api/interactions/analyze",
            json={"drug_name": "statin", "food_name": "Caffeine"},
        )
        assert resp_drug.status_code == 422
        detail_drug = resp_drug.json()["detail"]
        assert detail_drug["code"] == "AMBIGUOUS_COMPOUND"
        assert detail_drug["role"] == "drug"
        assert len(detail_drug["candidates"]) >= 2

        with pytest.raises(AmbiguousCompoundError):
            ml_service.predict_interaction("statin", "Caffeine")


def test_direct_smiles_and_invalid_smiles():
    resp = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Warfarin", "food_name": "C1=CC=CC=C1"},
    )
    assert resp.status_code == 200
    assert resp.json()["food_smiles"] == "c1ccccc1"
    assert resp.json()["food_provenance"]["data_source"] == "User SMILES"

    with patch("app.services.molecular_service.requests.get", side_effect=RuntimeError("offline")):
        bad = client.post(
            "/api/interactions/analyze",
            json={"drug_name": "Warfarin", "food_name": "C(C)(C"},
        )
        assert bad.status_code == 422


def test_autocomplete_distinguishes_drugs_whole_foods_and_compounds():
    drugs_ac = client.get("/api/drugs/autocomplete", params={"q": "ibu"}).json()
    assert any(item["name"].lower() == "ibuprofen" and item["kind"] == "drug" for item in drugs_ac)

    foods_ac = client.get("/api/foods/autocomplete", params={"q": "grapefruit"}).json()
    assert any(
        item["name"] == "Grapefruit" and item["kind"] == "whole_food" and (item["constituent_count"] or 0) > 0
        for item in foods_ac
    )

    comp_ac = client.get("/api/foods/autocomplete", params={"q": "quercetin"}).json()
    assert any(item["name"].lower() == "quercetin" and item["kind"] == "compound" for item in comp_ac)


def test_legacy_history_preserves_original_value():
    db = SessionLocal()
    rec = AnalysisHistory(
        drug_name="Warfarin",
        food_name="Vitamin K",
        dose_level="standard",
        severity="major",
        predicted_class="CLASS 3",
        confidence=0.94,
        result_json={"drug": "Warfarin", "food": "Vitamin K", "predicted_outcome": "Major / Adverse Interaction"},
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    rec_id = rec.id
    try:
        hist_resp = client.get("/api/history", params={"limit": 20})
        assert hist_resp.status_code == 200
        items = hist_resp.json()
        matched = [i for i in items if i["id"] == rec_id]
        assert len(matched) == 1
        assert matched[0]["severity"] == "major"
        assert matched[0]["predicted_class"] == "CLASS 3"
    finally:
        db.delete(rec)
        db.commit()
        db.close()


def test_research_class_terminology_never_claims_compatible_or_avoid():
    from app.services.ml_service import RESEARCH_CLASS_METADATA

    assert RESEARCH_CLASS_METADATA[0]["class_name"] == "Class 0: Negative"
    assert RESEARCH_CLASS_METADATA[1]["class_name"] == "Class 1: Positive"
    assert RESEARCH_CLASS_METADATA[2]["class_name"] == "Class 2: Non-Significant"
    for meta in RESEARCH_CLASS_METADATA.values():
        combined = f"{meta['class_name']} {meta['predicted_outcome']} {meta['explanation']}".lower()
        assert "compatible" not in combined
        assert "avoid" not in combined


def test_applicability_statuses_exact_similar_out_of_range_and_unknown():
    # 1. Exact training-data compound match (Warfarin + Vitamin K or Atorvastatin + Caffeine)
    # Test directly with _assess_applicability plus real endpoint calls
    sim_resp = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Simvastatin", "food_name": "Quercetin"},
    )
    assert sim_resp.status_code == 200
    sim_app = sim_resp.json()["applicability"]
    assert sim_app["status"] in (
        "Exact training-data compound match",
        "Similar chemical feature range",
    )
    assert sim_app["is_out_of_range"] is False

    # 2. Outside observed training feature range (verified DrugCentral compound naloxegol)
    oor_resp = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "naloxegol", "food_name": "Caffeine"},
    )
    assert oor_resp.status_code == 200
    oor_app = oor_resp.json()["applicability"]
    assert oor_app["status"] == "Outside observed training feature range"
    assert oor_app["is_out_of_range"] is True
    assert len(oor_app["out_of_minmax_features"]) >= 1
    # Must NEVER invent a numeric reliability score or alter XGBoost probabilities
    probs = oor_resp.json()["research_probabilities"]
    assert np.isclose(
        probs["class_0_negative"] + probs["class_1_positive"] + probs["class_2_non_significant"],
        1.0,
        atol=1e-4,
    )

    # 3. Coverage unknown (custom direct SMILES)
    unk_resp = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Warfarin", "food_name": "C1=CC=CC=C1"},
    )
    assert unk_resp.status_code == 200
    assert unk_resp.json()["applicability"]["status"] == "Coverage unknown"

    # 4. PubChem-resolved compound (mocked PUG REST) still gets clean applicability & disclaimer
    fake_pubchem_props = {
        "PropertyTable": {
            "Properties": [
                {
                    "CID": 2519,
                    "CanonicalSMILES": "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",
                    "IsomericSMILES": "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",
                    "IUPACName": "1,3,7-trimethylpurine-2,6-dione",
                    "MolecularWeight": "194.19",
                }
            ]
        }
    }

    class _FakeResp:
        def __init__(self, payload):
            self.status_code = 200
            self._payload = payload

        def json(self):
            return self._payload

    def _fake_requests_get(url, *args, **kwargs):
        if "/cids/JSON" in url:
            return _FakeResp({"IdentifierList": {"CID": [2519]}})
        return _FakeResp(fake_pubchem_props)

    with patch(
        "app.services.molecular_service.requests.get",
        side_effect=_fake_requests_get,
    ):
        pub_resp = client.post(
            "/api/interactions/analyze",
            json={"drug_name": "Warfarin", "food_name": "UnlistedPubChemCompoundXYZ"},
        )
        assert pub_resp.status_code == 200
        assert pub_resp.json()["food_provenance"]["data_source"] == "PubChem PUG REST"
        assert pub_resp.json()["applicability"]["status"] in (
            "Exact training-data compound match",
            "Similar chemical feature range",
            "Outside observed training feature range",
            "Coverage unknown",
        )


def test_exact_training_match_pair_detected():
    # Ciprofloxacin + Aspirin is a benchmark DrugCentral pair matching 00_training.csv
    exact_resp = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Ciprofloxacin", "food_name": "Aspirin"},
    )
    assert exact_resp.status_code == 200
    app_info = exact_resp.json()["applicability"]
    assert app_info["drug_profile_in_training"] is True
    assert app_info["status"] in (
        "Exact training-data compound match",
        "Similar chemical feature range",
    )


def test_whole_food_deduplicates_smiles_and_reports_missing_smiles_counts():
    from rdkit import Chem

    resp = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Simvastatin", "food_name": "Grapefruit"},
    )
    assert resp.status_code == 200
    data = resp.json()
    prov = data["food_provenance"]
    assert prov["constituent_count"] == data["constituent_count"]
    assert prov["total_reported_constituents"] >= prov["constituent_count"]
    assert "excluded_missing_smiles_count" in prov
    assert "duplicate_smiles_removed_count" in prov
    assert "Phenol-Explorer 3.6" in prov["source_limitations"]

    # Every analyzed constituent must have a unique canonical SMILES
    canon_set = set()
    for cp in data["constituent_predictions"]:
        mol = Chem.MolFromSmiles(cp["smiles"])
        assert mol is not None
        canon = Chem.MolToSmiles(mol, isomericSmiles=True)
        assert canon not in canon_set
        canon_set.add(canon)
        assert cp["applicability"]["status"] in (
            "Exact training-data compound match",
            "Similar chemical feature range",
            "Outside observed training feature range",
            "Coverage unknown",
        )


def test_shap_values_match_predicted_class_margin_and_feature_inputs():
    from ml.features.extractor import MolecularFeatureExtractor

    pair = client.post(
        "/api/interactions/analyze",
        json={"drug_name": "Warfarin", "food_name": "Vitamin K"},
    ).json()

    pred_id = pair["predicted_class_id"]
    extracted = pair["extracted_features"]
    drug_smiles = pair["drug_smiles"]
    food_smiles = pair["food_smiles"]
    assert extracted == MolecularFeatureExtractor.extract_features_dict(drug_smiles, food_smiles)

    x_vec = np.asarray(
        [[extracted[col] for col in MOE_INTERACTION_FEATURE_NAMES]],
        dtype=np.float32,
    )
    raw_margin = float(
        ml_service.model.predict(x_vec, output_margin=True)[0, pred_id]
    )
    base_val = float(np.asarray(ml_service.explainer.expected_value).reshape(-1)[pred_id])
    shap_sum = float(sum(item["impact"] for item in pair["shap_attributions"]))
    assert np.isclose(base_val + shap_sum, raw_margin, atol=1e-2)

