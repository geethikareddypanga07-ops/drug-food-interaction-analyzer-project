import { useEffect, useRef, useState, useCallback } from 'react';
import {
  RotateCw, ZoomIn, ZoomOut, Layers, RefreshCw,
  Grid3x3, Circle, Minus, Info, ChevronDown, ChevronUp
} from 'lucide-react';
// @ts-ignore
import * as $3Dmol from '3dmol';

interface MolProps {
  title: string;
  compoundName: string;
  category: 'PHARMACEUTICAL DRUG LIGAND' | 'DIETARY BIOACTIVE COMPOUND';
  sdfData?: string;
  smiles?: string;
  formula?: string;
  mw?: number;
  logp?: number;
  tpsa?: number;
  hbd?: number;
  hba?: number;
  rotatableBonds?: number;
  heavyAtomCount?: number;
  inchikey?: string;
  pubchemCid?: string;
  colorScheme?: 'cyan' | 'emerald';
}

const STYLE_MODES = [
  { key: 'stick', label: 'Stick', icon: Minus },
  { key: 'sphere', label: 'Ball & Stick', icon: Circle },
  { key: 'line', label: 'Wire', icon: Grid3x3 },
] as const;

type StyleMode = 'stick' | 'sphere' | 'line';

export default function MoleculeViewer({
  compoundName,
  category,
  sdfData,
  smiles,
  formula,
  mw, logp, tpsa, hbd, hba, rotatableBonds,
  inchikey, pubchemCid,
  colorScheme = 'cyan',
}: MolProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<any>(null);
  const surfaceRef = useRef<any>(null);

  const [styleMode, setStyleMode] = useState<StyleMode>('stick');
  const [hasSurface, setHasSurface] = useState(false);
  const [loading, setLoading] = useState(true);
  const [hasError, setHasError] = useState(false);
  const [showInfo, setShowInfo] = useState(false);

  const accent = colorScheme === 'cyan' ? '#1d4ed8' : '#0f766e';

  const applyStyle = useCallback((viewer: any, mode: StyleMode) => {
    if (!viewer) return;
    viewer.setStyle({}, {});
    if (mode === 'stick') {
      viewer.setStyle({}, { stick: { radius: 0.18, colorscheme: 'Jmol' } });
    } else if (mode === 'sphere') {
      viewer.setStyle({}, {
        sphere: { scale: 0.32, colorscheme: 'Jmol' },
        stick: { radius: 0.13, colorscheme: 'Jmol' },
      });
    } else {
      viewer.setStyle({}, { line: { linewidth: 2.5, colorscheme: 'Jmol' } });
    }
    viewer.render();
  }, []);

  const initViewer = useCallback(() => {
    if (!containerRef.current) return;
    setLoading(true);
    setHasError(false);
    setHasSurface(false);
    surfaceRef.current = null;

    try {
      containerRef.current.innerHTML = '';
      const viewer = ($3Dmol as any).createViewer(containerRef.current, {
        backgroundColor: '#0f172a',
      });
      viewerRef.current = viewer;

      const data = sdfData?.trim();
      if (!data || data.length < 80) {
        setHasError(true);
        setLoading(false);
        return;
      }

      viewer.addModel(data, 'sdf');
      applyStyle(viewer, styleMode);
      viewer.zoomTo();
      viewer.render();

      viewer.animate({ loop: 'backAndForth', step: 0.25 });
      setTimeout(() => { try { viewer.stopAnimate(); } catch (_) {} }, 2500);

      setLoading(false);
    } catch {
      setHasError(true);
      setLoading(false);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sdfData]);

  useEffect(() => { initViewer(); }, [initViewer]);

  const handleStyleChange = (mode: StyleMode) => {
    setStyleMode(mode);
    applyStyle(viewerRef.current, mode);
  };

  const toggleSurface = () => {
    const v = viewerRef.current;
    if (!v) return;
    if (hasSurface && surfaceRef.current) {
      v.removeSurface(surfaceRef.current);
      surfaceRef.current = null;
      setHasSurface(false);
    } else {
      surfaceRef.current = v.addSurface(($3Dmol as any).SurfaceType.VDW, {
        opacity: 0.35,
        color: accent,
      });
      setHasSurface(true);
    }
    v.render();
  };

  const handleReset = () => {
    const v = viewerRef.current;
    if (!v) return;
    v.zoomTo();
    v.render();
  };

  const handleZoom = (f: number) => {
    const v = viewerRef.current;
    if (!v) return;
    v.zoom(f);
    v.render();
  };

  const handleRotate = () => {
    const v = viewerRef.current;
    if (!v) return;
    v.rotate(45, 'y');
    v.render();
  };

  return (
    <div className="flex flex-col overflow-hidden rounded-lg border border-slate-200 bg-white">
      <div className="px-4 py-3 flex items-center justify-between gap-3 border-b border-slate-200 bg-slate-50">
        <div className="min-w-0">
          <span className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            {category}
          </span>
          <div className="flex items-center gap-2 flex-wrap mt-0.5">
            <h4 className="text-sm font-bold text-slate-900 capitalize">{compoundName}</h4>
            {formula && (
              <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-700">
                {formula}
              </span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-0.5 flex-shrink-0">
          {[
            { icon: ZoomIn, action: () => handleZoom(1.25), title: 'Zoom In' },
            { icon: ZoomOut, action: () => handleZoom(0.8), title: 'Zoom Out' },
            { icon: RotateCw, action: handleRotate, title: 'Rotate 45°' },
            { icon: RefreshCw, action: handleReset, title: 'Reset View' },
          ].map(({ icon: Icon, action, title }) => (
            <button
              type="button"
              key={title}
              onClick={action}
              title={title}
              aria-label={title}
              className="p-1.5 rounded hover:bg-slate-200/70 transition-colors text-slate-600 hover:text-slate-900"
            >
              <Icon className="w-3.5 h-3.5" />
            </button>
          ))}
          <button
            type="button"
            onClick={toggleSurface}
            title="Toggle VDW Surface"
            aria-label="Toggle VDW Surface"
            className={`p-1.5 rounded transition-colors ${
              hasSurface ? 'bg-blue-100 text-blue-700' : 'text-slate-600 hover:bg-slate-200/70'
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="relative w-full bg-slate-900" style={{ height: 340 }}>
        <div ref={containerRef} className="w-full h-full cursor-grab active:cursor-grabbing relative z-10" />

        {loading && (
          <div className="absolute inset-0 flex flex-col items-center justify-center z-20 bg-slate-900/95">
            <div className="w-8 h-8 rounded-full border-2 border-blue-400 border-t-transparent animate-spin mb-3" />
            <p className="text-xs text-slate-300">Rendering 3D Conformer...</p>
          </div>
        )}

        {hasError && !loading && (
          <div className="absolute inset-0 flex flex-col items-center justify-center z-20 bg-slate-900 px-6 text-center">
            <Info className="w-5 h-5 text-slate-400 mb-2" />
            <p className="text-xs font-semibold text-white mb-1 capitalize">{compoundName}</p>
            {smiles && (
              <p className="font-mono text-[11px] text-slate-300 break-all max-w-xs leading-relaxed">
                {smiles}
              </p>
            )}
          </div>
        )}

        <div className="absolute bottom-3 left-3 flex items-center p-1 rounded-md gap-0.5 z-20 bg-slate-950/85 border border-slate-700">
          {STYLE_MODES.map(({ key, label }) => (
            <button
              type="button"
              key={key}
              onClick={() => handleStyleChange(key)}
              className={`px-2 py-1 rounded text-[11px] font-medium transition-colors ${
                styleMode === key ? 'bg-white text-slate-900' : 'text-slate-300 hover:text-white'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="border-t border-slate-200 px-4 py-2.5 bg-white">
        <button
          type="button"
          onClick={() => setShowInfo(!showInfo)}
          className="w-full flex items-center justify-between text-xs font-semibold text-slate-700 py-1"
        >
          <span className="flex items-center gap-1.5">
            <Info className="w-3.5 h-3.5 text-slate-500" />
            Molecular Identifiers
          </span>
          {showInfo ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>

        {showInfo && (
          <div className="mt-2 space-y-2">
            <div className="grid grid-cols-3 gap-2 text-xs">
              {[
                { k: 'MW', v: mw != null ? `${mw} g/mol` : '—' },
                { k: 'LogP', v: logp != null ? logp.toFixed(2) : '—' },
                { k: 'TPSA', v: tpsa != null ? `${tpsa} Å²` : '—' },
                { k: 'HBD', v: hbd != null ? hbd : '—' },
                { k: 'HBA', v: hba != null ? hba : '—' },
                { k: 'RotBonds', v: rotatableBonds != null ? rotatableBonds : '—' },
              ].map(({ k, v }) => (
                <div key={k} className="rounded px-2.5 py-1.5 bg-slate-50 border border-slate-200 text-center">
                  <span className="block text-[10px] text-slate-500">{k}</span>
                  <span className="font-mono font-semibold text-slate-900">{v}</span>
                </div>
              ))}
            </div>
            {smiles && (
              <div className="rounded px-2.5 py-1.5 text-[11px] font-mono break-all bg-slate-50 border border-slate-200 text-slate-700">
                <span className="text-slate-500 mr-1">SMILES:</span>
                {smiles.slice(0, 80)}{smiles.length > 80 ? '…' : ''}
              </div>
            )}
            <div className="flex flex-wrap gap-2 text-[11px] font-mono">
              {pubchemCid && pubchemCid !== 'None' && pubchemCid !== '' && (
                <a
                  href={`https://pubchem.ncbi.nlm.nih.gov/compound/${pubchemCid}`}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded px-2 py-1 bg-blue-50 text-blue-700 border border-blue-200 hover:bg-blue-100"
                >
                  PubChem CID: {pubchemCid}
                </a>
              )}
              {inchikey && inchikey !== 'None' && (
                <span className="rounded px-2 py-1 text-slate-600 bg-slate-100 border border-slate-200">
                  {inchikey}
                </span>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
