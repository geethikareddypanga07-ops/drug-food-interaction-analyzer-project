"""Molecular catalog loader, SMILES resolution, provenance tracking, and RDKit 3D services."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from rdkit import Chem
from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
CATALOG_DIR = REPO_ROOT / "data" / "catalog"

# Core curated drug metadata merged into DrugCentral catalog
DRUG_DATABASE: Dict[str, Dict[str, Any]] = {
    "simvastatin": {
        "name": "Simvastatin",
        "generic_name": "Simvastatin",
        "drug_class": "HMG-CoA Reductase Inhibitor (Statin)",
        "drugbank_id": "DB00641",
        "pubchem_cid": 54454,
        "smiles": "CCC(C)(C)C(=O)OC1CC(C)C=C2C=CC(C)C(CCC3CC(O)CC(=O)O3)C21",
        "targets": ["HMG-CoA Reductase"],
        "relevant_enzymes": ["CYP3A4", "CYP3A5", "SLCO1B1"],
        "description": "Lipid-lowering agent metabolized heavily by CYP3A4.",
    },
    "warfarin": {
        "name": "Warfarin",
        "generic_name": "Warfarin Sodium",
        "drug_class": "Vitamin K Antagonist / Anticoagulant",
        "drugbank_id": "DB00682",
        "pubchem_cid": 54678486,
        "smiles": "CC(=O)CC(C1=CC=CC=C1)C2=C(O)C3=CC=CC=C3OC2=O",
        "targets": ["VKORC1", "Prothrombin Factors II, VII, IX, X"],
        "relevant_enzymes": ["CYP2C9", "CYP1A2", "CYP3A4"],
        "description": "Narrow therapeutic index anticoagulant cleared by CYP2C9.",
    },
    "metformin": {
        "name": "Metformin",
        "generic_name": "Metformin Hydrochloride",
        "drug_class": "Biguanide Antihyperglycemic",
        "drugbank_id": "DB00331",
        "pubchem_cid": 4091,
        "smiles": "CN(C)C(=N)N=C(N)N",
        "targets": ["AMPK", "Mitochondrial Complex I"],
        "relevant_enzymes": ["OCT1", "OCT2", "MATE1"],
        "description": "First-line oral antidiabetic excreted unchanged via OCT transporters.",
    },
    "atorvastatin": {
        "name": "Atorvastatin",
        "generic_name": "Atorvastatin Calcium",
        "drug_class": "Synthetic HMG-CoA Reductase Inhibitor",
        "drugbank_id": "DB01076",
        "pubchem_cid": 60823,
        "smiles": "CC(C)C1=C(C(=C(N1CCC(CC(CC(=O)O)O)O)C2=CC=C(C=C2)F)C3=CC=CC=C3)C(=O)NC4=CC=CC=C4",
        "targets": ["HMG-CoA Reductase"],
        "relevant_enzymes": ["CYP3A4", "OATP1B1", "OATP1B3"],
        "description": "Second-generation statin metabolized primarily by hepatic CYP3A4.",
    },
    "amlodipine": {
        "name": "Amlodipine",
        "generic_name": "Amlodipine Besylate",
        "drug_class": "Dihydropyridine Calcium Channel Blocker",
        "drugbank_id": "DB00381",
        "pubchem_cid": 2162,
        "smiles": "CCOC(=O)C1=C(NC(=C(C1C2=CC=CC=C2Cl)C(=O)OC)C)COCCN",
        "targets": ["Voltage-dependent L-type calcium channels (CACNA1C)"],
        "relevant_enzymes": ["CYP3A4", "CYP3A5"],
        "description": "Vasodilator metabolized by CYP3A4.",
    },
    "aspirin": {
        "name": "Aspirin",
        "generic_name": "Acetylsalicylic Acid",
        "drug_class": "NSAID / Antiplatelet",
        "drugbank_id": "DB00945",
        "pubchem_cid": 2244,
        "smiles": "CC(=O)OC1=CC=CC=C1C(=O)O",
        "targets": ["COX-1", "COX-2"],
        "relevant_enzymes": ["Butyrylcholinesterase", "CYP2C9"],
        "description": "Irreversible inhibitor of platelet cyclooxygenase-1.",
    },
    "clopidogrel": {
        "name": "Clopidogrel",
        "generic_name": "Clopidogrel Bisulfate",
        "drug_class": "Thienopyridine P2Y12 Inhibitor",
        "drugbank_id": "DB00758",
        "pubchem_cid": 60606,
        "smiles": "COC(=O)C1(CCN2CCC3=C(C21)C=CS3)C4=CC=CC=C4Cl",
        "targets": ["P2Y12 Purinergic Receptor"],
        "relevant_enzymes": ["CYP2C19", "CYP1A2", "CYP2B6", "CYP3A4"],
        "description": "Prodrug bioactivated predominantly by CYP2C19.",
    },
    "omeprazole": {
        "name": "Omeprazole",
        "generic_name": "Omeprazole",
        "drug_class": "Proton Pump Inhibitor (PPI)",
        "drugbank_id": "DB00338",
        "pubchem_cid": 4594,
        "smiles": "CC1=CN=C(C(=C1OC)C)CS(=O)C2=NC3=C(N2)C=C(C=C3)OC",
        "targets": ["Gastric H+/K+ ATPase"],
        "relevant_enzymes": ["CYP2C19", "CYP3A4"],
        "description": "CYP2C19 competitive inhibitor and moderate CYP3A4 substrate.",
    },
    "ciprofloxacin": {
        "name": "Ciprofloxacin",
        "generic_name": "Ciprofloxacin",
        "drug_class": "Fluoroquinolone Antibacterial",
        "drugbank_id": "DB00537",
        "pubchem_cid": 2764,
        "smiles": "C1CC1N2C=C(C(=O)C3=CC(=C(C=C32)N4CCNCC4)F)C(=O)O",
        "targets": ["DNA Gyrase", "Topoisomerase IV"],
        "relevant_enzymes": ["CYP1A2"],
        "description": "Potent inhibitor of CYP1A2.",
    },
    "digoxin": {
        "name": "Digoxin",
        "generic_name": "Digoxin",
        "drug_class": "Cardiac Glycoside",
        "drugbank_id": "DB01075",
        "pubchem_cid": 2724385,
        "smiles": "CC1C(O)C(O)C(OC2C(O)C(O)C(OC3C(O)C(O)C(OC4CCC5(C)C(CCC6C5CC(O)C7(C)C6CCC7C8=CC(=O)OC8)C4)OC3C)OC2C)OC1",
        "targets": ["Na+/K+-exchanging ATPase"],
        "relevant_enzymes": ["P-glycoprotein (ABCB1)"],
        "description": "Narrow therapeutic index substrate of ABCB1/P-gp.",
    },
    "lisinopril": {
        "name": "Lisinopril",
        "generic_name": "Lisinopril",
        "drug_class": "ACE Inhibitor",
        "drugbank_id": "DB00722",
        "pubchem_cid": 5362119,
        "smiles": "C1CC(N(C1)C(CCC2=CC=CC=C2)NC(CCCCN)C(=O)O)C(=O)O",
        "targets": ["Angiotensin Converting Enzyme (ACE)"],
        "relevant_enzymes": ["Renal clearance (unchanged)"],
        "description": "Hydrophilic ACE inhibitor excreted unchanged.",
    },
}

FOOD_DATABASE: Dict[str, Dict[str, Any]] = {
    "vitamin k": {
        "name": "Vitamin K",
        "compound": "Phylloquinone (Vitamin K1)",
        "chemical_class": "Naphthoquinone",
        "pubchem_cid": 5280483,
        "molecular_formula": "C31H46O2",
        "smiles": "CC1=C(C(=O)C2=CC=CC=C2C1=O)CC=C(C)CCCC(C)CCCC(C)CCCC(C)C",
        "description": "Essential fat-soluble cofactor for gamma-glutamyl carboxylase.",
    },
    "caffeine": {
        "name": "Caffeine",
        "compound": "1,3,7-Trimethylxanthine",
        "chemical_class": "Methylxanthine Alkaloid",
        "pubchem_cid": 2519,
        "molecular_formula": "C8H10N4O2",
        "smiles": "CN1C=NC2=C1C(=O)N(C(=O)N2C)C",
        "description": "Methylxanthine alkaloid present in coffee, tea, and cocoa.",
    },
    "curcumin": {
        "name": "Curcumin",
        "compound": "Curcumin (Diferuloylmethane)",
        "chemical_class": "Curcuminoid / Polyphenol",
        "pubchem_cid": 969516,
        "molecular_formula": "C21H20O6",
        "smiles": "COC1=C(C=CC(=C1)C=CC(=O)CC(=O)C=CC2=CC(=C(C=C2)O)OC)O",
        "description": "Principal polyphenol of turmeric (Curcuma longa).",
    },
}


class CompoundResolutionError(ValueError):
    """Raised when a drug, whole food, or chemical constituent cannot be resolved."""


class AmbiguousCompoundError(ValueError):
    """Raised when a query matches multiple candidate compounds or foods."""

    def __init__(self, message: str, role: str, candidates: List[Dict[str, Any]]):
        super().__init__(message)
        self.role = role
        self.candidates = candidates


def _load_json_catalog(filename: str, fallback: Dict[str, Any]) -> Dict[str, Any]:
    path = CATALOG_DIR / filename
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return dict(fallback)


DRUGS_CATALOG: Dict[str, Dict[str, Any]] = _load_json_catalog("drugs.json", DRUG_DATABASE)
FOODS_CATALOG: Dict[str, Dict[str, Any]] = _load_json_catalog("foods.json", {})
CONSTITUENTS_CATALOG: Dict[str, Dict[str, Any]] = _load_json_catalog(
    "constituents.json", FOOD_DATABASE
)

# Build exact alias lookup tables for Foods and Constituents
FOOD_ALIASES: Dict[str, str] = {}
for _fkey, _fval in FOODS_CATALOG.items():
    for _alias in _fval.get("aliases", []):
        FOOD_ALIASES[_alias.strip().lower()] = _fkey

CONSTITUENT_ALIASES: Dict[str, str] = {}
for _ckey, _cval in CONSTITUENTS_CATALOG.items():
    for _alias in _cval.get("aliases", []):
        CONSTITUENT_ALIASES[_alias.strip().lower()] = _ckey


class MolecularService:
    @staticmethod
    def _looks_like_smiles(query: str) -> bool:
        """Heuristic check for explicit SMILES strings containing structural tokens."""
        return any(ch in query for ch in ("=", "#", "(", ")", "[", "]", "@", "/", "\\", "1", "2"))

    @staticmethod
    def _validate_smiles(smiles: str) -> Optional[str]:
        try:
            mol = Chem.MolFromSmiles(smiles.strip())
            if mol is not None and mol.GetNumAtoms() > 0:
                return Chem.MolToSmiles(mol, canonical=True)
        except Exception:
            pass
        return None

    @staticmethod
    def _pubchem_fetch_properties_for_cid(cid: int) -> Optional[Dict[str, Any]]:
        try:
            url = (
                f"https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/{cid}/property/"
                "CanonicalSMILES,ConnectivitySMILES,IsomericSMILES,MolecularFormula,MolecularWeight,Title/JSON"
            )
            resp = requests.get(url, timeout=5.0)
            if resp.status_code != 200:
                return None
            props = resp.json()["PropertyTable"]["Properties"][0]
            smiles = (
                props.get("IsomericSMILES")
                or props.get("CanonicalSMILES")
                or props.get("ConnectivitySMILES")
            )
            if not smiles or MolecularService._validate_smiles(smiles) is None:
                return None
            return {
                "name": props.get("Title", f"CID {cid}"),
                "smiles": smiles,
                "molecular_formula": props.get("MolecularFormula"),
                "molecular_weight": float(props.get("MolecularWeight", 0)),
                "pubchem_cid": cid,
                "source_id": f"PubChem:{cid}",
                "data_source": "PubChem PUG REST",
                "resolution_status": "resolved",
            }
        except Exception:
            return None

    @staticmethod
    def _pubchem_resolve_exact(query: str, role: str) -> Optional[Dict[str, Any]]:
        """Queries PubChem by exact compound name, detecting multi-CID or autocomplete ambiguity."""
        try:
            cids_url = (
                "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/"
                f"{requests.utils.quote(query)}/cids/JSON"
            )
            resp = requests.get(cids_url, timeout=5.0)
            if resp.status_code == 200:
                cids = resp.json().get("IdentifierList", {}).get("CID", [])
                if len(cids) == 1:
                    meta = MolecularService._pubchem_fetch_properties_for_cid(int(cids[0]))
                    if meta:
                        meta["kind"] = "drug" if role == "drug" else "compound"
                        return meta
                elif len(cids) > 1:
                    candidates: List[Dict[str, Any]] = []
                    for cid in cids[:6]:
                        info = MolecularService._pubchem_fetch_properties_for_cid(int(cid))
                        if info:
                            candidates.append(
                                {
                                    "name": info["name"],
                                    "kind": "drug" if role == "drug" else "compound",
                                    "source": "PubChem PUG REST",
                                    "identifier": f"PubChem:{cid}",
                                }
                            )
                    if len(candidates) > 1:
                        raise AmbiguousCompoundError(
                            f"Multiple PubChem compounds match '{query}'. Please select the exact compound.",
                            role=role,
                            candidates=candidates,
                        )
                    if len(candidates) == 1:
                        info = MolecularService._pubchem_fetch_properties_for_cid(int(cids[0]))
                        if info:
                            info["kind"] = "drug" if role == "drug" else "compound"
                            return info
        except AmbiguousCompoundError:
            raise
        except Exception:
            pass
        return None

    @staticmethod
    def _pubchem_autocomplete(query: str, limit: int = 8) -> List[str]:
        try:
            url = (
                "https://pubchem.ncbi.nlm.nih.gov/rest/autocomplete/compound/"
                f"{requests.utils.quote(query)}/json?limit={limit}"
            )
            resp = requests.get(url, timeout=4.0)
            if resp.status_code == 200:
                return resp.json().get("dictionary_terms", {}).get("compound", []) or []
        except Exception:
            pass
        return []

    @staticmethod
    def resolve_drug(query: str) -> Tuple[str, Dict[str, Any]]:
        """Resolves a drug name or SMILES via DrugCentral catalog, PubChem, or direct SMILES."""
        if not isinstance(query, str) or not query.strip():
            raise CompoundResolutionError("Missing or empty drug name.")

        raw = query.strip()
        cleaned = raw.lower()

        # 1. Exact DrugCentral / curated match
        if cleaned in DRUGS_CATALOG:
            meta = dict(DRUGS_CATALOG[cleaned])
            meta["kind"] = "drug"
            meta["resolution_status"] = "resolved"
            return meta["smiles"], meta

        # 2. Direct valid SMILES string
        if MolecularService._looks_like_smiles(raw):
            canonical = MolecularService._validate_smiles(raw)
            if canonical:
                return canonical, {
                    "name": raw,
                    "kind": "drug",
                    "smiles": canonical,
                    "data_source": "User SMILES",
                    "source_id": "USER_SMILES",
                    "resolution_status": "resolved",
                    "description": "Direct SMILES structure provided for drug.",
                }

        # 3. Exact PubChem lookup (with multi-CID ambiguity detection)
        pubchem_meta = MolecularService._pubchem_resolve_exact(raw, role="drug")
        if pubchem_meta:
            return pubchem_meta["smiles"], pubchem_meta

        # 4. Ambiguity detection across local DrugCentral catalog & PubChem autocomplete
        candidates: List[Dict[str, Any]] = []
        if len(cleaned) >= 3:
            local_matches = [
                v for k, v in DRUGS_CATALOG.items() if cleaned in k
            ][:8]
            for item in local_matches:
                candidates.append(
                    {
                        "name": item["name"],
                        "kind": "drug",
                        "source": item.get("data_source", "DrugCentral"),
                        "identifier": item.get("drugbank_id")
                        or item.get("source_id")
                        or "",
                    }
                )

            if not candidates:
                for term in MolecularService._pubchem_autocomplete(raw, limit=6):
                    candidates.append(
                        {
                            "name": term,
                            "kind": "drug",
                            "source": "PubChem Autocomplete",
                            "identifier": "PubChem",
                        }
                    )

        if len(candidates) >= 1:
            raise AmbiguousCompoundError(
                f"Drug '{raw}' did not uniquely match one compound. Please select a specific compound from the candidates below.",
                role="drug",
                candidates=candidates,
            )

        raise CompoundResolutionError(
            f"Could not resolve drug '{raw}' to a verified chemical SMILES structure in DrugCentral or PubChem."
        )

    @staticmethod
    def resolve_food_or_constituent(query: str) -> Tuple[Optional[str], Dict[str, Any]]:
        """Resolves a food query into either a Whole Food (with constituents) or an individual chemical compound."""
        if not isinstance(query, str) or not query.strip():
            raise CompoundResolutionError("Missing or empty food or compound name.")

        raw = query.strip()
        cleaned = raw.lower()

        # 1. Exact whole food match (or unambiguous alias) in Phenol-Explorer 3.6
        food_key = cleaned if cleaned in FOODS_CATALOG else FOOD_ALIASES.get(cleaned)
        if food_key and food_key in FOODS_CATALOG:
            fmeta = dict(FOODS_CATALOG[food_key])
            fmeta["kind"] = "whole_food"
            fmeta["resolution_status"] = "resolved"
            return None, fmeta

        # 2. Exact constituent / bioactive match (or unambiguous alias)
        const_key = cleaned if cleaned in CONSTITUENTS_CATALOG else CONSTITUENT_ALIASES.get(cleaned)
        if const_key and const_key in CONSTITUENTS_CATALOG:
            cmeta = dict(CONSTITUENTS_CATALOG[const_key])
            cmeta["kind"] = "compound"
            cmeta["resolution_status"] = "resolved"
            return cmeta["smiles"], cmeta

        # 3. Allow DrugCentral single molecules as chemical targets when tested as compounds
        if cleaned in DRUGS_CATALOG:
            dmeta = dict(DRUGS_CATALOG[cleaned])
            dmeta["kind"] = "compound"
            dmeta["resolution_status"] = "resolved"
            return dmeta["smiles"], dmeta

        # 4. Direct valid SMILES string
        if MolecularService._looks_like_smiles(raw):
            canonical = MolecularService._validate_smiles(raw)
            if canonical:
                return canonical, {
                    "name": raw,
                    "kind": "compound",
                    "smiles": canonical,
                    "data_source": "User SMILES",
                    "source_id": "USER_SMILES",
                    "resolution_status": "resolved",
                    "description": "Direct SMILES structure provided for compound.",
                }

        # 5. Exact PubChem chemical lookup
        pubchem_meta = MolecularService._pubchem_resolve_exact(raw, role="food")
        if pubchem_meta:
            return pubchem_meta["smiles"], pubchem_meta

        # 6. Ambiguity detection across Whole Foods, Constituents, and PubChem autocomplete
        candidates: List[Dict[str, Any]] = []
        if len(cleaned) >= 3:
            for k, v in FOODS_CATALOG.items():
                if cleaned in k or any(cleaned in a for a in v.get("aliases", [])):
                    candidates.append(
                        {
                            "name": v["name"],
                            "kind": "whole_food",
                            "source": v.get("data_source", "Phenol-Explorer 3.6"),
                            "identifier": v.get("source_id", ""),
                            "constituent_count": v.get("constituent_count", 0),
                        }
                    )
                    if len(candidates) >= 6:
                        break

            for k, v in CONSTITUENTS_CATALOG.items():
                if cleaned in k:
                    candidates.append(
                        {
                            "name": v["name"],
                            "kind": "compound",
                            "source": v.get("data_source", "Phenol-Explorer 3.6"),
                            "identifier": v.get("source_id", ""),
                        }
                    )
                    if len(candidates) >= 10:
                        break

            if not candidates:
                for term in MolecularService._pubchem_autocomplete(raw, limit=6):
                    candidates.append(
                        {
                            "name": term,
                            "kind": "compound",
                            "source": "PubChem Autocomplete",
                            "identifier": "PubChem",
                        }
                    )

        if len(candidates) >= 1:
            raise AmbiguousCompoundError(
                f"'{raw}' matched multiple foods or chemical compounds. Please select the exact entry below.",
                role="food",
                candidates=candidates,
            )

        raise CompoundResolutionError(
            f"Could not resolve food or compound '{raw}' in Phenol-Explorer 3.6, the constituent catalog, or PubChem."
        )

    @staticmethod
    def resolve_smiles(query: str, role: str = "compound") -> Tuple[str, Dict[str, Any]]:
        """Resolves a single chemical SMILES (drugs or individual compounds)."""
        if role == "drug":
            return MolecularService.resolve_drug(query)
        smiles, meta = MolecularService.resolve_food_or_constituent(query)
        if meta.get("kind") == "whole_food":
            raise CompoundResolutionError(
                f"'{meta['name']}' is a whole food with {meta.get('constituent_count', 0)} chemical constituents, not a single SMILES molecule."
            )
        if not smiles:
            raise CompoundResolutionError(f"No single SMILES structure available for '{query}'.")
        return smiles, meta

    @staticmethod
    def search_drugs(query: str = "", limit: int = 50) -> List[Dict[str, Any]]:
        q = (query or "").strip().lower()
        results: List[Dict[str, Any]] = []
        # Exact/prefix matches first
        items = list(DRUGS_CATALOG.items())
        if q:
            exact = [v for k, v in items if k == q]
            prefix = [v for k, v in items if k != q and k.startswith(q)]
            sub = [
                v
                for k, v in items
                if k != q
                and not k.startswith(q)
                and (
                    q in k
                    or q in (v.get("drug_class") or "").lower()
                    or q in (v.get("drugbank_id") or "").lower()
                    or q in (v.get("cas_rn") or "").lower()
                )
            ]
            ordered = exact + prefix + sub
        else:
            ordered = [v for _, v in items]

        for data in ordered[:limit]:
            results.append(
                {
                    "name": data["name"],
                    "generic_name": data.get("generic_name"),
                    "drug_class": data.get("drug_class"),
                    "identifier": data.get("drugbank_id")
                    or data.get("source_id")
                    or (f"CID:{data['pubchem_cid']}" if data.get("pubchem_cid") else None),
                    "data_source": data.get("data_source", "DrugCentral"),
                    "targets": data.get("targets", []),
                    "relevant_enzymes": data.get("relevant_enzymes", []),
                }
            )
        return results

    @staticmethod
    def autocomplete_drugs(query: str, limit: int = 12) -> List[Dict[str, Any]]:
        q = (query or "").strip().lower()
        if not q:
            return []
        exact = [v for k, v in DRUGS_CATALOG.items() if k == q]
        prefix = [v for k, v in DRUGS_CATALOG.items() if k != q and k.startswith(q)]
        contains = [v for k, v in DRUGS_CATALOG.items() if k != q and not k.startswith(q) and q in k]
        ordered = (exact + prefix + contains)[:limit]

        items = [
            {
                "name": d["name"],
                "kind": "drug",
                "source": d.get("data_source", "DrugCentral"),
                "identifier": d.get("drugbank_id") or d.get("source_id") or "",
                "constituent_count": None,
            }
            for d in ordered
        ]

        if len(items) < 5 and len(q) >= 3:
            seen = {i["name"].lower() for i in items}
            for term in MolecularService._pubchem_autocomplete(query.strip(), limit=6):
                if term.lower() not in seen:
                    seen.add(term.lower())
                    items.append(
                        {
                            "name": term,
                            "kind": "drug",
                            "source": "PubChem",
                            "identifier": "PubChem",
                            "constituent_count": None,
                        }
                    )
                    if len(items) >= limit:
                        break
        return items

    @staticmethod
    def search_foods_and_constituents(
        query: str = "", limit: int = 50, kind: str = "all"
    ) -> List[Dict[str, Any]]:
        q = (query or "").strip().lower()
        results: List[Dict[str, Any]] = []

        if kind in ("all", "whole_food"):
            f_items = list(FOODS_CATALOG.values())
            if q:
                f_items = [
                    v
                    for v in f_items
                    if q in v["name"].lower()
                    or q in (v.get("scientific_name") or "").lower()
                    or q in (v.get("food_group") or "").lower()
                    or any(q in a for a in v.get("aliases", []))
                ]
            for v in f_items[:limit]:
                results.append(
                    {
                        "name": v["name"],
                        "kind": "whole_food",
                        "compound": f"{v.get('constituent_count', 0)} verified constituents",
                        "constituent_count": v.get("constituent_count", 0),
                        "chemical_class": v.get("food_group", "Whole Food"),
                        "data_source": v.get("data_source", "Phenol-Explorer 3.6"),
                        "source_id": v.get("source_id"),
                        "description": v.get("description"),
                    }
                )

        if kind in ("all", "compound"):
            remaining = max(0, limit - len(results)) if kind == "all" else limit
            c_items = list(CONSTITUENTS_CATALOG.values())
            if q:
                c_items = [
                    v
                    for v in c_items
                    if q in v["name"].lower()
                    or q in (v.get("chemical_class") or "").lower()
                    or any(q in a for a in v.get("aliases", []))
                ]
            for v in c_items[:remaining]:
                results.append(
                    {
                        "name": v["name"],
                        "kind": "compound",
                        "compound": v["name"],
                        "constituent_count": None,
                        "molecular_formula": v.get("molecular_formula"),
                        "pubchem_cid": v.get("pubchem_cid"),
                        "chemical_class": v.get("chemical_class"),
                        "smiles": v.get("smiles"),
                        "data_source": v.get("data_source", "Phenol-Explorer 3.6"),
                        "source_id": v.get("source_id"),
                        "description": v.get("description"),
                    }
                )

        return results

    @staticmethod
    def autocomplete_foods(query: str, limit: int = 12) -> List[Dict[str, Any]]:
        q = (query or "").strip().lower()
        if not q:
            return []

        food_hits: List[Dict[str, Any]] = []
        for k, v in FOODS_CATALOG.items():
            aliases = v.get("aliases", [])
            if k == q or q in aliases:
                food_hits.insert(0, v)
            elif k.startswith(q) or any(a.startswith(q) for a in aliases):
                food_hits.append(v)
            elif q in k or any(q in a for a in aliases):
                food_hits.append(v)

        const_hits: List[Dict[str, Any]] = []
        for k, v in CONSTITUENTS_CATALOG.items():
            aliases = v.get("aliases", [])
            if k == q or q in aliases:
                const_hits.insert(0, v)
            elif k.startswith(q) or any(a.startswith(q) for a in aliases):
                const_hits.append(v)
            elif q in k or any(q in a for a in aliases):
                const_hits.append(v)

        items: List[Dict[str, Any]] = []
        for v in food_hits[:6]:
            items.append(
                {
                    "name": v["name"],
                    "kind": "whole_food",
                    "source": v.get("data_source", "Phenol-Explorer 3.6"),
                    "identifier": v.get("source_id", ""),
                    "constituent_count": v.get("constituent_count", 0),
                }
            )
        for v in const_hits[: max(4, limit - len(items))]:
            items.append(
                {
                    "name": v["name"],
                    "kind": "compound",
                    "source": v.get("data_source", "Phenol-Explorer 3.6"),
                    "identifier": v.get("source_id", ""),
                    "constituent_count": None,
                }
            )

        if len(items) < 5 and len(q) >= 3:
            seen = {i["name"].lower() for i in items}
            for term in MolecularService._pubchem_autocomplete(query.strip(), limit=6):
                if term.lower() not in seen:
                    seen.add(term.lower())
                    items.append(
                        {
                            "name": term,
                            "kind": "compound",
                            "source": "PubChem",
                            "identifier": "PubChem",
                            "constituent_count": None,
                        }
                    )
                    if len(items) >= limit:
                        break
        return items[:limit]

    @staticmethod
    def compute_descriptors(smiles: str) -> Dict[str, Any]:
        """Calculates physicochemical descriptors using RDKit."""
        mol = Chem.MolFromSmiles(smiles)
        if not mol:
            raise CompoundResolutionError(f"Invalid SMILES for descriptor calculation: '{smiles}'")

        formula = rdMolDescriptors.CalcMolFormula(mol)
        try:
            inchi = Chem.MolToInchi(mol)
        except Exception:
            inchi = None
        try:
            inchikey = Chem.MolToInchiKey(mol) if inchi else "UNKNOWN"
        except Exception:
            inchikey = "UNKNOWN"

        return {
            "mw": round(float(Descriptors.MolWt(mol)), 2),
            "logp": round(float(Descriptors.MolLogP(mol)), 2),
            "hbd": int(Descriptors.NumHDonors(mol)),
            "hba": int(Descriptors.NumHAcceptors(mol)),
            "tpsa": round(float(Descriptors.TPSA(mol)), 2),
            "rotatable_bonds": int(Descriptors.NumRotatableBonds(mol)),
            "heavy_atom_count": int(mol.GetNumHeavyAtoms()),
            "formal_charge": int(Chem.GetFormalCharge(mol)),
            "formula": formula,
            "inchi": inchi,
            "inchikey": inchikey,
        }

    @staticmethod
    def get_3d_sdf(smiles: str) -> str:
        """Generates 3D Cartesian coordinates in SDF/MOL block format using RDKit MMFF94."""
        try:
            mol = Chem.MolFromSmiles(smiles)
            if not mol:
                return ""
            mol = Chem.AddHs(mol)

            params = AllChem.ETKDGv3()
            params.randomSeed = 42
            res = AllChem.EmbedMolecule(mol, params)
            if res < 0:
                res = AllChem.EmbedMolecule(mol, AllChem.ETKDG())

            try:
                AllChem.MMFFOptimizeMolecule(mol, maxIters=200)
            except Exception:
                pass

            return Chem.MolToMolBlock(mol)
        except Exception:
            try:
                mol = Chem.MolFromSmiles(smiles)
                AllChem.Compute2DCoords(mol)
                return Chem.MolToMolBlock(mol)
            except Exception:
                return ""


molecular_service = MolecularService()
