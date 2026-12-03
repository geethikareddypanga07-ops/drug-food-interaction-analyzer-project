from pydantic import BaseModel
from typing import Optional, List, Dict, Any


class AnalyzeRequest(BaseModel):
    drug_name: Optional[str] = None
    food_name: Optional[str] = None
    drug: Optional[str] = None
    food: Optional[str] = None
    dose_level: Optional[str] = "standard"

    @property
    def resolved_drug(self) -> str:
        return self.drug_name or self.drug or ""

    @property
    def resolved_food(self) -> str:
        return self.food_name or self.food or ""


class MolecularProperties(BaseModel):
    mw: float
    logp: float
    hbd: int
    hba: int
    tpsa: float
    rotatable_bonds: Optional[int] = 0
    heavy_atom_count: Optional[int] = 0
    formal_charge: Optional[int] = 0
    smiles: Optional[str] = None
    formula: Optional[str] = None
    inchikey: Optional[str] = None
    inchi: Optional[str] = None
    pubchem_cid: Optional[str] = None
    chemical_class: Optional[str] = None


class CYPEnzymeInfo(BaseModel):
    drug_substrate: bool
    food_inhibitor: bool
    food_inducer: bool = False
    clash: bool
    relevance: str = "Medium"
    relevant_class: Optional[str] = "Medium"
    clinical_mechanism: Optional[str] = None


class ShapAttribution(BaseModel):
    feature: str
    impact: float
    positive: bool
    feature_value: Optional[float] = None
    baseline_value: Optional[float] = 0.0
    description: Optional[str] = None


class AlternativeCompound(BaseModel):
    name: str
    risk: str
    score: str
    mechanism: Optional[str] = None
    evidence_level: Optional[str] = None


class ClassProbabilities(BaseModel):
    class_0_negative: float
    class_1_positive: float
    class_2_non_significant: float


class ConstituentPrediction(BaseModel):
    food_name: str
    constituent_name: str
    smiles: str
    source_id: Optional[str] = None
    cas_number: Optional[str] = None
    compound_group: Optional[str] = None
    mean_content: Optional[str] = None
    units: Optional[str] = None
    data_source: str
    predicted_class_id: int
    predicted_class: str
    class_name: str
    class_explanation: str
    confidence: float
    research_probabilities: ClassProbabilities
    extracted_features: Dict[str, float]
    applicability: Optional[Dict[str, Any]] = None
    top_contributing_features: List[ShapAttribution]
    shap_attributions: List[ShapAttribution]


class InteractionDetails(BaseModel):
    detected: Optional[bool] = None
    class_number: Optional[int] = None
    class_label: str
    severity: str
    confidence: Optional[float] = None
    predicted_class: str
    outcome: str
    explanation: str
    evidence_level: str
    clinical_relevance: str


class MechanismDetails(BaseModel):
    enzymes: List[str]
    pathways: List[str]
    description: str


class AnalysisResponse(BaseModel):
    analysis_mode: str = "single_compound"  # single_compound | whole_food_constituents
    is_whole_food: bool = False
    drug: str
    food: str
    drug_smiles: str
    food_smiles: str = ""
    drug_sdf: str = ""
    food_sdf: str = ""
    drug_provenance: Dict[str, Any] = {}
    food_provenance: Dict[str, Any] = {}

    # Single-compound prediction outputs (null for whole foods — no invented aggregate)
    predicted_class_id: Optional[int] = None
    predicted_class: str
    class_name: str
    class_explanation: str
    predicted_outcome: str
    confidence: Optional[float] = None
    severity_index: Optional[float] = None
    class_probabilities: Optional[ClassProbabilities] = None
    research_probabilities: Optional[ClassProbabilities] = None
    extracted_features: Dict[str, float] = {}
    applicability: Optional[Dict[str, Any]] = None
    top_contributing_features: List[ShapAttribution] = []
    shap_attributions: List[ShapAttribution] = []

    # Whole-food constituent predictions
    constituent_count: int = 0
    constituent_predictions: List[ConstituentPrediction] = []

    # Molecular & pathway context
    cyp_pathways: Dict[str, CYPEnzymeInfo]
    cyp_features: Optional[List[Dict[str, Any]]] = None
    affected_enzymes: Optional[List[str]] = None
    cyp_clash_detected: Optional[bool] = None
    has_interaction: Optional[bool] = None
    risk_score: Optional[float] = None
    description: Optional[str] = None
    telemetry: Dict[str, Optional[MolecularProperties]]
    alternatives: List[AlternativeCompound]

    interaction: InteractionDetails
    mechanism: MechanismDetails
    features: Dict[str, Any]
    explainability: Dict[str, Any]
    evidence: List[Dict[str, Any]]
    recommendations: List[str]
    model_info: Dict[str, str]


class EvidenceRequest(BaseModel):
    drug_name: str
    food_name: str
    drug_provenance: Optional[Dict[str, Any]] = None
    food_provenance: Optional[Dict[str, Any]] = None


class EvidenceItem(BaseModel):
    id: str
    title: str
    authors_or_organization: str
    year: Optional[int] = None
    source_name: str
    source_type: str
    evidence_type: str
    summary: str
    pmid: Optional[str] = None
    doi: Optional[str] = None
    url: Optional[str] = None
    doi_url: Optional[str] = None
    directly_discusses_pair: bool = False
    publication_types: List[str] = []


class EvidenceResponse(BaseModel):
    drug_query: str
    food_query: str
    original_drug_name: str
    original_food_name: str
    strongest_evidence_type: str
    human_clinical_evidence_exists: bool
    direct_pair_count: int
    total_results: int
    counts_by_type: Dict[str, int]
    source_disagreement: Optional[str] = None
    evidence_summary: str
    items: List[EvidenceItem]
    source_statuses: List[Dict[str, Any]]
    cached: bool = False


class ManagementRequest(BaseModel):
    drug_name: Optional[str] = None
    food_name: Optional[str] = None
    analysis_result: Optional[Dict[str, Any]] = None
    evidence_result: Optional[Dict[str, Any]] = None


class ManagementResponse(BaseModel):
    drug: str
    food: str
    interaction_summary: Dict[str, Any]
    understanding: Dict[str, Any]
    management_suggestions: List[Dict[str, Any]]
    alternative_foods: List[Dict[str, Any]]
    alternative_foods_note: str
    questions_for_clinician: List[str]
    safety_notice: str


class PdfReportRequest(BaseModel):
    drug_name: Optional[str] = None
    food_name: Optional[str] = None
    analysis_result: Optional[Dict[str, Any]] = None
    evidence_result: Optional[Dict[str, Any]] = None
    management_result: Optional[Dict[str, Any]] = None
