"""Builds verified drug, whole-food, constituent, and training-reference catalogs."""

import hashlib
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

import numpy as np
import pandas as pd
from rdkit import Chem

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
CATALOG_DIR = REPO_ROOT / "data" / "catalog"

for p in (str(BACKEND_DIR), str(REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.services.molecular_service import DRUG_DATABASE  # noqa: E402
from ml.features.extractor import (  # noqa: E402
    MOE_INTERACTION_FEATURE_NAMES,
    MolecularFeatureExtractor,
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


def hash_18_features(values: List[float]) -> int:
    """Deterministic 64-bit hash of rounded 18 MOE interaction values."""
    key = ",".join(f"{round(float(v), 3):.3f}" for v in values)
    digest = hashlib.blake2b(key.encode("ascii"), digest_size=8).digest()
    return int.from_bytes(digest, "little")


def _read_xlsx_builtin(zip_path: Path, member: str) -> pd.DataFrame:
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(zip_path) as outer:
        with outer.open(member) as inner_fh:
            with zipfile.ZipFile(inner_fh) as xz:
                strings: List[str] = []
                if "xl/sharedStrings.xml" in xz.namelist():
                    root = ET.fromstring(xz.read("xl/sharedStrings.xml"))
                    for si in root:
                        strings.append("".join(t.text or "" for t in si.iter(f"{ns}t")))

                sheet_name = sorted(
                    n for n in xz.namelist() if n.startswith("xl/worksheets/sheet")
                )[0]
                sroot = ET.fromstring(xz.read(sheet_name))
                rows: List[List[str]] = []
                for row in sroot.iter(f"{ns}row"):
                    vals: List[str] = []
                    for cell in row.findall(f"{ns}c"):
                        cell_type = cell.attrib.get("t")
                        val_el = cell.find(f"{ns}v")
                        if val_el is None or val_el.text is None:
                            vals.append("")
                        elif cell_type == "s":
                            vals.append(strings[int(val_el.text)])
                        else:
                            vals.append(val_el.text)
                    if vals:
                        rows.append(vals)
                return pd.DataFrame(rows[1:], columns=rows[0])


def build_training_reference() -> Tuple[Dict[str, Any], Set[Tuple[float, ...]]]:
    """Computes empirical feature bounds, drug signatures, and pair hashes from 00_training.csv."""
    train_zip = REPO_ROOT / "data" / "train_and_external.zip"
    with zipfile.ZipFile(train_zip) as zf:
        with zf.open("00_training.csv") as fh:
            df_tr = pd.read_csv(
                fh,
                usecols=MOE_INTERACTION_FEATURE_NAMES,
                dtype={c: np.float32 for c in MOE_INTERACTION_FEATURE_NAMES},
            )

    bounds: Dict[str, Dict[str, float]] = {}
    for col in MOE_INTERACTION_FEATURE_NAMES:
        s = df_tr[col]
        bounds[col] = {
            "min": round(float(s.min()), 4),
            "p01": round(float(s.quantile(0.01)), 4),
            "p05": round(float(s.quantile(0.05)), 4),
            "median": round(float(s.median()), 4),
            "p95": round(float(s.quantile(0.95)), 4),
            "p99": round(float(s.quantile(0.99)), 4),
            "max": round(float(s.max()), 4),
        }

    drug_sig_df = df_tr[DRUG_13_COLS].drop_duplicates()
    drug_sigs: Set[Tuple[float, ...]] = {
        tuple(round(float(v), 3) for v in row) for row in drug_sig_df.to_numpy()
    }

    arr = df_tr[MOE_INTERACTION_FEATURE_NAMES].to_numpy(dtype=np.float64)
    hashes = np.fromiter((hash_18_features(row) for row in arr), dtype=np.uint64, count=len(arr))
    hashes = np.unique(hashes)
    hashes.sort()
    np.save(CATALOG_DIR / "training_pair_hashes.npy", hashes)

    ref = {
        "training_rows": int(len(df_tr)),
        "unique_18_feature_vectors": int(len(hashes)),
        "unique_13_feature_drug_signatures": int(len(drug_sigs)),
        "feature_bounds": bounds,
        "drug_13_cols": DRUG_13_COLS,
        "drug_13_signatures": [list(s) for s in sorted(drug_sigs)],
    }
    return ref, drug_sigs


def build_drugs_catalog(drug_sigs: Set[Tuple[float, ...]]) -> Dict[str, Dict[str, Any]]:
    tsv_path = RAW_DIR / "drugcentral_structures.smiles.tsv"
    df_dc = pd.read_csv(tsv_path, sep="\t")

    drugs: Dict[str, Dict[str, Any]] = {}
    for _, row in df_dc.iterrows():
        inn = str(row.get("INN") or "").strip()
        smiles = str(row.get("SMILES") or "").strip()
        if not inn or not smiles:
            continue
        mol = Chem.MolFromSmiles(smiles)
        if mol is None or mol.GetNumAtoms() == 0:
            continue

        key = inn.lower()
        dc_id = str(row.get("ID") or "").strip()
        cas_rn = str(row.get("CAS_RN") or "").strip() if pd.notna(row.get("CAS_RN")) else None
        inchikey = (
            str(row.get("InChIKey") or "").strip() if pd.notna(row.get("InChIKey")) else None
        )
        moe = MolecularFeatureExtractor.compute_moe_descriptors(smiles, role="drug")
        in_train = tuple(moe[c] for c in DRUG_13_COLS) in drug_sigs

        drugs[key] = {
            "name": inn,
            "generic_name": inn,
            "smiles": smiles,
            "canonical_smiles": Chem.MolToSmiles(mol, canonical=True),
            "inchikey": inchikey,
            "drugcentral_id": dc_id or None,
            "drugbank_id": None,
            "pubchem_cid": None,
            "cas_rn": cas_rn or None,
            "drug_class": "DrugCentral Pharmaceutical",
            "targets": [],
            "relevant_enzymes": [],
            "description": f"DrugCentral record ID:{dc_id} ({inn}).",
            "data_source": "DrugCentral",
            "source_id": f"DrugCentral:{dc_id}" if dc_id else None,
            "in_training_drug_profiles": in_train,
        }

    for key, meta in DRUG_DATABASE.items():
        mol = Chem.MolFromSmiles(meta["smiles"])
        csmi = Chem.MolToSmiles(mol, canonical=True) if mol else meta["smiles"]
        moe = MolecularFeatureExtractor.compute_moe_descriptors(meta["smiles"], role="drug")
        in_train = tuple(moe[c] for c in DRUG_13_COLS) in drug_sigs

        if key in drugs:
            drugs[key]["drugbank_id"] = meta.get("drugbank_id")
            drugs[key]["pubchem_cid"] = meta.get("pubchem_cid")
            drugs[key]["drug_class"] = meta.get("drug_class") or drugs[key]["drug_class"]
            drugs[key]["targets"] = meta.get("targets", [])
            drugs[key]["relevant_enzymes"] = meta.get("relevant_enzymes", [])
            drugs[key]["description"] = meta.get("description") or drugs[key]["description"]
            drugs[key]["data_source"] = "DrugCentral + Curated DrugBank Metadata"
        else:
            drugs[key] = {
                "name": meta["name"],
                "generic_name": meta.get("generic_name", meta["name"]),
                "smiles": meta["smiles"],
                "canonical_smiles": csmi,
                "inchikey": None,
                "drugcentral_id": None,
                "drugbank_id": meta.get("drugbank_id"),
                "pubchem_cid": meta.get("pubchem_cid"),
                "cas_rn": None,
                "drug_class": meta.get("drug_class", "Pharmaceutical"),
                "targets": meta.get("targets", []),
                "relevant_enzymes": meta.get("relevant_enzymes", []),
                "description": meta.get("description", ""),
                "data_source": "Curated DrugBank Metadata",
                "source_id": meta.get("drugbank_id") or f"CID:{meta.get('pubchem_cid')}",
                "in_training_drug_profiles": in_train,
            }

    return drugs


def build_food_and_constituent_catalogs() -> tuple[Dict[str, Any], Dict[str, Any]]:
    with zipfile.ZipFile(RAW_DIR / "phenolexplorer_foods.csv.zip") as zf:
        with zf.open("foods.csv") as fh:
            df_foods = pd.read_csv(fh)

    df_struct = pd.read_csv(RAW_DIR / "phenolexplorer_structures.csv")
    df_comp = _read_xlsx_builtin(
        RAW_DIR / "phenolexplorer_composition.xlsx.zip", "composition-data.xlsx"
    )

    constituents: Dict[str, Dict[str, Any]] = {}
    for _, row in df_struct.iterrows():
        cname = str(row.get("name") or "").strip()
        smiles = str(row.get("smiles") or "").strip()
        if not cname or not smiles:
            continue
        mol = Chem.MolFromSmiles(smiles)
        if mol is None or mol.GetNumAtoms() == 0:
            continue

        pe_id = str(row.get("id") or "").strip()
        cas = str(row.get("cas_number") or "").strip() if pd.notna(row.get("cas_number")) else None
        formula = str(row.get("formula") or "").strip() if pd.notna(row.get("formula")) else None
        cclass = (
            str(row.get("compound_subclass") or row.get("compound_class") or "").strip()
            or "Polyphenol / Dietary Compound"
        )
        constituents[cname.lower()] = {
            "name": cname,
            "smiles": smiles,
            "canonical_smiles": Chem.MolToSmiles(mol, canonical=True),
            "molecular_formula": formula or None,
            "chemical_class": cclass,
            "cas_number": cas or None,
            "pubchem_cid": None,
            "source_id": f"PE_COMP:{pe_id}" if pe_id else None,
            "data_source": "Phenol-Explorer 3.6",
            "description": f"Dietary bioactive compound from Phenol-Explorer 3.6 ({cclass}).",
        }

    curated_bioactives = [
        {
            "name": "Vitamin K",
            "aliases": ["phylloquinone", "vitamin k1"],
            "chemical_class": "Naphthoquinone",
            "pubchem_cid": 5280483,
            "molecular_formula": "C31H46O2",
            "smiles": "CC1=C(C(=O)C2=CC=CC=C2C1=O)CC=C(C)CCCC(C)CCCC(C)CCCC(C)C",
            "description": "Phylloquinone (Vitamin K1), dietary cofactor for gamma-glutamyl carboxylase.",
        },
        {
            "name": "Caffeine",
            "aliases": ["1,3,7-trimethylxanthine"],
            "chemical_class": "Methylxanthine Alkaloid",
            "pubchem_cid": 2519,
            "molecular_formula": "C8H10N4O2",
            "smiles": "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",
            "description": "Methylxanthine alkaloid present in coffee, tea, and cocoa.",
        },
        {
            "name": "Curcumin",
            "aliases": ["diferuloylmethane"],
            "chemical_class": "Curcuminoid / Polyphenol",
            "pubchem_cid": 969516,
            "molecular_formula": "C21H20O6",
            "smiles": "COC1=C(C=CC(=C1)C=CC(=O)CC(=O)C=CC2=CC(=C(C=C2)O)OC)O",
            "description": "Principal curcuminoid polyphenol found in turmeric (Curcuma longa).",
        },
        {
            "name": "Piperine",
            "aliases": [],
            "chemical_class": "Piperidine Alkaloid",
            "pubchem_cid": 638024,
            "molecular_formula": "C17H19NO3",
            "smiles": "C1CCN(CC1)C(=O)/C=C/C=C/C2=CC3=C(C=C2)OCO3",
            "description": "Alkaloid present in black pepper (Piper nigrum).",
        },
        {
            "name": "Hyperforin",
            "aliases": [],
            "chemical_class": "Phloroglucinol derivative",
            "pubchem_cid": 441298,
            "molecular_formula": "C35H52O4",
            "smiles": "CC(C)=CCC1(C(=O)C2(C(=C(C(=O)C1(C)CC=C(C)C)C(=O)CC(C)C)C(=O)CC2(C)CC=C(C)C)O)C",
            "description": "Major bioactive phloroglucinol constituent of St. John's Wort.",
        },
        {
            "name": "Allicin",
            "aliases": [],
            "chemical_class": "Thiosulfinate / Organosulfur",
            "pubchem_cid": 65036,
            "molecular_formula": "C6H10OS2",
            "smiles": "C=CCSS(=O)CC=C",
            "description": "Organosulfur compound formed in crushed fresh garlic (Allium sativum).",
        },
    ]
    for item in curated_bioactives:
        ckey = item["name"].lower()
        if ckey not in constituents:
            mol = Chem.MolFromSmiles(item["smiles"])
            constituents[ckey] = {
                "name": item["name"],
                "aliases": item.get("aliases", []),
                "smiles": item["smiles"],
                "canonical_smiles": Chem.MolToSmiles(mol, canonical=True) if mol else item["smiles"],
                "molecular_formula": item["molecular_formula"],
                "chemical_class": item["chemical_class"],
                "cas_number": None,
                "pubchem_cid": item["pubchem_cid"],
                "source_id": f"PubChem:{item['pubchem_cid']}",
                "data_source": "Curated / PubChem",
                "description": item["description"],
            }

    # Track constituents per food, deduplicating by canonical SMILES & counting missing SMILES
    comp_by_food: Dict[str, Dict[str, Any]] = {}
    for _, row in df_comp.iterrows():
        food_name = str(row.get("food") or "").strip()
        comp_name = str(row.get("compound") or "").strip()
        if not food_name or not comp_name:
            continue
        fkey = food_name.lower()
        entry = comp_by_food.setdefault(
            fkey,
            {
                "reported_names": set(),
                "missing_names": [],
                "seen_missing": set(),
                "seen_canonical": set(),
                "duplicate_smiles_names": [],
                "constituents": [],
            },
        )
        cname_lower = comp_name.lower()
        if cname_lower in entry["reported_names"]:
            continue
        entry["reported_names"].add(cname_lower)

        const_meta = constituents.get(cname_lower)
        if not const_meta:
            if cname_lower not in entry["seen_missing"]:
                entry["seen_missing"].add(cname_lower)
                entry["missing_names"].append(comp_name)
            continue

        csmi = const_meta["canonical_smiles"]
        if csmi in entry["seen_canonical"]:
            entry["duplicate_smiles_names"].append(comp_name)
            continue
        entry["seen_canonical"].add(csmi)

        mean_val = str(row.get("mean") or "").strip()
        units_val = str(row.get("units") or "").strip()
        comp_group = str(row.get("compound_sub_group") or row.get("compound_group") or "").strip()

        entry["constituents"].append(
            {
                "food_name": food_name,
                "constituent_name": const_meta["name"],
                "smiles": const_meta["smiles"],
                "canonical_smiles": csmi,
                "source_id": const_meta["source_id"],
                "cas_number": const_meta.get("cas_number"),
                "compound_group": comp_group or const_meta["chemical_class"],
                "mean_content": mean_val or None,
                "units": units_val or None,
                "data_source": "Phenol-Explorer 3.6",
            }
        )

    unambiguous_aliases: Dict[str, List[str]] = {
        "tea [green], infusion": ["green tea"],
        "tea [black], infusion": ["black tea"],
        "garlic, fresh": ["garlic"],
        "turmeric, dried": ["turmeric"],
        "broccoli, raw": ["broccoli"],
        "spinach, raw": ["spinach"],
        "banana, raw": ["banana"],
        "coffee beverage [filter]": ["coffee"],
    }

    foods: Dict[str, Dict[str, Any]] = {}
    for _, row in df_foods.iterrows():
        fname = str(row.get("name") or "").strip()
        if not fname:
            continue
        fkey = fname.lower()
        pe_food_id = str(row.get("id") or "").strip()
        sci_name = (
            str(row.get("food_source_scientific_name") or "").strip()
            if pd.notna(row.get("food_source_scientific_name"))
            else None
        )
        fgroup = str(row.get("food_group") or "").strip() or "Whole Food"
        fsub = str(row.get("food_subgroup") or "").strip()

        fstats = comp_by_food.get(fkey)
        const_list = fstats["constituents"] if fstats else []
        missing_names = fstats["missing_names"] if fstats else []
        dup_names = fstats["duplicate_smiles_names"] if fstats else []
        total_reported = len(fstats["reported_names"]) if fstats else 0

        foods[fkey] = {
            "name": fname,
            "scientific_name": sci_name or None,
            "food_group": fgroup,
            "food_subgroup": fsub or None,
            "source_id": f"PE_FOOD:{pe_food_id}" if pe_food_id else None,
            "data_source": "Phenol-Explorer 3.6",
            "aliases": unambiguous_aliases.get(fkey, []),
            "total_reported_constituents": total_reported,
            "constituent_count": len(const_list),
            "excluded_missing_smiles_count": len(missing_names),
            "excluded_missing_smiles_names": missing_names,
            "duplicate_smiles_removed_count": len(dup_names),
            "duplicate_smiles_removed_names": dup_names,
            "constituents": const_list,
            "description": (
                f"{fname} ({sci_name})" if sci_name else fname
            )
            + f" — Phenol-Explorer 3.6 whole food ({len(const_list)} unique SMILES constituents, {len(missing_names)} without SMILES).",
        }

    return foods, constituents


def main() -> None:
    CATALOG_DIR.mkdir(parents=True, exist_ok=True)
    training_ref, drug_sigs = build_training_reference()
    drugs = build_drugs_catalog(drug_sigs)
    foods, constituents = build_food_and_constituent_catalogs()

    (CATALOG_DIR / "training_reference.json").write_text(
        json.dumps(training_ref, indent=2), encoding="utf-8"
    )
    (CATALOG_DIR / "drugs.json").write_text(json.dumps(drugs, indent=2), encoding="utf-8")
    (CATALOG_DIR / "foods.json").write_text(json.dumps(foods, indent=2), encoding="utf-8")
    (CATALOG_DIR / "constituents.json").write_text(
        json.dumps(constituents, indent=2), encoding="utf-8"
    )

    in_train_drugs = sum(1 for v in drugs.values() if v.get("in_training_drug_profiles"))
    total_missing = sum(v["excluded_missing_smiles_count"] for v in foods.values())
    total_dups = sum(v["duplicate_smiles_removed_count"] for v in foods.values())
    print(f"Drugs: {len(drugs)} ({in_train_drugs} matching 13-feature training drug profiles)")
    print(
        f"Foods: {len(foods)} | Unique SMILES constituent pairs: "
        f"{sum(v['constituent_count'] for v in foods.values())} | "
        f"Missing-SMILES excluded: {total_missing} | Canonical-SMILES duplicates skipped: {total_dups}"
    )
    print(f"Training reference: {training_ref['unique_18_feature_vectors']:,} unique 18-feature hashes")


if __name__ == "__main__":
    main()
