import { useState, useEffect } from 'react';
import { X, Copy, Check, Download, FileJson } from 'lucide-react';

interface JsonViewerModalProps {
  isOpen: boolean;
  onClose: () => void;
  data: any;
  title?: string;
}

export default function JsonViewerModal({
  isOpen,
  onClose,
  data,
  title = 'Structured Inference Payload',
}: JsonViewerModalProps) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const jsonStr = JSON.stringify(data, null, 2);

  const handleCopy = () => {
    navigator.clipboard.writeText(jsonStr);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownload = () => {
    const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(jsonStr);
    const downloadAnchor = document.createElement('a');
    downloadAnchor.setAttribute('href', dataStr);
    downloadAnchor.setAttribute('download', 'medpair_interaction_payload.json');
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="json-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-gray-950/60 backdrop-blur-sm animate-fade-in"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-3xl max-h-[85dvh] bg-white border border-stone-200 rounded-xl shadow-elevated flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="px-5 py-3.5 border-b border-stone-200 flex items-center justify-between bg-stone-50 gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <FileJson className="w-4 h-4 text-teal-700 flex-shrink-0" />
            <div className="min-w-0">
              <h3 id="json-modal-title" className="text-sm font-semibold text-zinc-900 truncate">
                {title}
              </h3>
              <span className="text-[11px] font-mono text-stone-500">RFC 8259 JSON Payload</span>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-shrink-0">
            <button type="button" onClick={handleCopy} className="studio-btn-secondary">
              {copied ? <Check className="w-3.5 h-3.5 text-emerald-700" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
            <button
              type="button"
              onClick={handleDownload}
              className="studio-btn-primary py-1.5 px-3 text-xs"
            >
              <Download className="w-3.5 h-3.5" />
              Download
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close JSON viewer"
              className="p-1.5 text-stone-400 hover:text-zinc-800 hover:bg-stone-200/70 rounded-md transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 scroll-contain p-5 bg-gray-950 font-mono text-xs text-gray-200">
          <pre className="leading-relaxed whitespace-pre-wrap break-words">
            <code>{jsonStr}</code>
          </pre>
        </div>
      </div>
    </div>
  );
}
