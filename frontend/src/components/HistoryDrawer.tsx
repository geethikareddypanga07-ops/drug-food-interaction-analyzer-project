import { useEffect, useState } from 'react';
import { X, Trash2, ExternalLink, Download, Clock, Calendar } from 'lucide-react';
import { analysisService } from '../services/api';
import { resolveHistoryBadge } from '../utils/constants';

interface HistoryDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectAnalysis: (record: any) => void;
}

export default function HistoryDrawer({ isOpen, onClose, onSelectAnalysis }: HistoryDrawerProps) {
  const [historyItems, setHistoryItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (isOpen) {
      loadHistory();
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  const loadHistory = async () => {
    setLoading(true);
    try {
      const data = await analysisService.getHistory();
      setHistoryItems(Array.isArray(data) ? data : data?.results || []);
    } catch {
      setHistoryItems([]);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    await analysisService.deleteHistoryItem(id);
    setHistoryItems(historyItems.filter((item) => item.id !== id));
  };

  const handleExport = (item: any, e: React.MouseEvent) => {
    e.stopPropagation();
    const dataStr =
      'data:text/json;charset=utf-8,' +
      encodeURIComponent(JSON.stringify(item.result_json || item, null, 2));
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute('href', dataStr);
    downloadAnchor.setAttribute(
      'download',
      `${item.drug_name || item.drug}_${item.food_name || item.food}_report.json`
    );
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  if (!isOpen) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="history-drawer-title"
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-sm animate-fade-in"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md h-full bg-white border-l border-slate-200 flex flex-col shadow-popover animate-slide-left"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-md bg-blue-50 border border-blue-200 text-blue-700">
              <Clock className="w-4 h-4" />
            </div>
            <div>
              <h3 id="history-drawer-title" className="font-display text-sm font-bold text-slate-900">
                Recent Analysis Logs
              </h3>
              <p className="text-xs text-slate-500">Saved drug-food interaction screenings</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close history drawer"
            className="p-1.5 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded-md transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 scrollable-panel p-5 space-y-3 bg-slate-50/50">
          {loading ? (
            <div className="py-12 text-center text-slate-500 text-sm">
              Loading saved screenings...
            </div>
          ) : historyItems.length === 0 ? (
            <div className="py-16 text-center text-slate-500">
              <p className="text-sm font-semibold text-slate-700 mb-1">No screenings logged yet</p>
              <p className="text-xs">Run a drug-food analysis to store results here.</p>
            </div>
          ) : (
            historyItems.map((item) => {
              const badge = resolveHistoryBadge(item);
              const dateStr = item.created_at
                ? new Date(item.created_at).toLocaleDateString('en-US', {
                    month: 'short',
                    day: 'numeric',
                    year: 'numeric',
                  })
                : 'Recent';

              return (
                <div
                  key={item.id}
                  onClick={() => {
                    onSelectAnalysis(item.result_json || item);
                    onClose();
                  }}
                  className="p-4 rounded-lg bg-white border border-slate-200 hover:border-blue-300 hover:shadow-card cursor-pointer transition-all group"
                >
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <h4 className="text-sm font-semibold text-slate-900 group-hover:text-blue-700 transition-colors capitalize">
                      {item.drug_name || item.drug} × {item.food_name || item.food}
                    </h4>
                    <span className={`sci-badge ${badge.bgClass} ${badge.textClass} ${badge.borderClass}`}>
                      {badge.shortLabel}
                    </span>
                  </div>

                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span className="flex items-center gap-1.5">
                      <Calendar className="w-3.5 h-3.5 text-slate-400" />
                      {dateStr}
                    </span>
                    <span className="font-mono text-[11px] text-slate-600">
                      {badge.kind === 'legacy'
                        ? `Legacy Result · ${badge.originalValue}`
                        : item.predicted_class || ''}
                    </span>
                  </div>

                  <div className="mt-3 pt-2.5 border-t border-slate-100 flex items-center justify-end gap-1.5">
                    <button
                      type="button"
                      onClick={(e) => handleExport(item, e)}
                      title="Export JSON"
                      aria-label="Export JSON"
                      className="p-1.5 text-slate-400 hover:text-blue-700 rounded hover:bg-blue-50 transition-colors"
                    >
                      <Download className="w-3.5 h-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={(e) => handleDelete(item.id, e)}
                      title="Delete Entry"
                      aria-label="Delete Entry"
                      className="p-1.5 text-slate-400 hover:text-red-700 rounded hover:bg-red-50 transition-colors"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                    <span className="text-xs font-medium text-blue-700 flex items-center gap-1 ml-2">
                      Open
                      <ExternalLink className="w-3 h-3" />
                    </span>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
