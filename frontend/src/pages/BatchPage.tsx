import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Upload, Download, ArrowUpRight, FileSpreadsheet, AlertCircle, Info } from 'lucide-react';
import AppShell from '../components/layout/AppShell';
import { csvService } from '../services/api';
import {
  RESEARCH_CLASS_CONFIG,
  RESEARCH_DISCLAIMER,
  resolveResearchClassKey,
} from '../utils/constants';

const SAMPLE_CSV = `drug_name,food_name
Warfarin,Vitamin K
Simvastatin,Grapefruit
Atorvastatin,Caffeine
Ciprofloxacin,Aspirin
`;

export default function BatchPage() {
  const navigate = useNavigate();
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvLoading, setCsvLoading] = useState(false);
  const [csvResult, setCsvResult] = useState<any>(null);
  const [csvError, setCsvError] = useState<string | null>(null);

  const handleDownloadSample = () => {
    const blob = new Blob([SAMPLE_CSV], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'medpair_sample_cohort.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const handleUpload = async () => {
    if (!csvFile) {
      setCsvError('Please select a CSV file first.');
      return;
    }
    setCsvLoading(true);
    setCsvError(null);
    setCsvResult(null);

    try {
      const data = await csvService.uploadCSV(csvFile);
      setCsvResult(data);
    } catch (err: any) {
      setCsvError(err.response?.data?.detail || 'CSV upload failed. Verify column headers.');
    } finally {
      setCsvLoading(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
          <div>
            <h1 className="font-display text-2xl font-bold text-zinc-900 tracking-tight">
              Batch Cohort Screener
            </h1>
            <p className="text-sm text-stone-600 mt-0.5">
              Evaluate multiple drug–food pairs simultaneously with the 3-class XGBoost model.
            </p>
          </div>
          <button type="button" onClick={handleDownloadSample} className="studio-btn-secondary self-start sm:self-auto">
            <Download className="w-3.5 h-3.5 text-teal-700" />
            Download Sample CSV
          </button>
        </div>

        {/* Upload Panel */}
        <div className="studio-panel p-6 mb-6">
          <div className="flex items-start gap-3 mb-4">
            <div className="w-9 h-9 rounded-lg bg-teal-50 border border-teal-200 flex items-center justify-center text-teal-700 flex-shrink-0">
              <FileSpreadsheet className="w-4 h-4" />
            </div>
            <div>
              <h2 className="font-display text-sm font-bold text-zinc-900">Upload Cohort CSV</h2>
              <p className="text-xs text-stone-600 mt-0.5">
                Required columns: <code className="font-mono bg-stone-100 px-1 rounded">drug_name</code> and{' '}
                <code className="font-mono bg-stone-100 px-1 rounded">food_name</code>.
              </p>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
            <label className="flex-1 flex items-center gap-3 px-4 py-3 rounded-lg border border-dashed border-stone-300 bg-stone-50 hover:bg-stone-100/80 cursor-pointer transition-colors">
              <Upload className="w-4 h-4 text-stone-500 flex-shrink-0" />
              <span className="text-xs text-zinc-800 truncate">
                {csvFile ? csvFile.name : 'Select a .csv file (max 5 MB)'}
              </span>
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => {
                  setCsvFile(e.target.files?.[0] || null);
                  setCsvResult(null);
                  setCsvError(null);
                }}
                className="sr-only"
              />
            </label>

            <button
              type="button"
              onClick={handleUpload}
              disabled={!csvFile || csvLoading}
              className="studio-btn-primary sm:w-auto px-6"
            >
              {csvLoading ? 'Screening Cohort...' : 'Run Batch Screening'}
            </button>
          </div>

          {csvError && (
            <div role="alert" className="mt-4 p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-900 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
              <span>{csvError}</span>
            </div>
          )}
        </div>

        {/* Results */}
        {csvResult && (
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-4">
              <div className="studio-panel p-4">
                <span className="text-xs text-stone-500 block">Total Pairs</span>
                <span className="font-display text-2xl font-bold text-zinc-900 tabular-nums">
                  {csvResult.total_rows}
                </span>
              </div>
              <div className="studio-panel p-4">
                <span className="text-xs text-stone-500 block">Completed</span>
                <span className="font-display text-2xl font-bold text-teal-700 tabular-nums">
                  {csvResult.successful}
                </span>
              </div>
              <div className="studio-panel p-4">
                <span className="text-xs text-stone-500 block">Errors</span>
                <span className="font-display text-2xl font-bold text-rose-700 tabular-nums">
                  {csvResult.failed}
                </span>
              </div>
            </div>

            <div className="studio-panel p-3.5 bg-stone-50 flex items-start gap-2.5">
              <Info className="w-4 h-4 text-stone-500 flex-shrink-0 mt-0.5" />
              <p className="text-xs text-stone-600 leading-relaxed">{RESEARCH_DISCLAIMER}</p>
            </div>

            <div className="studio-panel overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="bg-stone-50 border-b border-stone-200 text-stone-600 font-semibold">
                      <th className="py-3 px-4">Row</th>
                      <th className="py-3 px-4">Drug</th>
                      <th className="py-3 px-4">Food / Compound</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4">Predicted Class</th>
                      <th className="py-3 px-4 text-right">Model Confidence</th>
                      <th className="py-3 px-4 text-right">Studio</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-stone-200">
                    {csvResult.results?.map((item: any, index: number) => {
                      const pred = item.prediction;
                      const isWholeFood = Boolean(pred?.is_whole_food);
                      const classKey =
                        pred && !isWholeFood
                          ? resolveResearchClassKey(
                              pred.predicted_class_id,
                              pred.interaction?.severity || pred.predicted_class
                            )
                          : null;
                      const cfg = classKey ? RESEARCH_CLASS_CONFIG[classKey] : null;
                      const conf = isWholeFood
                        ? `${pred.constituent_count || 0} constituents`
                        : typeof pred?.confidence === 'number' && Number.isFinite(pred.confidence)
                        ? `${(pred.confidence * 100).toFixed(1)}%`
                        : '—';

                      return (
                        <tr key={index} className="hover:bg-stone-50">
                          <td className="py-3 px-4 font-mono text-stone-500">{item.row}</td>
                          <td className="py-3 px-4 font-semibold text-zinc-900 capitalize">
                            {item.drug || '—'}
                          </td>
                          <td className="py-3 px-4 text-zinc-700 capitalize">{item.food || '—'}</td>
                          <td className="py-3 px-4">
                            <span
                              className={`severity-pill ${
                                item.status === 'success'
                                  ? 'bg-teal-50 text-teal-800 border-teal-200'
                                  : 'bg-rose-50 text-rose-800 border-rose-200'
                              }`}
                            >
                              {item.status}
                            </span>
                          </td>
                          <td className="py-3 px-4">
                            {isWholeFood ? (
                              <span className="severity-pill bg-sky-50 text-sky-800 border-sky-200">
                                Whole Food · Per-Constituent Only
                              </span>
                            ) : cfg ? (
                              <span
                                className={`severity-pill ${cfg.bgClass} ${cfg.textClass} ${cfg.borderClass}`}
                              >
                                {cfg.label}
                              </span>
                            ) : (
                              <span className="text-rose-700">{item.message || '—'}</span>
                            )}
                          </td>
                          <td className="py-3 px-4 text-right font-mono font-semibold text-zinc-900 tabular-nums">
                            {conf}
                          </td>
                          <td className="py-3 px-4 text-right">
                            {item.status === 'success' && item.drug && item.food ? (
                              <button
                                type="button"
                                onClick={() =>
                                  navigate(
                                    `/?drug=${encodeURIComponent(item.drug)}&food=${encodeURIComponent(item.food)}`
                                  )
                                }
                                className="inline-flex items-center gap-1 font-semibold text-teal-700 hover:underline"
                              >
                                Inspect
                                <ArrowUpRight className="w-3.5 h-3.5" />
                              </button>
                            ) : (
                              '—'
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
