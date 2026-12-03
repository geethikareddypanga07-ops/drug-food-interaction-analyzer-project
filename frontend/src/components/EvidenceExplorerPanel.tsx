import { useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  ExternalLink,
  FileText,
  FlaskConical,
  Info,
  Loader2,
  RefreshCw,
} from 'lucide-react';
import type { EvidenceResponse } from '../types/analysis';

interface Props {
  evidence: EvidenceResponse | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

const EVIDENCE_BADGE_MAP: Record<string, string> = {
  'Direct clinical evidence': 'bg-teal-50 text-teal-800 border-teal-200',
  'Human observational evidence': 'bg-sky-50 text-sky-800 border-sky-200',
  'Mechanistic/laboratory evidence': 'bg-amber-50 text-amber-800 border-amber-200',
  'General background information': 'bg-stone-100 text-stone-700 border-stone-300',
  'No reliable evidence found': 'bg-rose-50 text-rose-800 border-rose-200',
};

export default function EvidenceExplorerPanel({
  evidence,
  loading,
  error,
  onRetry,
}: Props) {
  const [filterMode, setFilterMode] = useState<'all' | 'direct'>('all');

  if (loading) {
    return (
      <div className="studio-panel p-8 text-center space-y-2">
        <Loader2 className="w-5 h-5 animate-spin text-teal-700 mx-auto" />
        <p className="text-sm font-semibold text-zinc-900">
          Querying NCBI PubMed, Official FDA Labels, Europe PMC &amp; NIH MedlinePlus...
        </p>
        <p className="text-xs text-stone-500">
          Retrieving real published sources without generating synthetic citations.
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="studio-panel p-5 bg-rose-50 border-rose-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="text-xs text-rose-900">
          <p className="font-semibold">Unable to load external biomedical evidence</p>
          <p className="mt-0.5 text-rose-800">{error}</p>
        </div>
        <button type="button" onClick={onRetry} className="studio-btn-secondary text-xs flex-shrink-0">
          <RefreshCw className="w-3.5 h-3.5" />
          Retry search
        </button>
      </div>
    );
  }

  if (!evidence) return null;

  const badgeCls =
    EVIDENCE_BADGE_MAP[evidence.strongest_evidence_type] ||
    'bg-stone-100 text-stone-700 border-stone-300';

  const displayedItems =
    filterMode === 'direct'
      ? evidence.items.filter((it) => it.directly_discusses_pair)
      : evidence.items;

  return (
    <div className="space-y-4">
      {/* Header & Summary Card */}
      <div className="studio-panel p-5 sm:p-6 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <BookOpen className="w-4 h-4 text-teal-700" />
            <h3 className="font-display text-sm font-bold text-zinc-900">
              Evidence &amp; Research Explorer
            </h3>
            <span className={`severity-pill ${badgeCls}`}>
              {evidence.strongest_evidence_type}
            </span>
          </div>

          <button
            type="button"
            onClick={onRetry}
            className="text-xs font-semibold text-teal-700 hover:underline inline-flex items-center gap-1"
          >
            <RefreshCw className="w-3 h-3" />
            Refresh sources
          </button>
        </div>

        <p className="text-xs text-stone-700 leading-relaxed">{evidence.evidence_summary}</p>

        <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono text-stone-600">
          <span className="px-2 py-0.5 rounded bg-stone-50 border border-stone-200">
            Direct pair hits: <strong>{evidence.direct_pair_count}</strong>
          </span>
          <span className="px-2 py-0.5 rounded bg-stone-50 border border-stone-200">
            Human clinical evidence:{' '}
            <strong>{evidence.human_clinical_evidence_exists ? 'Yes' : 'Not found'}</strong>
          </span>
          <span className="px-2 py-0.5 rounded bg-stone-50 border border-stone-200">
            Search terms: {evidence.drug_query} × {evidence.food_query}
          </span>
        </div>

        {/* Source Disagreement Callout */}
        {evidence.source_disagreement && (
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 flex items-start gap-2 text-xs text-amber-950">
            <AlertTriangle className="w-4 h-4 text-amber-700 flex-shrink-0 mt-0.5" />
            <div>
              <strong>Source Disagreement Noted:</strong> {evidence.source_disagreement}
            </div>
          </div>
        )}

        {/* API Status Pills + Pair Filter */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-stone-200">
          <div className="flex flex-wrap items-center gap-1.5">
            {evidence.source_statuses.map((st) => (
              <span
                key={st.source}
                className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                  st.status === 'ok'
                    ? 'bg-stone-50 text-stone-600 border-stone-200'
                    : st.status === 'unavailable'
                    ? 'bg-rose-50 text-rose-700 border-rose-200'
                    : 'bg-stone-100 text-stone-500 border-stone-200'
                }`}
                title={st.error || st.status}
              >
                {st.source}: {st.status === 'ok' ? `${st.count ?? 0} found` : st.status}
              </span>
            ))}
          </div>

          {evidence.items.length > 0 && (
            <div className="flex items-center gap-1 text-xs">
              <button
                type="button"
                onClick={() => setFilterMode('all')}
                className={`px-2.5 py-1 rounded-md font-medium ${
                  filterMode === 'all'
                    ? 'bg-gray-900 text-white'
                    : 'bg-stone-100 text-stone-600 hover:bg-stone-200'
                }`}
              >
                All ({evidence.items.length})
              </button>
              <button
                type="button"
                onClick={() => setFilterMode('direct')}
                className={`px-2.5 py-1 rounded-md font-medium ${
                  filterMode === 'direct'
                    ? 'bg-gray-900 text-white'
                    : 'bg-stone-100 text-stone-600 hover:bg-stone-200'
                }`}
              >
                Direct Pair Only ({evidence.direct_pair_count})
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Results List or Honest Empty State */}
      {displayedItems.length === 0 ? (
        <div className="studio-panel p-6 bg-stone-50/70 text-center space-y-2">
          <Info className="w-5 h-5 text-stone-500 mx-auto" />
          <p className="text-sm font-semibold text-zinc-900">
            {filterMode === 'direct' && evidence.items.length > 0
              ? 'No sources directly test this exact drug–food pair'
              : 'No reliable published evidence found for this pair'}
          </p>
          <p className="text-xs text-stone-600 max-w-xl mx-auto">
            General drug information or computational XGBoost outputs do not confirm or rule out a
            clinical interaction for a specific pair. Switch to &ldquo;All&rdquo; to inspect any
            general background references retrieved.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {displayedItems.map((item) => {
            const evCls =
              EVIDENCE_BADGE_MAP[item.evidence_type] ||
              'bg-stone-100 text-stone-700 border-stone-300';
            return (
              <div key={item.id} className="studio-panel p-4 sm:p-5 space-y-2.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`severity-pill ${evCls}`}>{item.evidence_type}</span>
                  <span className="text-[11px] px-2 py-0.5 rounded bg-stone-100 text-stone-700 font-medium">
                    {item.source_type}
                  </span>
                  <span
                    className={`text-[11px] px-2 py-0.5 rounded border ${
                      item.directly_discusses_pair
                        ? 'bg-teal-50 text-teal-800 border-teal-200 font-semibold'
                        : 'bg-stone-50 text-stone-600 border-stone-200'
                    }`}
                  >
                    {item.directly_discusses_pair
                      ? 'Directly discusses drug–food pair'
                      : 'Background reference only'}
                  </span>
                </div>

                <h4 className="font-display text-sm font-bold text-zinc-900 leading-snug">
                  {item.title}
                </h4>

                <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-stone-500">
                  <span>{item.authors_or_organization}</span>
                  {item.year && (
                    <>
                      <span>·</span>
                      <span className="font-mono">{item.year}</span>
                    </>
                  )}
                  {item.pmid && (
                    <>
                      <span>·</span>
                      <span className="font-mono">PMID: {item.pmid}</span>
                    </>
                  )}
                  {item.doi && (
                    <>
                      <span>·</span>
                      <span className="font-mono">DOI: {item.doi}</span>
                    </>
                  )}
                </div>

                <p className="text-xs text-stone-700 leading-relaxed">{item.summary}</p>

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  {item.url && (
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      Open {item.source_name} source
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                  {item.doi_url && item.doi_url !== item.url && (
                    <a
                      href={item.doi_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs font-semibold text-stone-600 hover:underline"
                    >
                      <FlaskConical className="w-3.5 h-3.5" />
                      DOI Link
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
