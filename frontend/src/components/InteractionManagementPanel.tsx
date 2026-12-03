import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  ExternalLink,
  HelpCircle,
  Info,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from 'lucide-react';
import type { ManagementResponse } from '../types/analysis';

interface Props {
  management: ManagementResponse | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

export default function InteractionManagementPanel({
  management,
  loading,
  error,
  onRetry,
}: Props) {
  if (loading) {
    return (
      <div className="studio-panel p-8 text-center space-y-2">
        <Loader2 className="w-5 h-5 animate-spin text-teal-700 mx-auto" />
        <p className="text-sm font-semibold text-zinc-900">
          Preparing Interaction Management Summary from analysis &amp; retrieved evidence...
        </p>
        <p className="text-xs text-stone-500">
          Keeping computational predictions strictly separated from published clinical evidence.
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="studio-panel p-5 bg-rose-50 border-rose-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="text-xs text-rose-900">
          <p className="font-semibold">Unable to build Interaction Management Assistant</p>
          <p className="mt-0.5 text-rose-800">{error}</p>
        </div>
        <button type="button" onClick={onRetry} className="studio-btn-secondary text-xs flex-shrink-0">
          <RefreshCw className="w-3.5 h-3.5" />
          Retry
        </button>
      </div>
    );
  }

  if (!management) return null;

  const { interaction_summary: summary, understanding } = management;

  return (
    <div className="space-y-4">
      {/* A. Interaction Summary */}
      <div className="studio-panel p-5 sm:p-6 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-sm font-bold text-zinc-900 flex items-center gap-2">
            <ClipboardList className="w-4 h-4 text-teal-700" />
            A. Interaction Summary
          </h3>
          <span className="severity-pill bg-stone-100 text-stone-700 border-stone-300">
            {summary.clinical_evidence_status}
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
          <div className="p-3 rounded-lg bg-stone-50 border border-stone-200">
            <div className="text-stone-500">Pair Screened</div>
            <div className="font-semibold text-zinc-900 mt-0.5">
              {summary.drug} × {summary.food}
            </div>
          </div>
          <div className="p-3 rounded-lg bg-stone-50 border border-stone-200">
            <div className="text-stone-500">XGBoost Research Class</div>
            <div className="font-semibold text-zinc-900 mt-0.5">{summary.research_class}</div>
          </div>
          <div className="p-3 rounded-lg bg-stone-50 border border-stone-200">
            <div className="text-stone-500">Model Applicability</div>
            <div className="font-semibold text-zinc-900 mt-0.5">{summary.applicability_status}</div>
          </div>
          <div className="p-3 rounded-lg bg-stone-50 border border-stone-200">
            <div className="text-stone-500">Human Clinical Evidence</div>
            <div className="font-semibold text-zinc-900 mt-0.5">
              {summary.human_clinical_evidence_exists ? 'Retrieved' : 'Not found in queried sources'}
            </div>
          </div>
        </div>

        {summary.research_probabilities && !summary.is_whole_food && (
          <div className="flex flex-wrap items-center gap-3 text-xs font-mono text-stone-600">
            <span>
              Class 0 (Negative):{' '}
              <strong>{(summary.research_probabilities.class_0_negative * 100).toFixed(1)}%</strong>
            </span>
            <span>·</span>
            <span>
              Class 1 (Positive):{' '}
              <strong>{(summary.research_probabilities.class_1_positive * 100).toFixed(1)}%</strong>
            </span>
            <span>·</span>
            <span>
              Class 2 (Non-Significant):{' '}
              <strong>
                {(summary.research_probabilities.class_2_non_significant * 100).toFixed(1)}%
              </strong>
            </span>
          </div>
        )}

        <p className="text-xs text-stone-700 leading-relaxed">{summary.prediction_explanation}</p>
        <div className="p-2.5 rounded bg-sky-50/70 border border-sky-200 text-[11px] text-sky-950 flex items-start gap-2">
          <Info className="w-3.5 h-3.5 text-sky-700 flex-shrink-0 mt-0.5" />
          <span>{summary.computational_vs_clinical_note}</span>
        </div>
      </div>

      {/* B. Understanding the Interaction */}
      <div className="studio-panel p-5 sm:p-6 space-y-3">
        <h3 className="font-display text-sm font-bold text-zinc-900 flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-teal-700" />
          B. Understanding the Interaction
        </h3>

        <p className="text-xs text-stone-700 leading-relaxed">{understanding.simple_explanation}</p>

        <div className="p-3 rounded-lg bg-stone-50 border border-stone-200 text-xs">
          <strong className="text-zinc-800">Human Clinical Evidence Status:</strong>{' '}
          <span className="text-stone-700">{understanding.human_clinical_evidence}</span>
        </div>

        <div>
          <h4 className="text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-2">
            Evidence-Supported Mechanisms
          </h4>
          {understanding.known_mechanisms.length > 0 ? (
            <div className="space-y-2">
              {understanding.known_mechanisms.map((m, idx) => (
                <div
                  key={idx}
                  className="p-3 rounded-lg bg-white border border-stone-200 text-xs space-y-1"
                >
                  <p className="text-stone-700 leading-relaxed">{m.statement}</p>
                  {m.source_url && (
                    <a
                      href={m.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-700 hover:underline"
                    >
                      Source: {m.source_title}
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-stone-600">
              No reliable direct human or mechanistic study was retrieved to confirm a biological
              mechanism for this exact pair.
            </p>
          )}
        </div>

        <div>
          <h4 className="text-[11px] font-semibold uppercase tracking-wider text-stone-500 mb-1.5">
            Uncertainty &amp; Limitations
          </h4>
          <ul className="list-disc pl-5 space-y-1 text-xs text-stone-600">
            {understanding.uncertainty_notes.map((note, idx) => (
              <li key={idx}>{note}</li>
            ))}
          </ul>
        </div>
      </div>

      {/* C. Management Suggestions & Supported Alternatives */}
      <div className="studio-panel p-5 sm:p-6 space-y-4">
        <h3 className="font-display text-sm font-bold text-zinc-900 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-teal-700" />
          C. Evidence-Backed Management Suggestions
        </h3>

        <div className="space-y-2.5">
          {management.management_suggestions.map((sg, idx) => (
            <div
              key={idx}
              className="p-3.5 rounded-lg bg-stone-50/80 border border-stone-200 text-xs space-y-1.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold text-zinc-900">{sg.title}</span>
                <span className="font-mono text-[10px] px-2 py-0.5 rounded bg-white border border-stone-200 text-stone-600">
                  {sg.evidence_type}
                </span>
              </div>
              <p className="text-stone-700 leading-relaxed">{sg.detail}</p>
              {sg.source_url ? (
                <a
                  href={sg.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-700 hover:underline"
                >
                  Source: {sg.source_title}
                  <ExternalLink className="w-3 h-3" />
                </a>
              ) : (
                <span className="text-[11px] text-stone-500 block">{sg.source_title}</span>
              )}
            </div>
          ))}
        </div>

        <div className="pt-3 border-t border-stone-200 space-y-2">
          <h4 className="text-[11px] font-semibold uppercase tracking-wider text-stone-500">
            Supported Food Alternatives
          </h4>
          {management.alternative_foods.length > 0 ? (
            <div className="space-y-2">
              {management.alternative_foods.map((alt, idx) => (
                <div
                  key={idx}
                  className="p-3 rounded-lg bg-teal-50/60 border border-teal-200 text-xs space-y-1"
                >
                  <div className="font-bold text-teal-900">{alt.alternative_food}</div>
                  <p className="text-teal-950 leading-relaxed">{alt.reason}</p>
                  {alt.source_url && (
                    <a
                      href={alt.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-800 hover:underline"
                    >
                      Source: {alt.source_title}
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-stone-600">{management.alternative_foods_note}</p>
          )}
        </div>
      </div>

      {/* D. Questions for a Healthcare Professional */}
      <div className="studio-panel p-5 sm:p-6 space-y-3">
        <h3 className="font-display text-sm font-bold text-zinc-900 flex items-center gap-2">
          <HelpCircle className="w-4 h-4 text-teal-700" />
          D. Questions for a Healthcare Professional
        </h3>
        <ol className="list-decimal pl-5 space-y-1.5 text-xs text-stone-700 leading-relaxed">
          {management.questions_for_clinician.map((q, idx) => (
            <li key={idx}>{q}</li>
          ))}
        </ol>
      </div>

      {/* E. Safety Notice */}
      <div className="p-4 rounded-xl bg-amber-50 border border-amber-300 flex items-start gap-2.5 text-xs text-amber-950">
        {summary.applicability_warning ? (
          <ShieldAlert className="w-4 h-4 text-amber-800 flex-shrink-0 mt-0.5" />
        ) : (
          <AlertTriangle className="w-4 h-4 text-amber-800 flex-shrink-0 mt-0.5" />
        )}
        <div>
          <strong className="block mb-0.5">E. Safety Notice</strong>
          <p className="leading-relaxed">{management.safety_notice}</p>
        </div>
      </div>
    </div>
  );
}
