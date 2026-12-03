"""RDKit implementation of the 18 PyBioMed MOE drug-food interaction features."""

from typing import Dict, List
import numpy as np
import pandas as pd
from rdkit import Chem
from rdkit.Chem import MolSurf as MOE
from rdkit.Chem.EState import EState_VSA as EVSA


MOE_INTERACTION_FEATURE_NAMES: List[str] = [
    "MTPSA+MTPSA",
    "MRVSA9",
    "MRVSA8",
    "MRVSA0",
    "MRVSA2",
    "VSAEstate10+VSAEstate10",
    "EstateVSA0*LabuteASA",
    "PEOEVSA12",
    "PEOEVSA10",
    "PEOEVSA5",
    "PEOEVSA9",
    "slogPVSA2",
    "slogPVSA0",
    "slogPVSA9",
    "VSAEstate7+VSAEstate7",
    "EstateVSA7",
    "EstateVSA2",
    "EstateVSA1*VSAEstate8",
]


class InvalidSMILESError(ValueError):
    """Raised when a drug or food SMILES string cannot be parsed by RDKit."""


class MolecularFeatureExtractor:
    """Extracts the 18 verified MOE interaction features for a (drug, food) SMILES pair."""

    feature_names: List[str] = list(MOE_INTERACTION_FEATURE_NAMES)

    @staticmethod
    def _parse_mol(smiles: str, role: str = "compound") -> Chem.Mol:
        if not isinstance(smiles, str) or not smiles.strip():
            raise InvalidSMILESError(f"Missing or empty {role} SMILES.")
        cleaned = smiles.strip()
        mol = Chem.MolFromSmiles(cleaned)
        if mol is None or mol.GetNumAtoms() == 0:
            raise InvalidSMILESError(
                f"Invalid {role} SMILES: '{cleaned}' could not be parsed into a valid molecular structure."
            )
        return mol

    @classmethod
    def compute_moe_descriptors(cls, smiles: str, role: str = "compound") -> Dict[str, float]:
        """Computes PyBioMed-compatible MOE-type descriptors rounded to 3 decimal places.

        Explicitly passes ``EVSA.estateBins`` to ``EVSA.VSA_EState_`` to reproduce the
        11-bin behavior of RDKit <= 2018.09.1 (RDKit Issue #2372) used by PyBioMed in the
        reference study, including bin index 10 (``VSAEstate10``).
        """
        mol = cls._parse_mol(smiles, role=role)
        res: Dict[str, float] = {
            "LabuteASA": round(float(MOE.pyLabuteASA(mol, includeHs=1)), 3),
            "MTPSA": round(float(MOE.TPSA(mol)), 3),
        }

        for idx, val in enumerate(MOE.SlogP_VSA_(mol, None, force=1)):
            res[f"slogPVSA{idx}"] = round(float(val), 3)
        for idx, val in enumerate(MOE.SMR_VSA_(mol, None, force=1)):
            res[f"MRVSA{idx}"] = round(float(val), 3)
        for idx, val in enumerate(MOE.PEOE_VSA_(mol, None, force=1)):
            res[f"PEOEVSA{idx}"] = round(float(val), 3)
        for idx, val in enumerate(EVSA.EState_VSA_(mol, None, force=1)):
            res[f"EstateVSA{idx}"] = round(float(val), 3)
        for idx, val in enumerate(EVSA.VSA_EState_(mol, bins=EVSA.estateBins, force=1)):
            res[f"VSAEstate{idx}"] = round(float(val), 3)

        return res

    @classmethod
    def extract_features_dict(cls, drug_smiles: str, food_smiles: str) -> Dict[str, float]:
        """Computes the exact 18 MOE interaction features in reference CSV order."""
        drug = cls.compute_moe_descriptors(drug_smiles, role="drug")
        food = cls.compute_moe_descriptors(food_smiles, role="food")

        # Follows PyInteraction.CalculateInteraction1 (drug-only keys),
        # CalculateInteraction3 (drug + food sums), and CalculateInteraction2 (drug * food products).
        return {
            "MTPSA+MTPSA": round(drug["MTPSA"] + food["MTPSA"], 3),
            "MRVSA9": drug["MRVSA9"],
            "MRVSA8": drug["MRVSA8"],
            "MRVSA0": drug["MRVSA0"],
            "MRVSA2": drug["MRVSA2"],
            "VSAEstate10+VSAEstate10": round(drug["VSAEstate10"] + food["VSAEstate10"], 3),
            "EstateVSA0*LabuteASA": round(drug["EstateVSA0"] * food["LabuteASA"], 3),
            "PEOEVSA12": drug["PEOEVSA12"],
            "PEOEVSA10": drug["PEOEVSA10"],
            "PEOEVSA5": drug["PEOEVSA5"],
            "PEOEVSA9": drug["PEOEVSA9"],
            "slogPVSA2": drug["slogPVSA2"],
            "slogPVSA0": drug["slogPVSA0"],
            "slogPVSA9": drug["slogPVSA9"],
            "VSAEstate7+VSAEstate7": round(drug["VSAEstate7"] + food["VSAEstate7"], 3),
            "EstateVSA7": drug["EstateVSA7"],
            "EstateVSA2": drug["EstateVSA2"],
            "EstateVSA1*VSAEstate8": round(drug["EstateVSA1"] * food["VSAEstate8"], 3),
        }

    @classmethod
    def generate_pairwise_vector(cls, drug_smiles: str, food_smiles: str) -> np.ndarray:
        """Returns a 1D float64 NumPy array of the 18 features in exact reference order."""
        feat_dict = cls.extract_features_dict(drug_smiles, food_smiles)
        return np.array([feat_dict[name] for name in MOE_INTERACTION_FEATURE_NAMES], dtype=np.float64)

    @classmethod
    def extract_dataframe(cls, drug_smiles: str, food_smiles: str) -> pd.DataFrame:
        """Returns a single-row DataFrame with the 18 columns in exact reference order."""
        feat_dict = cls.extract_features_dict(drug_smiles, food_smiles)
        return pd.DataFrame([feat_dict], columns=MOE_INTERACTION_FEATURE_NAMES)
