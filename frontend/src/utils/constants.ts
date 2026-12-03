import type { BenchmarkPairing, ResearchClassKey } from '../types/analysis';

const envApiUrl = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '');

export const API_BASE_URL =
  envApiUrl ||
  (typeof window !== 'undefined' &&
  (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')
    ? 'http://127.0.0.1:8000'
    : '');

export const RESEARCH_DISCLAIMER =
  'Research dataset classification derived from chemical structures (DrugBank/FooDB benchmark), not a clinical severity rating or medical advice. Neither Class 1 (Positive) nor Class 2 (Non-Significant) guarantees clinical safety or absence of interaction.';

export const BENCHMARK_PAIRINGS: BenchmarkPairing[] = [
  {
    drug: 'Warfarin',
    food: 'Vitamin K',
    note: 'Single-compound pair: anticoagulant vs. Phylloquinone (Vitamin K1).',
    pathway: 'Single Compound',
  },
  {
    drug: 'Simvastatin',
    food: 'Grapefruit',
    note: 'Whole-food screening: evaluates 20 Phenol-Explorer grapefruit constituents individually.',
    pathway: 'Whole Food',
  },
  {
    drug: 'Atorvastatin',
    food: 'Green Tea',
    note: 'Whole-food screening: evaluates 48 Phenol-Explorer green tea constituents individually.',
    pathway: 'Whole Food',
  },
  {
    drug: 'Atorvastatin',
    food: 'Caffeine',
    note: 'Single-compound pair: synthetic statin vs. dietary methylxanthine.',
    pathway: 'Single Compound',
  },
  {
    drug: 'Ciprofloxacin',
    food: 'Aspirin',
    note: 'DrugCentral pair matching original training benchmark compounds.',
    pathway: 'Single Compound',
  },
  {
    drug: 'Amlodipine',
    food: 'Curcumin',
    note: 'Calcium channel blocker vs. turmeric curcuminoid polyphenol.',
    pathway: 'Single Compound',
  },
];

export const RESEARCH_CLASS_CONFIG: Record<
  ResearchClassKey,
  {
    classId: number;
    label: string;
    shortLabel: string;
    bgClass: string;
    textClass: string;
    borderClass: string;
    barClass: string;
    ringHex: string;
  }
> = {
  class_0_negative: {
    classId: 0,
    label: 'Class 0: Negative',
    shortLabel: 'Class 0 · Negative',
    bgClass: 'bg-rose-50',
    textClass: 'text-rose-800',
    borderClass: 'border-rose-200',
    barClass: 'bg-rose-600',
    ringHex: '#be123c',
  },
  class_1_positive: {
    classId: 1,
    label: 'Class 1: Positive',
    shortLabel: 'Class 1 · Positive',
    bgClass: 'bg-teal-50',
    textClass: 'text-teal-800',
    borderClass: 'border-teal-200',
    barClass: 'bg-teal-700',
    ringHex: '#0f766e',
  },
  class_2_non_significant: {
    classId: 2,
    label: 'Class 2: Non-Significant',
    shortLabel: 'Class 2 · Non-Significant',
    bgClass: 'bg-stone-100',
    textClass: 'text-stone-700',
    borderClass: 'border-stone-300',
    barClass: 'bg-stone-500',
    ringHex: '#57534e',
  },
};

const LEGACY_SEVERITIES = new Set(['major', 'moderate', 'minor', 'none']);

export function isLegacySeverity(severity?: string | null): boolean {
  return LEGACY_SEVERITIES.has((severity || '').toLowerCase().trim());
}

export function resolveResearchClassKey(
  classId?: number | null,
  severityOrClass?: string | null
): ResearchClassKey {
  if (classId === 0) return 'class_0_negative';
  if (classId === 1) return 'class_1_positive';
  if (classId === 2) return 'class_2_non_significant';

  const raw = (severityOrClass || '').toLowerCase().trim();
  if (raw === 'class_0_negative' || raw === 'class 0' || raw === '0') {
    return 'class_0_negative';
  }
  if (raw === 'class_1_positive' || raw === 'class 1' || raw === '1') {
    return 'class_1_positive';
  }
  return 'class_2_non_significant';
}

export interface HistoryBadgeInfo {
  kind: ResearchClassKey | 'whole_food' | 'legacy';
  label: string;
  shortLabel: string;
  originalValue?: string;
  bgClass: string;
  textClass: string;
  borderClass: string;
}

export function resolveHistoryBadge(item: {
  severity?: string | null;
  predicted_class?: string | null;
  result_json?: any;
}): HistoryBadgeInfo {
  const rawSev = (item.severity || '').toLowerCase().trim();
  const classId = item.result_json?.predicted_class_id;

  if (rawSev === 'whole_food_constituents' || item.result_json?.is_whole_food) {
    const cnt = item.result_json?.constituent_count;
    return {
      kind: 'whole_food',
      label: cnt ? `Whole Food (${cnt} Constituents)` : 'Whole Food (Multi-Constituent)',
      shortLabel: cnt ? `Whole Food · ${cnt}` : 'Whole Food',
      bgClass: 'bg-sky-50',
      textClass: 'text-sky-800',
      borderClass: 'border-sky-200',
    };
  }

  // Legacy entries from before the research model integration must NEVER be mapped to Class 0/1/2
  if (
    isLegacySeverity(rawSev) &&
    classId !== 0 &&
    classId !== 1 &&
    classId !== 2
  ) {
    return {
      kind: 'legacy',
      label: 'Legacy Result — Original Classification',
      shortLabel: `Legacy (${rawSev})`,
      originalValue: rawSev,
      bgClass: 'bg-amber-50',
      textClass: 'text-amber-800',
      borderClass: 'border-amber-200',
    };
  }

  const key = resolveResearchClassKey(classId, rawSev || item.predicted_class);
  const cfg = RESEARCH_CLASS_CONFIG[key];
  return {
    kind: key,
    label: cfg.label,
    shortLabel: cfg.shortLabel,
    bgClass: cfg.bgClass,
    textClass: cfg.textClass,
    borderClass: cfg.borderClass,
  };
}
