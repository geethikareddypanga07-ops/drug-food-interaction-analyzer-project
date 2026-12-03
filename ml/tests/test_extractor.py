"""Verification tests for the 18 MOE interaction feature extractor against original research CSVs."""

import zipfile
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import pytest

from ml.features.extractor import (
    InvalidSMILESError,
    MOE_INTERACTION_FEATURE_NAMES,
    MolecularFeatureExtractor,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TRAIN_ZIP_PATH = REPO_ROOT / "data" / "train_and_external.zip"
EXTERNAL_CSV_PATH = REPO_ROOT / "backend" / "03_external_test_set.csv"
FEATURE_PKL_PATH = REPO_ROOT / "ml" / "models" / "feature_names.pkl"

# Verified canonical SMILES matching DrugBank / FooDB entries in 00_training.csv
SMILES = {
    "atorvastatin": "CC(C)C1=C(C(=C(N1CCC(CC(CC(=O)O)O)O)C2=CC=C(C=C2)F)C3=CC=CC=C3)C(=O)NC4=CC=CC=C4",
    "amlodipine": "CCOC(=O)C1=C(NC(=C(C1C2=CC=CC=C2Cl)C(=O)OC)C)COCCN",
    "ciprofloxacin": "C1CC1N2C=C(C(=O)C3=CC(=C(C=C32)N4CCNCC4)F)C(=O)O",
    "aspirin": "CC(=O)OC1=CC=CC=C1C(=O)O",
    "omeprazole": "CC1=CN=C(C(=C1OC)C)CS(=O)C2=NC3=C(N2)C=C(C=C3)OC",
    "warfarin": "CC(=O)CC(C1=CC=CC=C1)C2=C(O)C3=CC=CC=C3OC2=O",
    "levothyroxine": "NC(CC1=CC(I)=C(OC2=CC(I)=C(O)C(I)=C2)C(I)=C1)C(=O)O",
    "theophylline": "CN1C2=C(C(=O)N(C1=O)C)NC=N2",
    "egcg": "C1C(C(OC2=CC(=CC(=C21)O)O)C3=CC(=C(C(=C3)O)O)O)OC(=O)C4=CC(=C(C(=C4)O)O)O",
    "ethanol": "CCO",
}


@pytest.fixture(scope="module")
def training_df() -> pd.DataFrame:
    assert TRAIN_ZIP_PATH.exists(), f"Missing dataset zip: {TRAIN_ZIP_PATH}"
    with zipfile.ZipFile(TRAIN_ZIP_PATH) as zf:
        with zf.open("00_training.csv") as fh:
            return pd.read_csv(fh)


def test_feature_names_and_order_match_csv_and_artifacts(training_df: pd.DataFrame):
    assert len(MOE_INTERACTION_FEATURE_NAMES) == 18

    train_cols = list(training_df.columns)
    assert train_cols[0] == "LABEL"
    assert train_cols[1:] == MOE_INTERACTION_FEATURE_NAMES

    ext_cols = list(pd.read_csv(EXTERNAL_CSV_PATH, nrows=1).columns)
    assert ext_cols[-1] == "LABEL"
    assert ext_cols[:-1] == MOE_INTERACTION_FEATURE_NAMES

    if FEATURE_PKL_PATH.exists():
        pkl_features = joblib.load(FEATURE_PKL_PATH)
        assert list(pkl_features) == MOE_INTERACTION_FEATURE_NAMES


def test_output_types_and_shapes():
    feat_dict = MolecularFeatureExtractor.extract_features_dict(
        SMILES["atorvastatin"], SMILES["theophylline"]
    )
    assert list(feat_dict.keys()) == MOE_INTERACTION_FEATURE_NAMES
    assert all(isinstance(v, float) for v in feat_dict.values())

    vec = MolecularFeatureExtractor.generate_pairwise_vector(
        SMILES["atorvastatin"], SMILES["theophylline"]
    )
    assert isinstance(vec, np.ndarray)
    assert vec.shape == (18,)
    assert vec.dtype == np.float64

    df = MolecularFeatureExtractor.extract_dataframe(
        SMILES["atorvastatin"], SMILES["theophylline"]
    )
    assert list(df.columns) == MOE_INTERACTION_FEATURE_NAMES
    assert df.shape == (1, 18)


@pytest.mark.parametrize(
    "drug_key,food_key,max_tol",
    [
        ("atorvastatin", "theophylline", 1e-9),
        ("atorvastatin", "egcg", 1e-9),
        ("amlodipine", "theophylline", 1e-9),
        ("ciprofloxacin", "aspirin", 1e-9),
        ("ciprofloxacin", "omeprazole", 1e-9),
        ("levothyroxine", "theophylline", 1e-9),
        ("levothyroxine", "ethanol", 1e-9),
        # Python 2 vs Python 3 half-to-even rounding on 23.517 * 9.500 = 223.4115 -> 223.412 vs 223.411
        ("warfarin", "ethanol", 0.0011),
    ],
)
def test_matches_original_training_csv_rows(
    training_df: pd.DataFrame, drug_key: str, food_key: str, max_tol: float
):
    calc = MolecularFeatureExtractor.extract_features_dict(SMILES[drug_key], SMILES[food_key])

    matches = training_df[
        ((training_df["MRVSA9"] - calc["MRVSA9"]).abs() < 1e-6)
        & ((training_df["EstateVSA7"] - calc["EstateVSA7"]).abs() < 1e-6)
        & ((training_df["EstateVSA2"] - calc["EstateVSA2"]).abs() < 1e-6)
        & ((training_df["PEOEVSA5"] - calc["PEOEVSA5"]).abs() < 1e-6)
        & ((training_df["slogPVSA2"] - calc["slogPVSA2"]).abs() < 1e-6)
        & ((training_df["MTPSA+MTPSA"] - calc["MTPSA+MTPSA"]).abs() < 1e-6)
        & ((training_df["EstateVSA0*LabuteASA"] - calc["EstateVSA0*LabuteASA"]).abs() < 1e-6)
    ]
    assert len(matches) >= 1, f"No matching CSV row found for {drug_key} + {food_key}"

    row = matches.iloc[0]
    for col in MOE_INTERACTION_FEATURE_NAMES:
        diff = abs(calc[col] - float(row[col]))
        assert diff <= max_tol, (
            f"{drug_key} + {food_key} mismatch on '{col}': "
            f"calculated={calc[col]}, csv={row[col]}, diff={diff}"
        )


def test_vsaestate10_nonzero_reproduction(training_df: pd.DataFrame):
    calc = MolecularFeatureExtractor.extract_features_dict(
        SMILES["levothyroxine"], SMILES["theophylline"]
    )
    assert calc["VSAEstate10+VSAEstate10"] == 8.415

    matches = training_df[
        (training_df["MRVSA9"] == calc["MRVSA9"])
        & (training_df["MTPSA+MTPSA"] == calc["MTPSA+MTPSA"])
        & (training_df["EstateVSA0*LabuteASA"] == calc["EstateVSA0*LabuteASA"])
    ]
    assert len(matches) == 1
    assert float(matches.iloc[0]["VSAEstate10+VSAEstate10"]) == 8.415


def test_nonsymmetric_drug_times_food_order():
    forward = MolecularFeatureExtractor.extract_features_dict(
        SMILES["atorvastatin"], SMILES["theophylline"]
    )
    swapped = MolecularFeatureExtractor.extract_features_dict(
        SMILES["theophylline"], SMILES["atorvastatin"]
    )

    # Sums are symmetric
    assert forward["MTPSA+MTPSA"] == swapped["MTPSA+MTPSA"]
    assert forward["VSAEstate7+VSAEstate7"] == swapped["VSAEstate7+VSAEstate7"]

    # Products and drug-only descriptors are non-symmetric
    assert forward["EstateVSA0*LabuteASA"] != swapped["EstateVSA0*LabuteASA"]
    assert forward["EstateVSA1*VSAEstate8"] != swapped["EstateVSA1*VSAEstate8"]
    assert forward["MRVSA9"] != swapped["MRVSA9"]

    drug_moe = MolecularFeatureExtractor.compute_moe_descriptors(SMILES["atorvastatin"], role="drug")
    food_moe = MolecularFeatureExtractor.compute_moe_descriptors(SMILES["theophylline"], role="food")
    assert forward["EstateVSA0*LabuteASA"] == round(drug_moe["EstateVSA0"] * food_moe["LabuteASA"], 3)
    assert forward["EstateVSA1*VSAEstate8"] == round(drug_moe["EstateVSA1"] * food_moe["VSAEstate8"], 3)


@pytest.mark.parametrize("bad_smiles", ["", "   ", None, "NOT_A_SMILES", "C(C)(C", "12345"])
def test_invalid_drug_smiles_raises_clear_error(bad_smiles):
    with pytest.raises(InvalidSMILESError) as exc_info:
        MolecularFeatureExtractor.extract_features_dict(bad_smiles, SMILES["ethanol"])
    assert "drug" in str(exc_info.value).lower()


@pytest.mark.parametrize("bad_smiles", ["", "   ", None, "INVALID_FOOD", "C1CC", "???"])
def test_invalid_food_smiles_raises_clear_error(bad_smiles):
    with pytest.raises(InvalidSMILESError) as exc_info:
        MolecularFeatureExtractor.extract_features_dict(SMILES["aspirin"], bad_smiles)
    assert "food" in str(exc_info.value).lower()
