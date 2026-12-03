// ═══════════════════════════════════════════════
// Analysis Types (aligned with backend AnalysisResponse)
// ═══════════════════════════════════════════════

export type ResearchClassKey =
  | 'class_0_negative'
  | 'class_1_positive'
  | 'class_2_non_significant';

export interface AutocompleteItem {
  name: string;
  kind: 'drug' | 'whole_food' | 'compound';
  source: string;
  identifier?: string;
  constituent_count?: number | null;
}

export interface AmbiguousCandidate {
  name: string;
  kind: 'drug' | 'whole_food' | 'compound';
  source: string;
  identifier?: string;
  constituent_count?: number | null;
}

export interface MolecularProperties {
  mw: number;
  logp: number;
  hbd: number;
  hba: number;
  tpsa: number;
  rotatable_bonds?: number;
  heavy_atom_count?: number;
  formal_charge?: number;
  formula?: string;
  smiles?: string;
  inchi?: string;
  inchikey?: string;
  pubchem_cid?: string;
  chemical_class?: string;
}

export interface InteractionResult {
  detected?: boolean | null;
  class_number?: number | null;
  class_label: string;
  severity: string;
  confidence?: number | null;
  predicted_class: string;
  outcome: string;
  explanation: string;
  evidence_level: string;
  clinical_relevance: string;
}

export interface MechanismInfo {
  enzymes: string[];
  pathways: string[];
  description: string;
}

export interface CYPEnzyme {
  drug_substrate: boolean;
  food_inhibitor: boolean;
  food_inducer?: boolean;
  clash: boolean;
  relevance?: string;
  relevant_class?: string;
  clinical_mechanism?: string;
}

export interface ShapAttribution {
  feature: string;
  impact: number;
  positive: boolean;
  feature_value?: number | null;
  baseline_value?: number;
  description?: string;
}

export interface AlternativeCompound {
  name: string;
  risk: string;
  score: string;
  mechanism?: string;
  evidence_level?: string;
}

export interface ClassProbabilities {
  class_0_negative: number;
  class_1_positive: number;
  class_2_non_significant: number;
}

export interface OutOfRangeFeature {
  feature: string;
  value: number;
  train_min?: number;
  train_max?: number;
  train_p01?: number;
  train_p99?: number;
}

export interface ApplicabilityInfo {
  status:
    | 'Exact training-data compound match'
    | 'Similar chemical feature range'
    | 'Outside observed training feature range'
    | 'Coverage unknown';
  is_out_of_range?: boolean;
  drug_profile_in_training?: boolean;
  exact_18_feature_pair_match?: boolean;
  out_of_minmax_features?: OutOfRangeFeature[];
  out_of_p99_features?: OutOfRangeFeature[];
  constituent_status_counts?: Record<string, number>;
  message: string;
}

export interface ConstituentPrediction {
  food_name: string;
  constituent_name: string;
  smiles: string;
  source_id?: string | null;
  cas_number?: string | null;
  compound_group?: string | null;
  mean_content?: string | null;
  units?: string | null;
  data_source: string;
  predicted_class_id: number;
  predicted_class: string;
  class_name: string;
  class_explanation: string;
  confidence: number;
  research_probabilities: ClassProbabilities;
  extracted_features: Record<string, number>;
  top_contributing_features: ShapAttribution[];
  shap_attributions: ShapAttribution[];
  applicability?: ApplicabilityInfo;
}

export interface ProvenanceInfo {
  name?: string;
  kind?: string;
  smiles?: string;
  pubchem_cid?: number | string | null;
  drugbank_id?: string | null;
  drugcentral_id?: string | null;
  cas_rn?: string | null;
  cas_number?: string | null;
  inchikey?: string | null;
  scientific_name?: string | null;
  food_group?: string | null;
  constituent_count?: number;
  total_reported_constituents?: number;
  excluded_missing_smiles_count?: number;
  excluded_missing_smiles_names?: string[];
  duplicate_smiles_removed_count?: number;
  source_limitations?: string;
  coverage_summary?: string;
  source_id?: string | null;
  data_source?: string;
  resolution_status?: string;
}

export interface AnalysisResponse {
  analysis_mode?: 'single_compound' | 'whole_food_constituents';
  is_whole_food?: boolean;
  drug: string;
  food: string;
  drug_smiles: string;
  food_smiles: string;
  drug_sdf: string;
  food_sdf: string;
  drug_provenance?: ProvenanceInfo;
  food_provenance?: ProvenanceInfo;
  predicted_class_id?: number | null;
  predicted_class: string;
  class_name: string;
  class_explanation: string;
  predicted_outcome: string;
  confidence?: number | null;
  severity_index?: number | null;
  class_probabilities?: ClassProbabilities | null;
  research_probabilities?: ClassProbabilities | null;
  applicability?: ApplicabilityInfo;
  extracted_features: Record<string, number>;
  top_contributing_features: ShapAttribution[];
  shap_attributions: ShapAttribution[];
  constituent_count?: number;
  constituent_predictions?: ConstituentPrediction[];
  cyp_pathways: Record<string, CYPEnzyme>;
  cyp_features?: Array<{
    enzyme: string;
    name: string;
    drug_substrate: boolean;
    food_inhibitor: boolean;
    food_inducer?: boolean;
    clash: boolean;
    relevance: string;
    clinical_mechanism?: string;
  }>;
  affected_enzymes?: string[];
  cyp_clash_detected?: boolean;
  has_interaction?: boolean | null;
  risk_score?: number | null;
  description?: string;
  telemetry: {
    drug: MolecularProperties;
    food: MolecularProperties | null;
  };
  alternatives: AlternativeCompound[];

  interaction: InteractionResult;
  mechanism: MechanismInfo;
  features: Record<string, any>;
  explainability: {
    method?: string;
    target_class?: number;
    base_value?: number;
    note?: string;
    top_contributing_features?: ShapAttribution[];
    attributions?: ShapAttribution[];
  };
  evidence: any[];
  recommendations: string[];
  model_info?: {
    type: 'DEMO' | 'TRAINED';
    label?: string;
    version: string;
    disclaimer?: string;
  };
}

export interface BenchmarkPairing {
  id?: number;
  drug: string;
  food: string;
  note: string;
  pathway: string;
}

export type EvidenceCategory =
  | 'Direct clinical evidence'
  | 'Human observational evidence'
  | 'Mechanistic/laboratory evidence'
  | 'General background information'
  | 'No reliable evidence found';

export interface EvidenceItem {
  id: string;
  title: string;
  authors_or_organization: string;
  year?: number | null;
  source_name: string;
  source_type: string;
  evidence_type: EvidenceCategory | string;
  summary: string;
  pmid?: string | null;
  doi?: string | null;
  url?: string | null;
  doi_url?: string | null;
  directly_discusses_pair: boolean;
  publication_types: string[];
}

export interface EvidenceSourceStatus {
  source: string;
  status: string;
  count?: number;
  error?: string;
}

export interface EvidenceResponse {
  drug_query: string;
  food_query: string;
  original_drug_name: string;
  original_food_name: string;
  strongest_evidence_type: EvidenceCategory | string;
  human_clinical_evidence_exists: boolean;
  direct_pair_count: number;
  total_results: number;
  counts_by_type: Record<string, number>;
  source_disagreement?: string | null;
  evidence_summary: string;
  items: EvidenceItem[];
  source_statuses: EvidenceSourceStatus[];
  cached: boolean;
}

export interface ManagementSupportedMechanism {
  statement: string;
  source_title: string;
  source_url: string;
  evidence_type: string;
}

export interface ManagementSuggestion {
  title: string;
  detail: string;
  source_title: string;
  source_url: string;
  evidence_type: string;
}

export interface ManagementAlternativeFood {
  alternative_food: string;
  reason: string;
  source_title: string;
  source_url: string;
  pmid?: string;
}

export interface ManagementResponse {
  drug: string;
  food: string;
  interaction_summary: {
    drug: string;
    food: string;
    is_whole_food: boolean;
    constituent_count?: number | null;
    research_class: string;
    research_probabilities?: ClassProbabilities | null;
    applicability_status: string;
    applicability_warning: boolean;
    applicability_message: string;
    prediction_explanation: string;
    clinical_evidence_status: string;
    human_clinical_evidence_exists: boolean;
    computational_vs_clinical_note: string;
  };
  understanding: {
    simple_explanation: string;
    known_mechanisms: ManagementSupportedMechanism[];
    human_clinical_evidence: string;
    uncertainty_notes: string[];
  };
  management_suggestions: ManagementSuggestion[];
  alternative_foods: ManagementAlternativeFood[];
  alternative_foods_note: string;
  questions_for_clinician: string[];
  safety_notice: string;
}
