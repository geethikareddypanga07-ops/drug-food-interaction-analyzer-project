import { useState, useEffect, useRef } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import {
  CheckCircle2,
  ArrowLeftRight,
  Copy,
  FileJson,
  Share2,
  Printer,
  RotateCcw,
  Search,
  ArrowRight,
  Info,
  ShieldAlert,
  Check,
  Atom,
  Dna,
  SlidersHorizontal,
  ArrowUpRight,
  FileSpreadsheet,
  ChevronDown,
  ChevronUp,
  AlertTriangle,
  Layers,
  FileDown,
  Loader2,
} from 'lucide-react';
import AppShell from '../components/layout/AppShell';
import MolecularComparisonPanel from '../components/MolecularComparisonPanel';
import JsonViewerModal from '../components/JsonViewerModal';
import EvidenceExplorerPanel from '../components/EvidenceExplorerPanel';
import InteractionManagementPanel from '../components/InteractionManagementPanel';
import { analysisService } from '../services/api';
import { useDebounce } from '../hooks/useDebounce';
import {
  BENCHMARK_PAIRINGS,
  RESEARCH_CLASS_CONFIG,
  RESEARCH_DISCLAIMER,
  resolveResearchClassKey,
} from '../utils/constants';
import type {
  AmbiguousCandidate,
  AnalysisResponse,
  ApplicabilityInfo,
  AutocompleteItem,
  ConstituentPrediction,
  EvidenceResponse,
  ManagementResponse,
} from '../types/analysis';

type ReportTab = 'overview' | 'shap' | 'molecules' | 'management' | 'evidence' | 'cyp450';

const ANALYSIS_STEPS = [
  'Resolving compound or whole-food provenance',
  'Extracting 18 RDKit MOE interaction features',
  'Running 3-class XGBoost model & SHAP TreeExplainer',
  'Preparing 3D conformer geometry',
];

function safeNum(val: unknown, fallback = 0): number {
  return typeof val === 'number' && Number.isFinite(val) ? val : fallback;
}

function ConfidenceRing({ confidence, colorHex }: { confidence: number; colorHex: string }) {
  const pct = Math.max(0, Math.min(100, Math.round(safeNum(confidence) * 100)));
  const r = 28;
  const c = 2 * Math.PI * r;
  const offset = c - (pct / 100) * c;

  return (
    <div className="relative w-20 h-20 flex items-center justify-center flex-shrink-0">
      <svg className="w-20 h-20 -rotate-90" viewBox="0 0 72 72" aria-hidden="true">
        <circle cx="36" cy="36" r={r} fill="none" stroke="#e7e5e4" strokeWidth="6" />
        <circle
          cx="36"
          cy="36"
          r={r}
          fill="none"
          stroke={colorHex}
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={offset}
          className="transition-all duration-700"
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-display text-base font-bold text-zinc-900 tabular-nums leading-none">
          {pct}%
        </span>
        <span className="text-[10px] text-stone-500 mt-0.5">conf.</span>
      </div>
    </div>
  );
}

const APPLICABILITY_STYLE_MAP: Record<ApplicabilityInfo['status'], string> = {
  'Exact training-data compound match': 'bg-emerald-50 text-emerald-800 border-emerald-200',
  'Similar chemical feature range': 'bg-sky-50 text-sky-800 border-sky-200',
  'Outside observed training feature range': 'bg-amber-50 text-amber-900 border-amber-300',
  'Coverage unknown': 'bg-stone-100 text-stone-700 border-stone-300',
};

function ApplicabilityBadge({ applicability }: { applicability?: ApplicabilityInfo | null }) {
  if (!applicability?.status) return null;
  const cls =
    APPLICABILITY_STYLE_MAP[applicability.status] ||
    'bg-stone-100 text-stone-700 border-stone-300';
  return (
    <span
      className={`severity-pill ${cls}`}
      title={applicability.message}
    >
      {applicability.status}
    </span>
  );
}

function ConstituentRow({ item }: { item: ConstituentPrediction }) {
  const [expanded, setExpanded] = useState(false);
  const cKey = resolveResearchClassKey(item.predicted_class_id, item.predicted_class);
  const cfg = RESEARCH_CLASS_CONFIG[cKey];
  const p0 = safeNum(item.research_probabilities?.class_0_negative);
  const p1 = safeNum(item.research_probabilities?.class_1_positive);
  const p2 = safeNum(item.research_probabilities?.class_2_non_significant);
  const featureEntries = Object.entries(item.extracted_features || {});

  return (
    <div className="border border-stone-200 rounded-lg bg-white overflow-hidden">
      <div className="p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-display text-sm font-bold text-zinc-900">
              {item.constituent_name}
            </span>
            <span className={`severity-pill ${cfg.bgClass} ${cfg.textClass} ${cfg.borderClass}`}>
              {cfg.label}
            </span>
            <ApplicabilityBadge applicability={item.applicability} />
            <span className="font-mono text-xs text-stone-600">
              Conf {(safeNum(item.confidence) * 100).toFixed(1)}%
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-stone-500 mt-1">
            {item.compound_group && <span>Class: {item.compound_group}</span>}
            {item.mean_content && (
              <span>
                Content: {item.mean_content} {item.units || ''}
              </span>
            )}
            <span>Source: {item.data_source}</span>
            {item.source_id && <span className="font-mono">{item.source_id}</span>}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 flex-shrink-0">
          <div className="flex items-center gap-2 font-mono text-[11px]">
            <span className="px-2 py-0.5 rounded bg-rose-50 text-rose-800 border border-rose-200">
              Neg {(p0 * 100).toFixed(1)}%
            </span>
            <span className="px-2 py-0.5 rounded bg-teal-50 text-teal-800 border border-teal-200">
              Pos {(p1 * 100).toFixed(1)}%
            </span>
            <span className="px-2 py-0.5 rounded bg-stone-100 text-stone-700 border border-stone-200">
              Non-Sig {(p2 * 100).toFixed(1)}%
            </span>
          </div>

          <button
            type="button"
            onClick={() => setExpanded((prev) => !prev)}
            className="studio-btn-secondary text-xs py-1.5 px-2.5"
          >
            {expanded ? 'Hide SHAP & 18 Features' : 'SHAP & 18 Features'}
            {expanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>

      {expanded && (
        <div className="border-t border-stone-200 bg-stone-50/70 p-4 space-y-4">
          <p className="text-xs text-stone-600 leading-relaxed">{item.class_explanation}</p>
          {item.applicability?.message && (
            <p className="text-[11px] text-stone-600 bg-white border border-stone-200 rounded px-2.5 py-1.5 leading-relaxed">
              <strong className="text-zinc-800">Model Applicability:</strong> {item.applicability.message}
            </p>
          )}
          <p className="font-mono text-[11px] text-stone-500 break-all">SMILES: {item.smiles}</p>

          <div>
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-2">
              Top SHAP Contributions ({item.class_name})
            </h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2">
              {(item.top_contributing_features || []).map((attr) => (
                <div key={attr.feature} className="p-2 rounded bg-white border border-stone-200 text-xs">
                  <div className="font-mono font-semibold text-zinc-900 truncate" title={attr.feature}>
                    {attr.feature}
                  </div>
                  <div className="font-mono text-[11px] text-stone-500">
                    Val: {typeof attr.feature_value === 'number' ? attr.feature_value.toFixed(3) : '—'}
                  </div>
                  <div className={`font-mono font-bold ${attr.positive ? 'text-teal-800' : 'text-amber-700'}`}>
                    {attr.positive ? '+' : ''}
                    {safeNum(attr.impact).toFixed(4)}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-2">
              All 18 Extracted MOE Features
            </h4>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
              {featureEntries.map(([fname, fval]) => (
                <div key={fname} className="px-2.5 py-1.5 rounded bg-white border border-stone-200 text-[11px]">
                  <div className="font-mono text-stone-500 truncate" title={fname}>
                    {fname}
                  </div>
                  <div className="font-mono font-semibold text-zinc-900">{safeNum(fval).toFixed(3)}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ScreeningStudioPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [drug, setDrug] = useState(searchParams.get('drug') || '');
  const [food, setFood] = useState(searchParams.get('food') || '');
  const [doseLevel, setDoseLevel] = useState<'trace' | 'standard' | 'concentrated'>('standard');
  const [activeTab, setActiveTab] = useState<ReportTab>('overview');
  const [loading, setLoading] = useState(false);
  const [analysisStepIndex, setAnalysisStepIndex] = useState(0);
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ambiguousInfo, setAmbiguousInfo] = useState<{
    role: 'drug' | 'food';
    candidates: AmbiguousCandidate[];
  } | null>(null);
  const [showJsonModal, setShowJsonModal] = useState(false);
  const [showAllFeatures, setShowAllFeatures] = useState(false);
  const [showApplicabilityDetails, setShowApplicabilityDetails] = useState(false);
  const [showMissingConstituents, setShowMissingConstituents] = useState(false);
  const [evidenceData, setEvidenceData] = useState<EvidenceResponse | null>(null);
  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [managementData, setManagementData] = useState<ManagementResponse | null>(null);
  const [managementLoading, setManagementLoading] = useState(false);
  const [managementError, setManagementError] = useState<string | null>(null);
  const [pdfDownloading, setPdfDownloading] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);
  const requestSeqRef = useRef(0);

  const [drugSuggestions, setDrugSuggestions] = useState<AutocompleteItem[]>([]);
  const [foodSuggestions, setFoodSuggestions] = useState<AutocompleteItem[]>([]);
  const [showDrugDD, setShowDrugDD] = useState(false);
  const [showFoodDD, setShowFoodDD] = useState(false);

  const drugRef = useRef<HTMLDivElement>(null);
  const foodRef = useRef<HTMLDivElement>(null);

  const debouncedDrug = useDebounce(drug, 220);
  const debouncedFood = useDebounce(food, 220);

  useEffect(() => {
    if (debouncedDrug.length >= 1) {
      analysisService
        .getDrugAutocomplete(debouncedDrug)
        .then(setDrugSuggestions)
        .catch(() => setDrugSuggestions([]));
    } else {
      setDrugSuggestions([]);
    }
  }, [debouncedDrug]);

  useEffect(() => {
    if (debouncedFood.length >= 1) {
      analysisService
        .getFoodAutocomplete(debouncedFood)
        .then(setFoodSuggestions)
        .catch(() => setFoodSuggestions([]));
    } else {
      setFoodSuggestions([]);
    }
  }, [debouncedFood]);

  useEffect(() => {
    const handleClick = (e: MouseEvent) => {
      if (drugRef.current && !drugRef.current.contains(e.target as Node)) setShowDrugDD(false);
      if (foodRef.current && !foodRef.current.contains(e.target as Node)) setShowFoodDD(false);
    };
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  useEffect(() => {
    const qDrug = searchParams.get('drug');
    const qFood = searchParams.get('food');
    if (qDrug && qFood) {
      setDrug(qDrug);
      setFood(qFood);
      runAnalysis(qDrug, qFood, doseLevel);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const showToast = (msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg(null), 2400);
  };

  const loadEvidenceAndManagement = async (
    analysis: AnalysisResponse,
    seq: number
  ) => {
    setEvidenceLoading(true);
    setManagementLoading(true);
    setEvidenceError(null);
    setManagementError(null);

    let fetchedEvidence: EvidenceResponse | null = null;
    try {
      fetchedEvidence = await analysisService.getEvidence(
        analysis.drug,
        analysis.food,
        analysis.drug_provenance,
        analysis.food_provenance
      );
      if (requestSeqRef.current !== seq) return;
      setEvidenceData(fetchedEvidence);
    } catch (err: any) {
      if (requestSeqRef.current !== seq) return;
      setEvidenceError(
        err?.response?.data?.detail ||
          'Evidence APIs timed out or are temporarily unavailable.'
      );
    } finally {
      if (requestSeqRef.current === seq) {
        setEvidenceLoading(false);
      }
    }

    try {
      const mgmt = await analysisService.getManagementPlan(analysis, fetchedEvidence);
      if (requestSeqRef.current !== seq) return;
      setManagementData(mgmt);
    } catch (err: any) {
      if (requestSeqRef.current !== seq) return;
      setManagementError(
        err?.response?.data?.detail ||
          'Unable to prepare Interaction Management Assistant.'
      );
    } finally {
      if (requestSeqRef.current === seq) {
        setManagementLoading(false);
      }
    }
  };

  const runAnalysis = async (d: string, f: string, dose: string) => {
    if (!d.trim() || !f.trim()) return;
    const seq = ++requestSeqRef.current;
    setLoading(true);
    setError(null);
    setAmbiguousInfo(null);
    setResult(null);
    setEvidenceData(null);
    setManagementData(null);
    setEvidenceError(null);
    setManagementError(null);
    setAnalysisStepIndex(0);
    setShowDrugDD(false);
    setShowFoodDD(false);

    const interval = setInterval(() => {
      setAnalysisStepIndex((prev) => (prev < ANALYSIS_STEPS.length - 1 ? prev + 1 : prev));
    }, 280);

    try {
      const data = await analysisService.analyze(d.trim(), f.trim(), dose);
      clearInterval(interval);
      if (requestSeqRef.current !== seq) return;
      setResult(data);
      setActiveTab('overview');
      setLoading(false);
      setSearchParams({ drug: d.trim(), food: f.trim() }, { replace: true });
      loadEvidenceAndManagement(data, seq);
    } catch (err: any) {
      clearInterval(interval);
      setLoading(false);
      const detail = err?.response?.data?.detail;
      if (detail && typeof detail === 'object' && detail.code === 'AMBIGUOUS_COMPOUND') {
        setError(detail.message || 'Multiple matches found. Please select one below.');
        setAmbiguousInfo({
          role: detail.role === 'drug' ? 'drug' : 'food',
          candidates: Array.isArray(detail.candidates) ? detail.candidates : [],
        });
      } else if (typeof detail === 'string' && detail.trim()) {
        setError(detail);
      } else if (Array.isArray(detail) && detail.length > 0) {
        setError(detail.map((item: any) => item?.msg || JSON.stringify(item)).join('; '));
      } else if (err?.response?.status) {
        setError(`Backend request failed (HTTP ${err.response.status}).`);
      } else {
        setError('Unable to reach analytical backend. Verify FastAPI is running on port 8000.');
      }
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    runAnalysis(drug, food, doseLevel);
  };

  const handleSwap = () => {
    const prevDrug = drug;
    const prevFood = food;
    setDrug(prevFood);
    setFood(prevDrug);
    if (result && prevFood.trim() && prevDrug.trim()) {
      runAnalysis(prevFood, prevDrug, doseLevel);
    }
  };

  const isWholeFood = Boolean(
    result?.is_whole_food || result?.analysis_mode === 'whole_food_constituents'
  );
  const probs = result?.research_probabilities || result?.class_probabilities;
  const negProb = safeNum(probs?.class_0_negative);
  const posProb = safeNum(probs?.class_1_positive);
  const nonSigProb = safeNum(probs?.class_2_non_significant);
  const modelConfidence = safeNum(result?.confidence ?? result?.interaction?.confidence);

  const classKey =
    result && !isWholeFood
      ? resolveResearchClassKey(
          result.predicted_class_id,
          result.interaction?.severity || result.predicted_class
        )
      : 'class_2_non_significant';
  const classConfig = RESEARCH_CLASS_CONFIG[classKey];

  const handleCopyReport = () => {
    if (!result) return;
    const summaryLines = isWholeFood
      ? `FOOD x DRUG MOLECULAR INTELLIGENCE — WHOLE FOOD REPORT
Drug: ${result.drug} (${result.drug_provenance?.data_source || 'Catalog'})
Whole Food: ${result.food} (${result.constituent_count || 0} unique-SMILES constituents analyzed, ${result.food_provenance?.excluded_missing_smiles_count || 0} excluded for missing SMILES, ${result.food_provenance?.duplicate_smiles_removed_count || 0} duplicate structures skipped from ${result.food_provenance?.data_source || 'Phenol-Explorer 3.6'})
Aggregate Prediction: None (whole-food mixtures are evaluated per constituent only)
Model Applicability: ${result.applicability?.status || 'Coverage unknown'}
${(result.constituent_predictions || [])
  .map(
    (c) =>
      `- ${c.constituent_name}: ${c.class_name} (Conf ${(c.confidence * 100).toFixed(1)}% · ${c.applicability?.status || 'Coverage unknown'})`
  )
  .join('\n')}`
      : `FOOD x DRUG MOLECULAR INTELLIGENCE — RESEARCH REPORT
Drug: ${result.drug}
Food / Compound: ${result.food}
Predicted Class: ${result.class_name || classConfig.label} (${result.predicted_class})
Confidence: ${(modelConfidence * 100).toFixed(1)}%
Model Applicability: ${result.applicability?.status || 'Coverage unknown'}
Class Probabilities -> Class 0 (Negative): ${(negProb * 100).toFixed(1)}% | Class 1 (Positive): ${(posProb * 100).toFixed(1)}% | Class 2 (Non-Significant): ${(nonSigProb * 100).toFixed(1)}%
Explanation: ${result.class_explanation || result.description || ''}`;

    navigator.clipboard.writeText(`${summaryLines}\nDisclaimer: ${RESEARCH_DISCLAIMER}`);
    showToast('Summary copied to clipboard.');
  };

  const handleShare = () => {
    const url = `${window.location.origin}/?drug=${encodeURIComponent(drug)}&food=${encodeURIComponent(food)}`;
    navigator.clipboard.writeText(url);
    showToast('Shareable link copied.');
  };

  const handleReset = () => {
    requestSeqRef.current += 1;
    setDrug('');
    setFood('');
    setResult(null);
    setError(null);
    setAmbiguousInfo(null);
    setEvidenceData(null);
    setManagementData(null);
    setEvidenceError(null);
    setManagementError(null);
    setEvidenceLoading(false);
    setManagementLoading(false);
    setShowAllFeatures(false);
    setShowApplicabilityDetails(false);
    setShowMissingConstituents(false);
    setSearchParams({}, { replace: true });
  };

  const handleDownloadPdf = async () => {
    if (!result || pdfDownloading) return;
    setPdfDownloading(true);
    try {
      const fname = await analysisService.downloadPdfReport(
        result,
        evidenceData,
        managementData
      );
      showToast(`Downloaded ${fname}`);
    } catch {
      showToast('Failed to generate PDF report. Please verify backend status.');
    } finally {
      setPdfDownloading(false);
    }
  };

  const primaryEnzyme = result?.affected_enzymes?.length ? result.affected_enzymes[0] : 'CYP3A4';
  const extractedEntries = Object.entries(result?.extracted_features || {});
  const shapList = result?.shap_attributions || [];
  const topShap = result?.top_contributing_features?.length
    ? result.top_contributing_features
    : shapList.slice(0, 5);

  return (
    <AppShell>
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
        {/* Toast */}
        {toastMsg && (
          <div
            role="status"
            className="fixed bottom-5 right-5 z-50 bg-gray-900 text-white text-xs font-medium px-4 py-2.5 rounded-lg shadow-elevated flex items-center gap-2 animate-fade-in"
          >
            <Check className="w-4 h-4 text-teal-400" />
            {toastMsg}
          </div>
        )}

        {/* Top Header */}
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3 mb-6 print:hidden">
          <div>
            <h1 className="font-display text-2xl font-bold text-zinc-900 tracking-tight">
              Interaction Screening Studio
            </h1>
            <p className="text-sm text-stone-600 mt-0.5">
              Search 4,100+ drugs, 459 whole foods, or chemical constituents via DrugCentral, Phenol-Explorer, and PubChem.
            </p>
          </div>
          <Link to="/batch" className="studio-btn-secondary self-start sm:self-auto">
            <FileSpreadsheet className="w-3.5 h-3.5 text-teal-700" />
            Batch CSV Mode
          </Link>
        </div>

        {/* Query Dock */}
        <form onSubmit={handleSubmit} className="studio-panel p-4 sm:p-5 mb-6 print:hidden">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-3.5 items-end">
            {/* Drug */}
            <div ref={drugRef} className="lg:col-span-4 relative">
              <label htmlFor="studio-drug-input" className="block text-xs font-semibold text-zinc-700 mb-1.5">
                Pharmaceutical Drug (Name or SMILES)
              </label>
              <div className="relative">
                <input
                  id="studio-drug-input"
                  type="text"
                  value={drug}
                  onChange={(e) => {
                    setDrug(e.target.value);
                    setShowDrugDD(true);
                  }}
                  onFocus={() => setShowDrugDD(true)}
                  placeholder="e.g. Warfarin, Ibuprofen, or SMILES"
                  className="studio-input pr-9"
                  autoComplete="off"
                />
                <Search className="w-4 h-4 text-stone-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              </div>
              {showDrugDD && drugSuggestions.length > 0 && (
                <div className="absolute top-full left-0 right-0 mt-1 bg-white border border-stone-200 rounded-lg shadow-elevated z-50 max-h-60 scroll-contain">
                  {drugSuggestions.map((item) => (
                    <button
                      type="button"
                      key={`${item.kind}-${item.name}`}
                      onClick={() => {
                        setDrug(item.name);
                        setShowDrugDD(false);
                      }}
                      className="w-full text-left px-3.5 py-2 text-xs text-zinc-800 hover:bg-teal-50 transition-colors border-b border-stone-100 last:border-0 flex items-center justify-between gap-2"
                    >
                      <span className="font-medium capitalize truncate">{item.name}</span>
                      <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-stone-100 text-stone-600 flex-shrink-0">
                        Drug · {item.source}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Swap */}
            <div className="lg:col-span-1 flex justify-center">
              <button
                type="button"
                onClick={handleSwap}
                title="Swap Drug and Food"
                aria-label="Swap Drug and Food"
                className="studio-btn-secondary w-full lg:w-auto px-2.5 py-2.5"
              >
                <ArrowLeftRight className="w-4 h-4" />
              </button>
            </div>

            {/* Food or Constituent */}
            <div ref={foodRef} className="lg:col-span-3 relative">
              <label htmlFor="studio-food-input" className="block text-xs font-semibold text-zinc-700 mb-1.5">
                Whole Food, Constituent, or SMILES
              </label>
              <div className="relative">
                <input
                  id="studio-food-input"
                  type="text"
                  value={food}
                  onChange={(e) => {
                    setFood(e.target.value);
                    setShowFoodDD(true);
                  }}
                  onFocus={() => setShowFoodDD(true)}
                  placeholder="e.g. Grapefruit, Green Tea, Vitamin K"
                  className="studio-input pr-9"
                  autoComplete="off"
                />
                <Search className="w-4 h-4 text-stone-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              </div>
              {showFoodDD && foodSuggestions.length > 0 && (
                <div className="absolute top-full left-0 right-0 mt-1 bg-white border border-stone-200 rounded-lg shadow-elevated z-50 max-h-60 scroll-contain">
                  {foodSuggestions.map((item) => (
                    <button
                      type="button"
                      key={`${item.kind}-${item.name}`}
                      onClick={() => {
                        setFood(item.name);
                        setShowFoodDD(false);
                      }}
                      className="w-full text-left px-3.5 py-2 text-xs text-zinc-800 hover:bg-teal-50 transition-colors border-b border-stone-100 last:border-0 flex items-center justify-between gap-2"
                    >
                      <span className="font-medium truncate">{item.name}</span>
                      <span
                        className={`font-mono text-[10px] px-1.5 py-0.5 rounded border flex-shrink-0 ${
                          item.kind === 'whole_food'
                            ? 'bg-sky-50 text-sky-800 border-sky-200'
                            : 'bg-teal-50 text-teal-800 border-teal-200'
                        }`}
                      >
                        {item.kind === 'whole_food'
                          ? `Whole Food (${item.constituent_count ?? 0})`
                          : `Compound · ${item.source}`}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Informational Intake Level */}
            <div className="lg:col-span-2">
              <label
                htmlFor="studio-dose-select"
                className="block text-xs font-semibold text-zinc-700 mb-1.5"
                title="Informational only — the XGBoost research model uses chemical structure only."
              >
                Intake Note <span className="font-normal text-stone-400">(Info only)</span>
              </label>
              <select
                id="studio-dose-select"
                value={doseLevel}
                onChange={(e: any) => setDoseLevel(e.target.value)}
                title="Informational tag only — does not alter the XGBoost prediction."
                className="studio-input cursor-pointer"
              >
                <option value="trace">Trace (info only)</option>
                <option value="standard">Standard (info only)</option>
                <option value="concentrated">Concentrated (info only)</option>
              </select>
            </div>

            {/* Run button */}
            <div className="lg:col-span-2">
              <button
                id="run-analysis-btn"
                type="submit"
                disabled={loading || !drug.trim() || !food.trim()}
                className="studio-btn-primary w-full"
              >
                {loading ? 'Running...' : 'Run Check'}
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </form>

        {/* Error & Ambiguous Compound Selector */}
        {error && (
          <div role="alert" className="studio-panel p-4 mb-6 border-rose-200 bg-rose-50 space-y-3">
            <div className="flex items-start gap-3">
              <ShieldAlert className="w-5 h-5 text-rose-700 flex-shrink-0 mt-0.5" />
              <div>
                <p className="text-xs font-semibold text-rose-900">Unable to complete screening</p>
                <p className="text-xs text-rose-800 mt-0.5">{error}</p>
              </div>
            </div>

            {ambiguousInfo && ambiguousInfo.candidates.length > 0 && (
              <div className="pt-2 border-t border-rose-200/80">
                <p className="text-[11px] font-semibold text-rose-900 mb-2">
                  Select an exact {ambiguousInfo.role === 'drug' ? 'drug' : 'whole food or compound'}:
                </p>
                <div className="flex flex-wrap gap-2">
                  {ambiguousInfo.candidates.map((cand, idx) => (
                    <button
                      type="button"
                      key={`${cand.name}-${idx}`}
                      onClick={() => {
                        if (ambiguousInfo.role === 'drug') {
                          setDrug(cand.name);
                          runAnalysis(cand.name, food, doseLevel);
                        } else {
                          setFood(cand.name);
                          runAnalysis(drug, cand.name, doseLevel);
                        }
                      }}
                      className="px-3 py-1.5 rounded-lg bg-white border border-rose-200 hover:border-teal-600 text-xs text-zinc-900 flex items-center gap-2 transition-colors"
                    >
                      <span className="font-semibold">{cand.name}</span>
                      <span className="font-mono text-[10px] text-stone-500">
                        {cand.kind === 'whole_food'
                          ? `Whole Food (${cand.constituent_count ?? 0})`
                          : cand.kind === 'drug'
                          ? 'Drug'
                          : 'Compound'}{' '}
                        · {cand.source}
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Loading */}
        {loading && (
          <div className="studio-panel p-8 mb-6 text-center">
            <p className="text-xs font-semibold uppercase tracking-wider text-teal-700 mb-1">
              Evaluating Pairwise Interaction
            </p>
            <h2 className="font-display text-base font-bold text-zinc-900 mb-4">
              {ANALYSIS_STEPS[analysisStepIndex]}
            </h2>
            <div className="max-w-md mx-auto h-2 bg-stone-100 rounded-full overflow-hidden mb-4">
              <div
                className="h-full bg-teal-700 rounded-full transition-all duration-300"
                style={{ width: `${((analysisStepIndex + 1) / ANALYSIS_STEPS.length) * 100}%` }}
              />
            </div>
            <div className="flex flex-wrap justify-center gap-2">
              {ANALYSIS_STEPS.map((s, idx) => (
                <span
                  key={s}
                  className={`text-[11px] px-2.5 py-0.5 rounded-full border ${
                    idx <= analysisStepIndex
                      ? 'bg-teal-50 border-teal-200 text-teal-800 font-medium'
                      : 'bg-stone-50 border-stone-200 text-stone-400'
                  }`}
                >
                  {s}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Empty State: Curated Reference Cases */}
        {!result && !loading && (
          <div className="space-y-6">
            <div>
              <div className="flex items-center justify-between mb-3">
                <h2 className="font-display text-base font-bold text-zinc-900">
                  Reference Screening Pairs
                </h2>
                <Link to="/explorer" className="text-xs font-semibold text-teal-700 hover:underline flex items-center gap-1">
                  Browse full directory
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {BENCHMARK_PAIRINGS.map((pair, idx) => (
                  <button
                    type="button"
                    key={idx}
                    onClick={() => {
                      setDrug(pair.drug);
                      setFood(pair.food);
                      runAnalysis(pair.drug, pair.food, doseLevel);
                    }}
                    className="studio-panel p-5 text-left hover:border-teal-600/50 hover:shadow-elevated transition-all group"
                  >
                    <div className="flex items-center justify-between gap-2 mb-2.5">
                      <span
                        className={`severity-pill ${
                          pair.pathway === 'Whole Food'
                            ? 'bg-sky-50 text-sky-800 border-sky-200'
                            : 'bg-stone-100 text-stone-700 border-stone-200'
                        }`}
                      >
                        {pair.pathway}
                      </span>
                      <span className="font-mono text-[11px] text-stone-500">XGBoost + SHAP</span>
                    </div>

                    <h3 className="font-display text-base font-bold text-zinc-900 group-hover:text-teal-700 transition-colors mb-1.5">
                      {pair.drug} <span className="text-stone-400 font-normal">×</span> {pair.food}
                    </h3>

                    <p className="text-xs text-stone-600 leading-relaxed line-clamp-2 mb-3">
                      {pair.note}
                    </p>

                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700">
                      Run screening
                      <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                    </span>
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
              <div className="studio-panel p-4 bg-stone-50/60 flex items-start gap-3">
                <Atom className="w-5 h-5 text-teal-700 flex-shrink-0 mt-0.5" />
                <div>
                  <h3 className="text-xs font-bold text-zinc-900">4,100 Drugs + PubChem</h3>
                  <p className="text-xs text-stone-600 mt-0.5">
                    DrugCentral chemical catalog with live PubChem PUG REST resolution and provenance.
                  </p>
                </div>
              </div>
              <div className="studio-panel p-4 bg-stone-50/60 flex items-start gap-3">
                <Layers className="w-5 h-5 text-teal-700 flex-shrink-0 mt-0.5" />
                <div>
                  <h3 className="text-xs font-bold text-zinc-900">Per-Constituent Whole Foods</h3>
                  <p className="text-xs text-stone-600 mt-0.5">
                    Phenol-Explorer 3.6 maps 459 whole foods to individual constituent SMILES without fake aggregation.
                  </p>
                </div>
              </div>
              <div className="studio-panel p-4 bg-stone-50/60 flex items-start gap-3">
                <SlidersHorizontal className="w-5 h-5 text-teal-700 flex-shrink-0 mt-0.5" />
                <div>
                  <h3 className="text-xs font-bold text-zinc-900">18 MOE + XGBoost + SHAP</h3>
                  <p className="text-xs text-stone-600 mt-0.5">
                    Verified 18-feature RDKit extraction, 3-class XGBoost model, and TreeExplainer attributions.
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Active Result Workspace */}
        {result && !loading && (
          <div className="space-y-5 animate-fade-in">
            {/* Summary Verdict Card */}
            <div className="studio-panel p-5 sm:p-6">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-5">
                <div className="flex items-start gap-4">
                  {isWholeFood ? (
                    <div className="w-20 h-20 rounded-full bg-sky-50 border-4 border-sky-200 flex flex-col items-center justify-center flex-shrink-0">
                      <span className="font-display text-lg font-bold text-sky-900 tabular-nums leading-none">
                        {result.constituent_count || 0}
                      </span>
                      <span className="text-[10px] text-sky-700 mt-0.5">compounds</span>
                    </div>
                  ) : (
                    <ConfidenceRing confidence={modelConfidence} colorHex={classConfig.ringHex} />
                  )}

                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1.5">
                      {isWholeFood ? (
                        <span className="severity-pill bg-sky-50 text-sky-800 border-sky-200">
                          <Layers className="w-3 h-3" />
                          Whole Food — Individual Constituent Predictions Only
                        </span>
                      ) : (
                        <>
                          <span
                            className={`severity-pill ${classConfig.bgClass} ${classConfig.textClass} ${classConfig.borderClass}`}
                          >
                            {classKey === 'class_0_negative' && <ShieldAlert className="w-3 h-3" />}
                            {classKey === 'class_1_positive' && <CheckCircle2 className="w-3 h-3" />}
                            {classKey === 'class_2_non_significant' && <Info className="w-3 h-3" />}
                            {classConfig.label}
                          </span>
                          <span className="font-mono text-xs text-stone-500">
                            Model Confidence {(modelConfidence * 100).toFixed(1)}%
                          </span>
                        </>
                      )}
                      <span className="text-xs text-stone-400">·</span>
                      <ApplicabilityBadge applicability={result.applicability} />
                      <span className="text-xs text-stone-400">·</span>
                      <span className="text-xs text-stone-600 capitalize">
                        {result.drug} × {result.food}
                      </span>
                    </div>

                    <h2 className="font-display text-xl sm:text-2xl font-bold text-zinc-900">
                      {result.class_name || classConfig.label}
                    </h2>

                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-stone-500 mt-1">
                      <span>
                        Drug source: <strong className="text-stone-700">{result.drug_provenance?.data_source || 'Catalog'}</strong>
                        {result.drug_provenance?.source_id ? ` (${result.drug_provenance.source_id})` : ''}
                      </span>
                      <span>·</span>
                      <span>
                        {isWholeFood ? 'Food source' : 'Compound source'}:{' '}
                        <strong className="text-stone-700">{result.food_provenance?.data_source || 'Catalog'}</strong>
                        {result.food_provenance?.source_id ? ` (${result.food_provenance.source_id})` : ''}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Action buttons */}
                <div className="flex flex-wrap items-center gap-2 print:hidden">
                  <button
                    type="button"
                    onClick={handleDownloadPdf}
                    disabled={pdfDownloading}
                    className="studio-btn-primary py-2 px-3 text-xs"
                  >
                    {pdfDownloading ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <FileDown className="w-3.5 h-3.5" />
                    )}
                    {pdfDownloading ? 'Generating PDF...' : 'Download PDF Report'}
                  </button>
                  <button type="button" onClick={handleCopyReport} className="studio-btn-secondary">
                    <Copy className="w-3.5 h-3.5" />
                    Copy
                  </button>
                  <button type="button" onClick={() => setShowJsonModal(true)} className="studio-btn-secondary">
                    <FileJson className="w-3.5 h-3.5" />
                    JSON
                  </button>
                  <button type="button" onClick={handleShare} className="studio-btn-secondary">
                    <Share2 className="w-3.5 h-3.5" />
                    Share
                  </button>
                  <button type="button" onClick={() => window.print()} className="studio-btn-secondary">
                    <Printer className="w-3.5 h-3.5" />
                    Print
                  </button>
                  <button
                    type="button"
                    onClick={handleReset}
                    className="studio-btn-secondary text-stone-500 hover:text-rose-700 hover:border-rose-200"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    New
                  </button>
                </div>
              </div>

              {/* Research Disclaimer Banner */}
              <div className="mt-4 p-3 rounded-lg bg-amber-50/70 border border-amber-200 flex items-start gap-2.5">
                <AlertTriangle className="w-4 h-4 text-amber-700 flex-shrink-0 mt-0.5" />
                <p className="text-xs text-amber-950 leading-relaxed">{RESEARCH_DISCLAIMER}</p>
              </div>

              {/* Compact Model Applicability & Coverage Panel */}
              {result.applicability && (
                <div
                  className={`mt-3 rounded-lg border ${
                    result.applicability.status === 'Outside observed training feature range' ||
                    result.applicability.status === 'Coverage unknown'
                      ? 'bg-amber-50/50 border-amber-300'
                      : 'bg-stone-50/70 border-stone-200'
                  }`}
                >
                  <div className="px-3 py-2 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="font-semibold text-zinc-800">Model Coverage:</span>
                      <ApplicabilityBadge applicability={result.applicability} />
                      {(result.applicability.status === 'Outside observed training feature range' ||
                        result.applicability.status === 'Coverage unknown') && (
                        <span className="text-amber-900 font-medium">
                          Benchmark evaluation metrics do not guarantee accuracy for compounds outside training coverage.
                        </span>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => setShowApplicabilityDetails((prev) => !prev)}
                      className="text-xs font-semibold text-teal-700 hover:underline inline-flex items-center gap-1"
                    >
                      {showApplicabilityDetails ? 'Hide coverage details' : 'Coverage details'}
                      {showApplicabilityDetails ? (
                        <ChevronUp className="w-3.5 h-3.5" />
                      ) : (
                        <ChevronDown className="w-3.5 h-3.5" />
                      )}
                    </button>
                  </div>

                  {showApplicabilityDetails && (
                    <div className="px-3 pb-3 pt-2 border-t border-stone-200/80 text-xs text-stone-700 space-y-2">
                      <p className="leading-relaxed">{result.applicability.message}</p>
                      <div className="flex flex-wrap gap-3 font-mono text-[11px] text-stone-600">
                        <span>
                          Drug 13-feature profile in 00_training.csv:{' '}
                          <strong>{result.applicability.drug_profile_in_training ? 'Yes' : 'No'}</strong>
                        </span>
                        {!isWholeFood && (
                          <span>
                            Exact 18-feature pair hash match:{' '}
                            <strong>{result.applicability.exact_18_feature_pair_match ? 'Yes' : 'No'}</strong>
                          </span>
                        )}
                      </div>
                      {result.applicability.out_of_minmax_features &&
                        result.applicability.out_of_minmax_features.length > 0 && (
                          <div className="text-[11px] text-amber-950 bg-white/80 border border-amber-200 rounded p-2">
                            <strong>Out-of-[min, max] features:</strong>{' '}
                            {result.applicability.out_of_minmax_features
                              .map(
                                (f) =>
                                  `${f.feature}=${f.value} (train [${f.train_min}, ${f.train_max}])`
                              )
                              .join(', ')}
                          </div>
                        )}
                      {result.applicability.out_of_p99_features &&
                        result.applicability.out_of_p99_features.length > 0 && (
                          <div className="text-[11px] text-stone-700 bg-white/80 border border-stone-200 rounded p-2">
                            <strong>Extreme tail (&lt;1st or &gt;99th percentile):</strong>{' '}
                            {result.applicability.out_of_p99_features
                              .map(
                                (f) =>
                                  `${f.feature}=${f.value} (p01–p99 [${f.train_p01}, ${f.train_p99}])`
                              )
                              .join(', ')}
                          </div>
                        )}
                    </div>
                  )}
                </div>
              )}

              {/* Workspace Report Tabs */}
              <div className="flex flex-wrap items-center gap-1 mt-5 pt-4 border-t border-stone-200 print:hidden">
                {(isWholeFood
                  ? ([
                      { id: 'overview', label: `Constituent Predictions (${result.constituent_count || 0})` },
                      { id: 'management', label: 'Interaction Management' },
                      {
                        id: 'evidence',
                        label: evidenceData
                          ? `Evidence Explorer (${evidenceData.total_results})`
                          : 'Evidence Explorer',
                      },
                      { id: 'molecules', label: 'Drug 3D Structure & Descriptors' },
                      { id: 'cyp450', label: 'CYP450 Reference' },
                    ] as const)
                  : ([
                      { id: 'overview', label: 'Model Overview & Features' },
                      { id: 'shap', label: 'SHAP Explainability' },
                      { id: 'management', label: 'Interaction Management' },
                      {
                        id: 'evidence',
                        label: evidenceData
                          ? `Evidence Explorer (${evidenceData.total_results})`
                          : 'Evidence Explorer',
                      },
                      { id: 'molecules', label: '3D Conformers & Descriptors' },
                      { id: 'cyp450', label: 'CYP450 Reference' },
                    ] as const)
                ).map((tab) => (
                  <button
                    type="button"
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`px-3.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
                      activeTab === tab.id
                        ? 'bg-gray-900 text-white'
                        : 'text-stone-600 hover:text-zinc-900 hover:bg-stone-100'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>

            {/* TAB 1 (WHOLE FOOD): INDIVIDUAL CONSTITUENT PREDICTIONS */}
            {activeTab === 'overview' && isWholeFood && (
              <div className="space-y-4">
                <div className="studio-panel p-5 bg-sky-50/50 border-sky-200 space-y-2.5">
                  <h3 className="font-display text-sm font-bold text-zinc-900">
                    No Overall Food-Level Prediction (Per-Constituent Screening)
                  </h3>
                  <p className="text-xs text-stone-700 leading-relaxed">
                    {result.class_explanation}
                  </p>
                  {result.food_provenance && (
                    <div className="pt-2 border-t border-sky-200/80 text-xs text-stone-700 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 font-mono text-[11px]">
                        <span>
                          Total reported:{' '}
                          <strong>{result.food_provenance.total_reported_constituents ?? result.constituent_count ?? 0}</strong>
                        </span>
                        <span>
                          Analyzed (unique SMILES):{' '}
                          <strong>{result.food_provenance.constituent_count ?? result.constituent_count ?? 0}</strong>
                        </span>
                        <span>
                          Excluded (missing SMILES):{' '}
                          <strong>{result.food_provenance.excluded_missing_smiles_count ?? 0}</strong>
                        </span>
                        <span>
                          Duplicates skipped:{' '}
                          <strong>{result.food_provenance.duplicate_smiles_removed_count ?? 0}</strong>
                        </span>
                      </div>
                      {result.food_provenance.source_limitations && (
                        <p className="text-[11px] text-stone-600 leading-relaxed">
                          <strong>Data Scope:</strong> {result.food_provenance.source_limitations}
                        </p>
                      )}
                      {(result.food_provenance.excluded_missing_smiles_count ?? 0) > 0 &&
                        result.food_provenance.excluded_missing_smiles_names && (
                          <div>
                            <button
                              type="button"
                              onClick={() => setShowMissingConstituents((prev) => !prev)}
                              className="text-[11px] font-semibold text-teal-700 hover:underline inline-flex items-center gap-1"
                            >
                              {showMissingConstituents
                                ? 'Hide excluded missing-SMILES constituents'
                                : `Show ${result.food_provenance.excluded_missing_smiles_count} excluded constituent names`}
                              {showMissingConstituents ? (
                                <ChevronUp className="w-3 h-3" />
                              ) : (
                                <ChevronDown className="w-3 h-3" />
                              )}
                            </button>
                            {showMissingConstituents && (
                              <p className="mt-1 text-[11px] text-stone-600 bg-white/80 border border-stone-200 rounded p-2">
                                {result.food_provenance.excluded_missing_smiles_names.join(', ')}
                              </p>
                            )}
                          </div>
                        )}
                    </div>
                  )}
                </div>

                <div className="space-y-3">
                  {(result.constituent_predictions || []).map((item, idx) => (
                    <ConstituentRow key={`${item.constituent_name}-${idx}`} item={item} />
                  ))}
                </div>
              </div>
            )}

            {/* TAB 1 (SINGLE COMPOUND): MODEL OVERVIEW & 18 EXTRACTED FEATURES */}
            {activeTab === 'overview' && !isWholeFood && (
              <div className="space-y-5">
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                  <div className="lg:col-span-7 studio-panel p-5 sm:p-6 space-y-4">
                    <div>
                      <h3 className="font-display text-sm font-bold text-zinc-900 mb-1.5">
                        Research Classification Explanation
                      </h3>
                      <p className="text-sm text-stone-700 leading-relaxed">
                        {result.class_explanation ||
                          result.description ||
                          'Classification generated by the 3-class XGBoost model from 18 RDKit MOE descriptors.'}
                      </p>
                    </div>

                    {topShap.length > 0 && (
                      <div className="pt-4 border-t border-stone-200">
                        <h4 className="text-xs font-semibold uppercase tracking-wider text-stone-500 mb-2.5">
                          Top Contributing Features (SHAP)
                        </h4>
                        <div className="space-y-2">
                          {topShap.map((item) => (
                            <div
                              key={item.feature}
                              className="flex items-center justify-between gap-3 text-xs px-3 py-2 rounded-md bg-stone-50 border border-stone-200"
                            >
                              <div className="min-w-0">
                                <span className="font-mono font-semibold text-zinc-900">
                                  {item.feature}
                                </span>
                                {typeof item.feature_value === 'number' && (
                                  <span className="ml-2 font-mono text-stone-500">
                                    = {item.feature_value.toFixed(3)}
                                  </span>
                                )}
                              </div>
                              <span
                                className={`font-mono font-semibold tabular-nums flex-shrink-0 ${
                                  item.positive ? 'text-teal-800' : 'text-amber-700'
                                }`}
                              >
                                {item.positive ? '+' : ''}
                                {safeNum(item.impact).toFixed(4)}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* 3-Class Probability Distribution */}
                  <div className="lg:col-span-5 studio-panel p-5 sm:p-6">
                    <h3 className="font-display text-sm font-bold text-zinc-900 mb-1">
                      3-Class Probability Distribution
                    </h3>
                    <p className="text-xs text-stone-500 mb-4">
                      Direct XGBoost softmax probabilities (independent of intake note).
                    </p>

                    <div className="space-y-3.5">
                      {[
                        {
                          label: 'Class 0: Negative (Research Label)',
                          value: negProb,
                          bar: 'bg-rose-600',
                        },
                        {
                          label: 'Class 1: Positive (Research Label)',
                          value: posProb,
                          bar: 'bg-teal-700',
                        },
                        {
                          label: 'Class 2: Non-Significant (Research Label)',
                          value: nonSigProb,
                          bar: 'bg-stone-500',
                        },
                      ].map((row) => {
                        const pct = Math.max(0, Math.min(100, row.value * 100));
                        return (
                          <div key={row.label}>
                            <div className="flex justify-between text-xs mb-1">
                              <span className="text-stone-700 font-medium">{row.label}</span>
                              <span className="font-mono font-semibold text-zinc-900 tabular-nums">
                                {pct.toFixed(1)}%
                              </span>
                            </div>
                            <div className="h-2.5 bg-stone-100 rounded-full overflow-hidden">
                              <div
                                className={`h-full rounded-full ${row.bar} transition-all duration-700`}
                                style={{ width: `${pct}%` }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>

                {/* Expandable 18 Extracted RDKit MOE Features */}
                {extractedEntries.length > 0 && (
                  <div className="studio-panel overflow-hidden">
                    <button
                      type="button"
                      onClick={() => setShowAllFeatures((prev) => !prev)}
                      className="w-full px-5 py-4 flex items-center justify-between gap-3 text-left bg-stone-50/70 hover:bg-stone-100/70 transition-colors"
                      aria-expanded={showAllFeatures}
                    >
                      <div>
                        <h3 className="font-display text-sm font-bold text-zinc-900">
                          18 Extracted RDKit MOE Interaction Features
                        </h3>
                        <p className="text-xs text-stone-500 mt-0.5">
                          Exact chemical descriptor values computed by the backend and passed to XGBoost.
                        </p>
                      </div>
                      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 flex-shrink-0">
                        {showAllFeatures ? 'Hide features' : 'Show all 18'}
                        {showAllFeatures ? (
                          <ChevronUp className="w-4 h-4" />
                        ) : (
                          <ChevronDown className="w-4 h-4" />
                        )}
                      </span>
                    </button>

                    {showAllFeatures && (
                      <div className="p-5 border-t border-stone-200 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                        {extractedEntries.map(([fname, fval], idx) => (
                          <div
                            key={fname}
                            className="flex items-center justify-between gap-2 px-3 py-2 rounded-md bg-stone-50 border border-stone-200 text-xs"
                          >
                            <span className="font-mono text-zinc-700 truncate" title={fname}>
                              <span className="text-stone-400 mr-1.5">{idx + 1}.</span>
                              {fname}
                            </span>
                            <span className="font-mono font-semibold text-zinc-900 tabular-nums flex-shrink-0">
                              {safeNum(fval).toFixed(3)}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* TAB 2: SHAP EXPLAINABILITY (SINGLE COMPOUND) */}
            {activeTab === 'shap' && !isWholeFood && (
              <div className="space-y-5">
                <div className="studio-panel p-5 sm:p-6">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <h3 className="font-display text-sm font-bold text-zinc-900">
                      SHAP Feature Contributions (TreeExplainer)
                    </h3>
                    <span className="font-mono text-xs text-stone-500">
                      Explained class: {result.class_name || result.predicted_class}
                    </span>
                  </div>
                  <p className="text-xs text-stone-600 mb-4 max-w-3xl leading-relaxed">
                    SHAP values explain how each chemical feature contributed to the XGBoost model&apos;s
                    mathematical prediction for{' '}
                    <span className="font-semibold text-zinc-800">{result.class_name}</span>. SHAP
                    values are model explanations, not proof of a biological mechanism or clinical cause.
                  </p>

                  {topShap.length > 0 && (
                    <div className="mb-5 p-3.5 rounded-lg bg-stone-50 border border-stone-200">
                      <h4 className="text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-2">
                        Top {topShap.length} Contributing Features
                      </h4>
                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2">
                        {topShap.map((item) => (
                          <div
                            key={item.feature}
                            className="p-2.5 rounded bg-white border border-stone-200 text-xs"
                          >
                            <div className="font-mono font-semibold text-zinc-900 truncate" title={item.feature}>
                              {item.feature}
                            </div>
                            <div className="font-mono text-[11px] text-stone-500 mt-0.5">
                              Val: {typeof item.feature_value === 'number' ? item.feature_value.toFixed(3) : '—'}
                            </div>
                            <div
                              className={`font-mono font-bold mt-1 ${
                                item.positive ? 'text-teal-800' : 'text-amber-700'
                              }`}
                            >
                              {item.positive ? '+' : ''}
                              {safeNum(item.impact).toFixed(4)}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="space-y-2.5">
                    {shapList.map((attr) => {
                      const impactVal = safeNum(attr.impact);
                      const maxImpact = Math.max(
                        ...shapList.map((a) => Math.abs(safeNum(a.impact))),
                        0.0001
                      );
                      const normalizedWidth = (Math.abs(impactVal) / maxImpact) * 100;

                      return (
                        <div key={attr.feature} className="flex items-center gap-3 text-xs">
                          <div className="w-40 sm:w-52 text-right flex-shrink-0">
                            <div
                              className="font-mono font-medium text-zinc-800 truncate"
                              title={attr.description || attr.feature}
                            >
                              {attr.feature}
                            </div>
                            <div className="font-mono text-[10px] text-stone-500">
                              val:{' '}
                              {typeof attr.feature_value === 'number'
                                ? attr.feature_value.toFixed(3)
                                : '—'}
                            </div>
                          </div>

                          <div className="flex-1 h-6 bg-stone-100 rounded relative flex items-center overflow-hidden border border-stone-200">
                            <div className="absolute left-1/2 top-0 bottom-0 w-px bg-stone-300 z-10" />
                            {impactVal >= 0 ? (
                              <div
                                className="h-3.5 bg-teal-700 rounded-r-sm ml-[50%] transition-all duration-500"
                                style={{ width: `${normalizedWidth / 2}%` }}
                              />
                            ) : (
                              <div
                                className="h-3.5 bg-amber-600 rounded-l-sm transition-all duration-500"
                                style={{
                                  width: `${normalizedWidth / 2}%`,
                                  marginLeft: `${50 - normalizedWidth / 2}%`,
                                }}
                              />
                            )}
                          </div>

                          <div className="w-20 text-right font-mono font-semibold tabular-nums flex-shrink-0">
                            <span className={impactVal >= 0 ? 'text-teal-800' : 'text-amber-700'}>
                              {impactVal >= 0 ? '+' : ''}
                              {impactVal.toFixed(4)}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  <div className="mt-5 pt-3 border-t border-stone-200 flex flex-wrap items-center justify-between gap-2 text-xs text-stone-600">
                    <span className="flex items-center gap-2">
                      <span className="w-3 h-2.5 rounded-sm bg-amber-600 inline-block" />
                      Negative SHAP: pushes model output away from {result.class_name}
                    </span>
                    <span className="flex items-center gap-2">
                      <span className="w-3 h-2.5 rounded-sm bg-teal-700 inline-block" />
                      Positive SHAP: pushes model output towards {result.class_name}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {/* TAB 3: 3D CONFORMERS & DESCRIPTORS */}
            {activeTab === 'molecules' && (
              <div className="studio-panel p-5 sm:p-6 space-y-4">
                {isWholeFood && (
                  <div className="p-3 rounded-lg bg-sky-50 border border-sky-200 text-xs text-sky-900">
                    <strong>{result.food}</strong> is a whole food containing {result.constituent_count} individual chemical constituents (not a single 3D molecule). Showing the drug structure and constituent summary.
                  </div>
                )}
                <MolecularComparisonPanel
                  drugName={result.drug}
                  foodName={
                    isWholeFood && result.constituent_predictions?.length
                      ? result.constituent_predictions[0].constituent_name
                      : result.food
                  }
                  interactionDetected={result.predicted_class_id === 0}
                  severityLabel={result.class_name || classConfig.label}
                  outcomeLabel={result.predicted_outcome}
                  drugSdf={result.drug_sdf}
                  foodSdf={result.food_sdf}
                  drugSmiles={result.drug_smiles}
                  foodSmiles={
                    isWholeFood && result.constituent_predictions?.length
                      ? result.constituent_predictions[0].smiles
                      : result.food_smiles
                  }
                  affectedEnzymes={result.affected_enzymes}
                  mechanismDescription={result.class_explanation || result.description}
                  drugTelemetry={result.telemetry?.drug}
                  foodTelemetry={result.telemetry?.food ?? undefined}
                />
              </div>
            )}

            {/* TAB: INTERACTION MANAGEMENT ASSISTANT */}
            {activeTab === 'management' && (
              <InteractionManagementPanel
                management={managementData}
                loading={managementLoading}
                error={managementError}
                onRetry={() => loadEvidenceAndManagement(result, requestSeqRef.current)}
              />
            )}

            {/* TAB: EVIDENCE & RESEARCH EXPLORER */}
            {activeTab === 'evidence' && (
              <EvidenceExplorerPanel
                evidence={evidenceData}
                loading={evidenceLoading}
                error={evidenceError}
                onRetry={() => loadEvidenceAndManagement(result, requestSeqRef.current)}
              />
            )}

            {/* TAB 4: CYP450 REFERENCE */}
            {activeTab === 'cyp450' && (
              <div className="space-y-5">
                <div className="studio-panel p-4 bg-stone-50 flex items-start gap-2.5">
                  <Info className="w-4 h-4 text-stone-500 flex-shrink-0 mt-0.5" />
                  <p className="text-xs text-stone-600 leading-relaxed">
                    Reference CYP450 literature annotations below are informational only and are{' '}
                    <span className="font-semibold text-zinc-800">not</span> used as inputs by the
                    18-feature XGBoost research model.
                  </p>
                </div>

                <div className="studio-panel overflow-hidden">
                  <div className="px-5 py-3.5 border-b border-stone-200 bg-stone-50 flex items-center justify-between">
                    <h3 className="font-display text-sm font-bold text-zinc-900">
                      Cytochrome P450 (CYP450) 7-Isoform Reference Matrix
                    </h3>
                    {result.affected_enzymes && result.affected_enzymes.length > 0 && (
                      <span className="font-mono text-xs px-2 py-0.5 rounded bg-white border border-stone-200 text-zinc-800">
                        Matched: {primaryEnzyme}
                      </span>
                    )}
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse text-xs">
                      <thead>
                        <tr className="border-b border-stone-200 bg-stone-50/50 text-stone-600 font-semibold">
                          <th className="py-2.5 px-4">Isoform</th>
                          <th className="py-2.5 px-4">Drug Substrate</th>
                          <th className="py-2.5 px-4">Food Inhibitor</th>
                          <th className="py-2.5 px-4">Food Inducer</th>
                          <th className="py-2.5 px-4">Conflict</th>
                          <th className="py-2.5 px-4">Relevance</th>
                          <th className="py-2.5 px-4 min-w-[220px]">Mechanism Note</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-stone-200">
                        {['CYP1A2', 'CYP2C9', 'CYP2C19', 'CYP2D6', 'CYP3A4', 'CYP2E1', 'CYP2B6'].map(
                          (enzymeKey) => {
                            const enzymeData = (result.cyp_pathways as any)[enzymeKey] || {
                              drug_substrate: false,
                              food_inhibitor: false,
                              food_inducer: false,
                              clash: false,
                              relevance: 'Low',
                            };
                            return (
                              <tr
                                key={enzymeKey}
                                className={enzymeData.clash ? 'bg-rose-50/50' : 'hover:bg-stone-50/70'}
                              >
                                <td className="py-3 px-4 font-mono font-bold text-zinc-900">{enzymeKey}</td>
                                <td className="py-3 px-4">
                                  <span className={enzymeData.drug_substrate ? 'font-semibold text-sky-800' : 'text-stone-400'}>
                                    {enzymeData.drug_substrate ? 'Yes' : 'No'}
                                  </span>
                                </td>
                                <td className="py-3 px-4">
                                  <span className={enzymeData.food_inhibitor ? 'font-semibold text-rose-700' : 'text-stone-400'}>
                                    {enzymeData.food_inhibitor ? 'Yes' : 'No'}
                                  </span>
                                </td>
                                <td className="py-3 px-4">
                                  <span className={enzymeData.food_inducer ? 'font-semibold text-amber-700' : 'text-stone-400'}>
                                    {enzymeData.food_inducer ? 'Yes' : 'No'}
                                  </span>
                                </td>
                                <td className="py-3 px-4">
                                  {enzymeData.clash ? (
                                    <span className="severity-pill bg-rose-50 text-rose-800 border-rose-200">
                                      Clash
                                    </span>
                                  ) : (
                                    <span className="text-stone-500">Clear</span>
                                  )}
                                </td>
                                <td className="py-3 px-4">
                                  <span
                                    className={`severity-pill ${
                                      enzymeData.relevance === 'High'
                                        ? 'bg-rose-50 text-rose-800 border-rose-200'
                                        : enzymeData.relevance === 'Medium'
                                        ? 'bg-amber-50 text-amber-800 border-amber-200'
                                        : 'bg-stone-100 text-stone-600 border-stone-200'
                                    }`}
                                  >
                                    {enzymeData.relevance || 'Low'}
                                  </span>
                                </td>
                                <td className="py-3 px-4 text-stone-600 leading-relaxed">
                                  {enzymeData.clinical_mechanism || '—'}
                                </td>
                              </tr>
                            );
                          }
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* Footer Disclaimer */}
            <div className="studio-panel p-4 bg-stone-50 flex items-start gap-2.5">
              <Info className="w-4 h-4 text-stone-500 flex-shrink-0 mt-0.5" />
              <p className="text-xs text-stone-600 leading-relaxed">{RESEARCH_DISCLAIMER}</p>
            </div>
          </div>
        )}

        <JsonViewerModal
          isOpen={showJsonModal}
          onClose={() => setShowJsonModal(false)}
          data={result}
          title={`MedPair Payload · ${result?.drug} × ${result?.food}`}
        />
      </div>
    </AppShell>
  );
}
