import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowUpRight, Clock, Search, Trash2, Download } from 'lucide-react';
import AppShell from '../components/layout/AppShell';
import { analysisService } from '../services/api';
import { resolveHistoryBadge, type HistoryBadgeInfo } from '../utils/constants';

interface HistoryItem {
  id?: number;
  drug_name?: string;
  food_name?: string;
  drug?: string;
  food?: string;
  severity?: string;
  predicted_class?: string;
  predicted_outcome?: string;
  confidence?: number;
  created_at?: string;
  result_json?: any;
}

const HISTORY_FILTERS: Array<{ id: 'all' | HistoryBadgeInfo['kind']; label: string }> = [
  { id: 'all', label: 'All' },
  { id: 'class_0_negative', label: 'Class 0 · Negative' },
  { id: 'class_1_positive', label: 'Class 1 · Positive' },
  { id: 'class_2_non_significant', label: 'Class 2 · Non-Significant' },
  { id: 'whole_food', label: 'Whole Food' },
  { id: 'legacy', label: 'Legacy' },
];

const HistoryPage: React.FC = () => {
  const navigate = useNavigate();
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('');
  const [classFilter, setClassFilter] = useState<'all' | HistoryBadgeInfo['kind']>('all');

  useEffect(() => {
    analysisService
      .getHistory()
      .then((data) => setHistory(Array.isArray(data) ? data : data?.results || []))
      .catch(() => setHistory([]))
      .finally(() => setLoading(false));
  }, []);

  const handleDelete = async (id: number | undefined, e: React.MouseEvent) => {
    e.stopPropagation();
    if (id == null) return;
    await analysisService.deleteHistoryItem(id);
    setHistory((prev) => prev.filter((item) => item.id !== id));
  };

  const handleExport = (item: HistoryItem, e: React.MouseEvent) => {
    e.stopPropagation();
    const dataStr =
      'data:text/json;charset=utf-8,' +
      encodeURIComponent(JSON.stringify(item.result_json || item, null, 2));
    const a = document.createElement('a');
    a.setAttribute('href', dataStr);
    a.setAttribute('download', `${item.drug_name || item.drug}_${item.food_name || item.food}.json`);
    document.body.appendChild(a);
    a.click();
    a.remove();
  };

  const filtered = history.filter((item) => {
    const badge = resolveHistoryBadge(item);
    if (classFilter !== 'all' && badge.kind !== classFilter) return false;
    if (!filter.trim()) return true;
    const q = filter.toLowerCase();
    const d = (item.drug_name || item.drug || '').toLowerCase();
    const f = (item.food_name || item.food || '').toLowerCase();
    return d.includes(q) || f.includes(q);
  });

  return (
    <AppShell>
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
          <div>
            <h1 className="font-display text-2xl font-bold text-zinc-900 tracking-tight">
              Audit History
            </h1>
            <p className="text-sm text-stone-600 mt-0.5">
              Logged screening runs stored in the local database.
            </p>
          </div>
        </div>

        {/* Filter Bar */}
        <div className="studio-panel p-4 mb-6 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {HISTORY_FILTERS.map((item) => (
              <button
                type="button"
                key={item.id}
                onClick={() => setClassFilter(item.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  classFilter === item.id
                    ? 'bg-gray-900 text-white'
                    : 'bg-stone-100 text-stone-600 hover:text-zinc-900'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <div className="relative w-full sm:w-64">
            <Search className="w-4 h-4 text-stone-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder="Filter drug or food..."
              className="studio-input pl-9 py-2 text-xs"
            />
          </div>
        </div>

        {loading ? (
          <div className="studio-panel p-10 text-center text-sm text-stone-500">
            Loading audit history...
          </div>
        ) : filtered.length === 0 ? (
          <div className="studio-panel p-12 text-center">
            <Clock className="w-6 h-6 text-stone-400 mx-auto mb-2" />
            <p className="text-sm font-semibold text-zinc-800">No screening logs match</p>
            <p className="text-xs text-stone-500 mt-1">
              Run a screening in the Studio to record results here.
            </p>
          </div>
        ) : (
          <div className="studio-panel overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="bg-stone-50 border-b border-stone-200 text-xs font-semibold text-stone-600">
                    <th className="py-3 px-4">Drug</th>
                    <th className="py-3 px-4">Food / Constituent</th>
                    <th className="py-3 px-4">Classification</th>
                    <th className="py-3 px-4">Confidence / Stored Value</th>
                    <th className="py-3 px-4">Date</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-200">
                  {filtered.map((item, index) => {
                    const drugName = item.drug_name || item.drug || '-';
                    const foodName = item.food_name || item.food || '-';
                    const badge = resolveHistoryBadge(item);
                    const confVal = item.result_json?.confidence ?? item.confidence;
                    let detailStr = '—';
                    if (badge.kind === 'legacy') {
                      detailStr = `Stored: "${badge.originalValue}"`;
                    } else if (badge.kind === 'whole_food') {
                      detailStr = item.predicted_class || 'Multi-constituent';
                    } else if (typeof confVal === 'number' && Number.isFinite(confVal) && confVal > 0) {
                      detailStr = `${(confVal * 100).toFixed(1)}%`;
                    } else if (item.predicted_class) {
                      detailStr = item.predicted_class;
                    }
                    const dateStr = item.created_at
                      ? new Date(item.created_at).toLocaleDateString('en-US', {
                          month: 'short',
                          day: 'numeric',
                          year: 'numeric',
                        })
                      : '—';

                    return (
                      <tr
                        key={item.id ?? index}
                        onClick={() =>
                          navigate(
                            `/?drug=${encodeURIComponent(drugName)}&food=${encodeURIComponent(foodName)}`
                          )
                        }
                        className="hover:bg-stone-50 cursor-pointer transition-colors group"
                      >
                        <td className="py-3 px-4 font-semibold text-zinc-900 capitalize">
                          {drugName}
                        </td>
                        <td className="py-3 px-4 text-zinc-700 capitalize">{foodName}</td>
                        <td className="py-3 px-4">
                          <span
                            className={`severity-pill ${badge.bgClass} ${badge.textClass} ${badge.borderClass}`}
                          >
                            {badge.label}
                          </span>
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-stone-600">{detailStr}</td>
                        <td className="py-3 px-4 text-xs text-stone-500">{dateStr}</td>
                        <td className="py-3 px-4 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={(e) => handleExport(item, e)}
                              title="Download JSON"
                              aria-label="Download JSON"
                              className="p-1.5 text-stone-400 hover:text-teal-700 rounded hover:bg-teal-50"
                            >
                              <Download className="w-3.5 h-3.5" />
                            </button>
                            {item.id != null && (
                              <button
                                type="button"
                                onClick={(e) => handleDelete(item.id, e)}
                                title="Delete Entry"
                                aria-label="Delete Entry"
                                className="p-1.5 text-stone-400 hover:text-rose-700 rounded hover:bg-rose-50"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            )}
                            <span className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 ml-1 group-hover:underline">
                              Open
                              <ArrowUpRight className="w-3.5 h-3.5" />
                            </span>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
};

export default HistoryPage;
