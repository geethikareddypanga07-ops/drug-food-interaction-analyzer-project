import { useEffect, useRef, useState, useCallback } from 'react';
import {
  RotateCw, ZoomIn, ZoomOut, RefreshCw, Layers,
  ChevronDown, ChevronUp, ExternalLink, Copy, Check,
  Atom, FlaskConical, BarChart3, Info, Eye, Box, ArrowRight,
  ShieldAlert, ShieldCheck, Play, Pause
} from 'lucide-react';

function get3Dmol(): Promise<any> {
  if (typeof window !== 'undefined' && (window as any).$3Dmol) {
    return Promise.resolve((window as any).$3Dmol);
  }
  return new Promise((resolve, reject) => {
    const existing = document.getElementById('3dmol-script') as HTMLScriptElement;
    if (existing) {
      if ((window as any).$3Dmol) {
        resolve((window as any).$3Dmol);
      } else {
        existing.addEventListener('load', () => resolve((window as any).$3Dmol));
        existing.addEventListener('error', reject);
      }
      return;
    }
    const script = document.createElement('script');
    script.id = '3dmol-script';
    script.src = 'https://cdnjs.cloudflare.com/ajax/libs/3Dmol/2.4.2/3Dmol-min.js';
    script.async = true;
    script.onload = () => resolve((window as any).$3Dmol);
    script.onerror = () => {
      const fallback = document.createElement('script');
      fallback.src = 'https://3Dmol.org/build/3Dmol-min.js';
      fallback.onload = () => resolve((window as any).$3Dmol);
      fallback.onerror = reject;
      document.head.appendChild(fallback);
    };
    document.head.appendChild(script);
  });
}

interface PubChemProps {
  MolecularFormula: string;
  MolecularWeight: string;
  CanonicalSMILES: string;
  IsomericSMILES: string;
  InChI: string;
  InChIKey: string;
  IUPACName: string;
  XLogP: number | null;
  TPSA: number | null;
  HBondDonorCount: number;
  HBondAcceptorCount: number;
  RotatableBondCount: number;
  HeavyAtomCount: number;
  Charge: number;
  CID: number;
}

export interface MolData {
  cid: number | null;
  sdf3d: string | null;
  smiles: string | null;
  formula: string | null;
  mw: number | null;
  iupac: string | null;
  inchi: string | null;
  inchikey: string | null;
  logp: number | null;
  tpsa: number | null;
  hbd: number;
  hba: number;
  rotatableBonds: number;
  heavyAtoms: number;
  charge: number;
}

type LoadStep = 'idle' | 'searching' | 'properties' | 'sdf' | 'rendering' | 'done' | 'error';
type StyleMode = 'stick' | 'ball_and_stick' | 'sphere' | 'wireframe' | 'spacefill';
type ViewMode = '3d' | '2d';

interface SingleViewerProps {
  name: string;
  category: 'Pharmaceutical Drug' | 'Dietary Compound';
  colorScheme: 'cyan' | 'emerald';
  backendSdf?: string;
  backendSmiles?: string;
  backendMw?: number;
  backendLogp?: number;
  backendTpsa?: number;
  backendHbd?: number;
  backendHba?: number;
  backendRot?: number;
  backendHeavy?: number;
  backendInchikey?: string;
  backendInchi?: string;
  backendCid?: string;
  backendFormula?: string;
  onDataReady?: (data: MolData) => void;
}

const PUBCHEM = 'https://pubchem.ncbi.nlm.nih.gov/rest/pug';

async function fetchCID(name: string): Promise<number | null> {
  try {
    const r = await fetch(`${PUBCHEM}/compound/name/${encodeURIComponent(name)}/cids/JSON`);
    if (!r.ok) return null;
    const j = await r.json();
    return j.IdentifierList?.CID?.[0] ?? null;
  } catch { return null; }
}

async function fetchProperties(cid: number): Promise<PubChemProps | null> {
  const fields = [
    'MolecularFormula', 'MolecularWeight', 'CanonicalSMILES', 'IsomericSMILES',
    'InChI', 'InChIKey', 'IUPACName', 'XLogP', 'TPSA',
    'HBondDonorCount', 'HBondAcceptorCount', 'RotatableBondCount',
    'HeavyAtomCount', 'Charge',
  ].join(',');
  try {
    const r = await fetch(`${PUBCHEM}/compound/cid/${cid}/property/${fields}/JSON`);
    if (!r.ok) return null;
    const j = await r.json();
    const p = j.PropertyTable?.Properties?.[0];
    if (!p) return null;
    return { ...p, CID: cid } as PubChemProps;
  } catch { return null; }
}

async function fetch3DSDF(cid: number): Promise<string | null> {
  try {
    const r = await fetch(`${PUBCHEM}/compound/cid/${cid}/SDF?record_type=3d`);
    if (!r.ok) return null;
    const text = await r.text();
    return text.trim().length > 80 ? text : null;
  } catch { return null; }
}

async function fetch2DSDF(cid: number): Promise<string | null> {
  try {
    const r = await fetch(`${PUBCHEM}/compound/cid/${cid}/SDF`);
    if (!r.ok) return null;
    const text = await r.text();
    return text.trim().length > 80 ? text : null;
  } catch { return null; }
}

const STEP_LABELS: Record<LoadStep, string> = {
  idle: 'Initializing...',
  searching: 'Querying PubChem CID...',
  properties: 'Loading chemical properties...',
  sdf: 'Fetching 3D coordinates...',
  rendering: 'Structure ready',
  done: 'Structure ready',
  error: '3D structure unavailable',
};

const STEP_ORDER: LoadStep[] = ['searching', 'properties', 'sdf', 'rendering', 'done'];

function LoadingSequence({ step }: { step: LoadStep }) {
  const stepIdx = STEP_ORDER.indexOf(step);
  return (
    <div className="flex flex-col items-center justify-center gap-4 py-10 px-6">
      <div className="w-10 h-10 rounded-full border-2 border-slate-500 border-t-blue-400 animate-spin" />
      <div className="w-full max-w-[220px] space-y-2">
        {STEP_ORDER.slice(0, 4).map((s, i) => {
          const done = i < stepIdx;
          const active = i === stepIdx;
          return (
            <div key={s} className="flex items-center gap-2 text-xs">
              <span
                className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${
                  active ? 'bg-blue-400' : done ? 'bg-emerald-400' : 'bg-slate-600'
                }`}
              />
              <span
                className={`truncate ${
                  active ? 'text-white font-medium' : done ? 'text-slate-300' : 'text-slate-500'
                }`}
              >
                {STEP_LABELS[s]}
              </span>
              {done && <Check className="w-3 h-3 text-emerald-400 ml-auto flex-shrink-0" />}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function Mol2DView({
  cid, name, smiles,
}: { cid: number | null; name: string; smiles: string | null }) {
  const [imgOk, setImgOk] = useState(false);
  const [err, setErr] = useState(false);

  const src = cid
    ? `https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/${cid}/PNG?record_type=2d&image_size=320x320`
    : null;

  if (!src || err) {
    return (
      <div className="w-full h-full flex flex-col items-center justify-center gap-2.5 px-6 text-center bg-slate-50">
        <FlaskConical className="w-6 h-6 text-slate-400" />
        <p className="text-xs font-semibold text-slate-700 capitalize">{name}</p>
        {smiles && (
          <p className="font-mono text-[11px] break-all max-w-xs text-slate-600 bg-white border border-slate-200 rounded p-2">
            {smiles.slice(0, 120)}{smiles.length > 120 ? '…' : ''}
          </p>
        )}
      </div>
    );
  }

  return (
    <div className="w-full h-full flex items-center justify-center p-4 relative bg-white">
      {!imgOk && (
        <div className="w-6 h-6 rounded-full border-2 border-slate-300 border-t-blue-600 animate-spin" />
      )}
      <img
        src={src}
        alt={`2D skeletal structure of ${name}`}
        className="max-w-full max-h-full object-contain transition-opacity duration-300"
        style={{ opacity: imgOk ? 1 : 0 }}
        onLoad={() => setImgOk(true)}
        onError={() => setErr(true)}
      />
    </div>
  );
}

function InfoRow({ label, value, mono = true, copyable = false }: {
  label: string;
  value: string | number | null | undefined;
  mono?: boolean;
  copyable?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  const str = value != null && value !== '' ? String(value) : '—';

  const copy = () => {
    if (str === '—') return;
    navigator.clipboard.writeText(str);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="flex items-start justify-between gap-3 py-1.5 border-b border-slate-100 last:border-0">
      <span className="text-[11px] font-medium text-slate-500 flex-shrink-0 min-w-[92px]">
        {label}
      </span>
      <div className="flex items-start gap-1.5 min-w-0 text-right">
        <span
          className={`${mono ? 'font-mono' : 'font-sans'} text-[11px] break-all leading-relaxed ${
            str !== '—' ? 'text-slate-800' : 'text-slate-400'
          }`}
        >
          {str}
        </span>
        {copyable && str !== '—' && (
          <button
            type="button"
            onClick={copy}
            className="flex-shrink-0 mt-0.5 p-0.5 rounded hover:bg-slate-200 transition-colors"
            title="Copy value"
            aria-label={`Copy ${label}`}
          >
            {copied
              ? <Check className="w-3 h-3 text-emerald-700" />
              : <Copy className="w-3 h-3 text-slate-400" />}
          </button>
        )}
      </div>
    </div>
  );
}

function SingleMolViewer({
  name, category, colorScheme,
  backendSdf, backendSmiles,
  backendMw, backendLogp, backendTpsa,
  backendHbd, backendHba, backendRot, backendHeavy,
  backendInchikey, backendInchi, backendCid, backendFormula,
  onDataReady,
}: SingleViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<any>(null);
  const surfaceRef = useRef<any>(null);

  const [step, setStep] = useState<LoadStep>('idle');
  const [molData, setMolData] = useState<MolData | null>(null);
  const [viewMode, setViewMode] = useState<ViewMode>('3d');
  const [styleMode, setStyleMode] = useState<StyleMode>('stick');
  const [hasSurface, setHasSurface] = useState(false);
  const [isSpinning, setIsSpinning] = useState(false);
  const [showProps, setShowProps] = useState(false);
  const [sdfFor3d, setSdfFor3d] = useState<string | null>(null);

  const accentHex = colorScheme === 'cyan' ? '#38bdf8' : '#34d399';
  const badgeClass =
    colorScheme === 'cyan'
      ? 'bg-blue-50 text-blue-800 border-blue-200'
      : 'bg-teal-50 text-teal-800 border-teal-200';

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setStep('searching');
      setMolData(null);
      setSdfFor3d(null);

      let cid: number | null = null;
      if (backendCid && backendCid !== 'None' && backendCid !== '') {
        const parsed = parseInt(backendCid, 10);
        if (!isNaN(parsed)) cid = parsed;
      }
      if (!cid) cid = await fetchCID(name);
      if (cancelled) return;

      setStep('properties');
      let props: PubChemProps | null = null;
      if (cid) props = await fetchProperties(cid);
      if (cancelled) return;

      const data: MolData = {
        cid,
        sdf3d: null,
        smiles: props?.CanonicalSMILES ?? backendSmiles ?? null,
        formula: props?.MolecularFormula ?? backendFormula ?? null,
        mw: props?.MolecularWeight ? parseFloat(props.MolecularWeight) : (backendMw ?? null),
        iupac: props?.IUPACName ?? null,
        inchi: props?.InChI ?? backendInchi ?? null,
        inchikey: props?.InChIKey ?? backendInchikey ?? null,
        logp: props?.XLogP ?? backendLogp ?? null,
        tpsa: props?.TPSA ?? backendTpsa ?? null,
        hbd: props?.HBondDonorCount ?? backendHbd ?? 0,
        hba: props?.HBondAcceptorCount ?? backendHba ?? 0,
        rotatableBonds: props?.RotatableBondCount ?? backendRot ?? 0,
        heavyAtoms: props?.HeavyAtomCount ?? backendHeavy ?? 0,
        charge: props?.Charge ?? 0,
      };

      setStep('sdf');
      let sdf: string | null = null;
      if (cid) sdf = await fetch3DSDF(cid);
      if (!sdf && backendSdf && backendSdf.trim().length > 80) sdf = backendSdf;
      if (!sdf && cid) sdf = await fetch2DSDF(cid);
      if (cancelled) return;

      data.sdf3d = sdf;
      setMolData(data);
      setSdfFor3d(sdf);
      onDataReady?.(data);
      setStep(sdf ? 'rendering' : 'error');
    }
    load();
    return () => { cancelled = true; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [name]);

  const applyStyle = useCallback((viewer: any, mode: StyleMode) => {
    if (!viewer) return;
    viewer.setStyle({}, {});
    if (mode === 'stick') {
      viewer.setStyle({}, { stick: { radius: 0.16, colorscheme: 'Jmol' } });
    } else if (mode === 'ball_and_stick') {
      viewer.setStyle({}, {
        sphere: { scale: 0.28, colorscheme: 'Jmol' },
        stick: { radius: 0.12, colorscheme: 'Jmol' },
      });
    } else if (mode === 'sphere') {
      viewer.setStyle({}, { sphere: { scale: 0.65, colorscheme: 'Jmol' } });
    } else if (mode === 'wireframe') {
      viewer.setStyle({}, { line: { linewidth: 2.2, colorscheme: 'Jmol' } });
    } else if (mode === 'spacefill') {
      viewer.setStyle({}, { sphere: { colorscheme: 'Jmol' } });
    }
    viewer.render();
  }, []);

  useEffect(() => {
    if (!sdfFor3d || viewMode !== '3d' || !containerRef.current) return;
    if (step !== 'rendering' && step !== 'done') return;

    let cancelled = false;
    get3Dmol().then(($3Dmol) => {
      if (cancelled || !containerRef.current || !$3Dmol) return;
      try {
        containerRef.current.innerHTML = '';
        surfaceRef.current = null;
        setHasSurface(false);
        setIsSpinning(false);

        const viewer = $3Dmol.createViewer(containerRef.current, {
          backgroundColor: '#0f172a',
        });
        viewerRef.current = viewer;
        viewer.addModel(sdfFor3d, 'sdf');
        applyStyle(viewer, styleMode);
        viewer.zoomTo();
        viewer.render();
        setStep('done');
      } catch {
        setStep('error');
      }
    }).catch(() => {
      setStep('error');
    });

    return () => { cancelled = true; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sdfFor3d, viewMode]);

  const handleStyleChange = (mode: StyleMode) => {
    setStyleMode(mode);
    applyStyle(viewerRef.current, mode);
  };

  const toggleSurface = () => {
    const v = viewerRef.current;
    const $3Dmol = (window as any).$3Dmol;
    if (!v || !$3Dmol) return;
    if (hasSurface && surfaceRef.current) {
      v.removeSurface(surfaceRef.current);
      surfaceRef.current = null;
      setHasSurface(false);
    } else {
      surfaceRef.current = v.addSurface($3Dmol.SurfaceType.VDW, {
        opacity: 0.35, color: accentHex,
      });
      setHasSurface(true);
    }
    v.render();
  };

  const toggleSpin = () => {
    const v = viewerRef.current;
    if (!v) return;
    if (isSpinning) {
      try { v.stopAnimate(); } catch (_) {}
      setIsSpinning(false);
    } else {
      try {
        v.animate({ loop: 'forward', step: 0.25 });
        setIsSpinning(true);
      } catch (_) {}
    }
  };

  const handleReset = () => {
    const v = viewerRef.current;
    if (v) {
      try { v.stopAnimate(); setIsSpinning(false); } catch (_) {}
      v.zoomTo();
      v.render();
    }
  };
  const handleZoom = (f: number) => { const v = viewerRef.current; if (v) { v.zoom(f); v.render(); } };
  const handleRotate = () => { const v = viewerRef.current; if (v) { v.rotate(45, 'y'); v.render(); } };

  const loading = step !== 'done' && step !== 'error';

  return (
    <div className="flex flex-col bg-white border border-slate-200 rounded-lg overflow-hidden">
      {/* Header */}
      <div className="px-4 py-3 flex items-center justify-between gap-2 border-b border-slate-200 bg-slate-50">
        <div className="min-w-0">
          <span className={`inline-block text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded border mb-1 ${badgeClass}`}>
            {category}
          </span>
          <div className="flex items-center gap-2 flex-wrap">
            <h4 className="font-display text-sm font-bold text-slate-900 capitalize">{name}</h4>
            {molData?.formula && (
              <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-white border border-slate-200 text-slate-700">
                {molData.formula}
              </span>
            )}
            {molData?.cid && (
              <a
                href={`https://pubchem.ncbi.nlm.nih.gov/compound/${molData.cid}`}
                target="_blank" rel="noreferrer"
                className="font-mono text-[11px] text-blue-700 hover:underline flex items-center gap-0.5"
              >
                CID {molData.cid}
                <ExternalLink className="w-2.5 h-2.5" />
              </a>
            )}
          </div>
        </div>

        {/* Right controls */}
        <div className="flex items-center gap-1 flex-shrink-0">
          <div className="flex items-center rounded-md p-0.5 bg-slate-200/70 border border-slate-200 mr-1">
            {(['3d', '2d'] as ViewMode[]).map((m) => (
              <button
                type="button"
                key={m}
                onClick={() => setViewMode(m)}
                className={`px-2 py-0.5 rounded text-[11px] font-semibold uppercase transition-colors flex items-center gap-1 ${
                  viewMode === m ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {m === '3d' ? <Box className="w-3 h-3" /> : <Eye className="w-3 h-3" />}
                {m.toUpperCase()}
              </button>
            ))}
          </div>

          {viewMode === '3d' && [
            { Icon: ZoomIn, action: () => handleZoom(1.25), title: 'Zoom In' },
            { Icon: ZoomOut, action: () => handleZoom(0.8), title: 'Zoom Out' },
            { Icon: RotateCw, action: handleRotate, title: 'Rotate 45°' },
            { Icon: isSpinning ? Pause : Play, action: toggleSpin, title: isSpinning ? 'Pause Spin' : 'Auto Spin' },
            { Icon: RefreshCw, action: handleReset, title: 'Reset View' },
          ].map(({ Icon, action, title }) => (
            <button
              type="button"
              key={title}
              onClick={action}
              title={title}
              aria-label={title}
              className={`p-1.5 rounded hover:bg-slate-200/70 transition-colors ${
                title.includes('Spin') && isSpinning ? 'bg-blue-100 text-blue-700' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
            </button>
          ))}

          {viewMode === '3d' && (
            <button
              type="button"
              onClick={toggleSurface}
              title="Toggle Van der Waals Surface"
              aria-label="Toggle Van der Waals Surface"
              className={`p-1.5 rounded transition-colors ${
                hasSurface ? 'bg-blue-100 text-blue-700' : 'text-slate-600 hover:bg-slate-200/70 hover:text-slate-900'
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Viewport */}
      <div className="relative w-full bg-slate-900" style={{ height: 340 }}>
        {viewMode === '3d' && (
          <div ref={containerRef} className="w-full h-full cursor-grab active:cursor-grabbing relative z-10" />
        )}

        {viewMode === '2d' && (
          <div className="absolute inset-0 z-10">
            <Mol2DView cid={molData?.cid ?? null} name={name} smiles={molData?.smiles ?? null} />
          </div>
        )}

        {loading && viewMode === '3d' && (
          <div className="absolute inset-0 z-20 flex items-center justify-center bg-slate-900/95">
            <LoadingSequence step={step} />
          </div>
        )}

        {step === 'error' && viewMode === '3d' && (
          <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-2 px-6 text-center bg-slate-900">
            <Info className="w-5 h-5 text-slate-400" />
            <p className="text-xs font-semibold text-white capitalize">{name}</p>
            {molData?.smiles && (
              <p className="font-mono text-[11px] text-slate-300 break-all max-w-xs">
                {molData.smiles.slice(0, 100)}
              </p>
            )}
            <span className="text-[11px] text-slate-400">Switch to 2D view above for structural diagram</span>
          </div>
        )}

        {viewMode === '3d' && step === 'done' && (
          <>
            <div className="absolute bottom-3 left-3 flex items-center p-1 rounded-md gap-0.5 z-20 bg-slate-950/85 border border-slate-700">
              {([
                { key: 'stick' as StyleMode, label: 'Stick' },
                { key: 'ball_and_stick' as StyleMode, label: 'Ball & Stick' },
                { key: 'sphere' as StyleMode, label: 'Sphere' },
                { key: 'wireframe' as StyleMode, label: 'Wire' },
                { key: 'spacefill' as StyleMode, label: 'Spacefill' },
              ]).map(({ key, label }) => (
                <button
                  type="button"
                  key={key}
                  onClick={() => handleStyleChange(key)}
                  className={`px-2 py-0.5 rounded text-[11px] font-medium transition-colors ${
                    styleMode === key ? 'bg-white text-slate-900' : 'text-slate-300 hover:text-white'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
            <div className="absolute bottom-3 right-3 text-[11px] text-slate-300 z-20 hidden sm:block bg-slate-950/75 px-2 py-0.5 rounded border border-slate-700">
              Drag to rotate · Scroll to zoom
            </div>
          </>
        )}
      </div>

      {/* Collapsible Identifiers & Descriptors */}
      <div className="border-t border-slate-200 bg-white">
        <button
          type="button"
          onClick={() => setShowProps(!showProps)}
          className="w-full flex items-center justify-between px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
        >
          <span className="flex items-center gap-1.5">
            <FlaskConical className="w-3.5 h-3.5 text-slate-500" />
            Compound Properties &amp; Identifiers
          </span>
          {showProps ? <ChevronUp className="w-3.5 h-3.5 text-slate-400" /> : <ChevronDown className="w-3.5 h-3.5 text-slate-400" />}
        </button>

        {showProps && (
          <div className="px-4 pb-4 pt-1 border-t border-slate-100">
            <div className="grid grid-cols-3 gap-2 mb-3">
              {[
                { k: 'MW', v: molData?.mw != null ? `${molData.mw} g/mol` : '—' },
                { k: 'LogP', v: molData?.logp != null ? molData.logp.toFixed(2) : '—' },
                { k: 'TPSA', v: molData?.tpsa != null ? `${molData.tpsa} Å²` : '—' },
                { k: 'HBD', v: molData?.hbd ?? '—' },
                { k: 'HBA', v: molData?.hba ?? '—' },
                { k: 'RotBonds', v: molData?.rotatableBonds ?? '—' },
              ].map(({ k, v }) => (
                <div key={k} className="rounded py-1.5 px-2 text-center bg-slate-50 border border-slate-200">
                  <span className="block text-[10px] text-slate-500">{k}</span>
                  <span className="font-mono text-xs font-semibold text-slate-900">{String(v)}</span>
                </div>
              ))}
            </div>

            <div className="rounded-md border border-slate-200 bg-slate-50/50 px-3 py-1">
              <InfoRow label="Formula" value={molData?.formula} />
              <InfoRow label="Mol Weight" value={molData?.mw != null ? `${molData.mw} g/mol` : null} />
              <InfoRow label="PubChem CID" value={molData?.cid} />
              <InfoRow label="SMILES" value={molData?.smiles} copyable />
              <InfoRow label="InChIKey" value={molData?.inchikey} copyable />
              <InfoRow label="IUPAC" value={molData?.iupac} mono={false} />
              <InfoRow label="Heavy Atoms" value={molData?.heavyAtoms} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function CompareBar({ dVal, fVal, max }: {
  dVal: number; fVal: number; max: number;
}) {
  const dPct = max > 0 ? Math.min((Math.abs(dVal) / max) * 100, 100) : 0;
  const fPct = max > 0 ? Math.min((Math.abs(fVal) / max) * 100, 100) : 0;
  return (
    <div className="flex flex-col gap-1 w-full">
      <div className="h-1.5 rounded-full overflow-hidden bg-slate-100">
        <div className="h-full rounded-full bg-blue-600 transition-all duration-500" style={{ width: `${dPct}%` }} />
      </div>
      <div className="h-1.5 rounded-full overflow-hidden bg-slate-100">
        <div className="h-full rounded-full bg-teal-600 transition-all duration-500" style={{ width: `${fPct}%` }} />
      </div>
    </div>
  );
}

export interface MolecularComparisonPanelProps {
  drugName: string;
  foodName: string;
  interactionDetected?: boolean;
  severityLabel?: string;
  outcomeLabel?: string;
  drugSdf?: string;
  foodSdf?: string;
  drugSmiles?: string;
  foodSmiles?: string;
  affectedEnzymes?: string[];
  mechanismDescription?: string;
  drugTelemetry?: {
    mw?: number; logp?: number; tpsa?: number; hbd?: number; hba?: number;
    rotatable_bonds?: number; heavy_atom_count?: number; inchikey?: string;
    inchi?: string; pubchem_cid?: string; formula?: string; smiles?: string;
  };
  foodTelemetry?: {
    mw?: number; logp?: number; tpsa?: number; hbd?: number; hba?: number;
    rotatable_bonds?: number; heavy_atom_count?: number; inchikey?: string;
    inchi?: string; pubchem_cid?: string; formula?: string; smiles?: string;
  };
  severityColor?: string;
}

export function MolecularComparisonPanel({
  drugName, foodName,
  interactionDetected = false,
  severityLabel = 'Research Model Prediction',
  drugSdf, foodSdf, drugSmiles, foodSmiles,
  affectedEnzymes = [],
  mechanismDescription,
  drugTelemetry, foodTelemetry,
}: MolecularComparisonPanelProps) {
  const [drugData, setDrugData] = useState<MolData | null>(null);
  const [foodData, setFoodData] = useState<MolData | null>(null);

  const compRows = [
    {
      label: 'Molecular Weight', unit: 'g/mol', max: 1200, dec: 1,
      d: drugData?.mw ?? drugTelemetry?.mw ?? null,
      f: foodData?.mw ?? foodTelemetry?.mw ?? null,
    },
    {
      label: 'LogP (Lipophilicity)', unit: '', max: 12, dec: 2,
      d: drugData?.logp ?? drugTelemetry?.logp ?? null,
      f: foodData?.logp ?? foodTelemetry?.logp ?? null,
    },
    {
      label: 'TPSA', unit: 'Å²', max: 320, dec: 1,
      d: drugData?.tpsa ?? drugTelemetry?.tpsa ?? null,
      f: foodData?.tpsa ?? foodTelemetry?.tpsa ?? null,
    },
    {
      label: 'H-Bond Donors', unit: '', max: 15, dec: 0,
      d: drugData?.hbd ?? drugTelemetry?.hbd ?? null,
      f: foodData?.hbd ?? foodTelemetry?.hbd ?? null,
    },
    {
      label: 'H-Bond Acceptors', unit: '', max: 20, dec: 0,
      d: drugData?.hba ?? drugTelemetry?.hba ?? null,
      f: foodData?.hba ?? foodTelemetry?.hba ?? null,
    },
    {
      label: 'Rotatable Bonds', unit: '', max: 20, dec: 0,
      d: drugData?.rotatableBonds ?? drugTelemetry?.rotatable_bonds ?? null,
      f: foodData?.rotatableBonds ?? foodTelemetry?.rotatable_bonds ?? null,
    },
    {
      label: 'Heavy Atoms', unit: '', max: 90, dec: 0,
      d: drugData?.heavyAtoms ?? drugTelemetry?.heavy_atom_count ?? null,
      f: foodData?.heavyAtoms ?? foodTelemetry?.heavy_atom_count ?? null,
    },
  ];

  const primaryEnzyme = affectedEnzymes.length > 0 ? affectedEnzymes[0] : 'CYP3A4';

  return (
    <div className="space-y-6">
      {/* Dual 3D Molecular Viewers */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <SingleMolViewer
          name={drugName}
          category="Pharmaceutical Drug"
          colorScheme="cyan"
          backendSdf={drugSdf}
          backendSmiles={drugSmiles}
          backendMw={drugTelemetry?.mw}
          backendLogp={drugTelemetry?.logp}
          backendTpsa={drugTelemetry?.tpsa}
          backendHbd={drugTelemetry?.hbd}
          backendHba={drugTelemetry?.hba}
          backendRot={drugTelemetry?.rotatable_bonds}
          backendHeavy={drugTelemetry?.heavy_atom_count}
          backendInchikey={drugTelemetry?.inchikey}
          backendInchi={drugTelemetry?.inchi}
          backendCid={drugTelemetry?.pubchem_cid}
          backendFormula={drugTelemetry?.formula}
          onDataReady={setDrugData}
        />

        <SingleMolViewer
          name={foodName}
          category="Dietary Compound"
          colorScheme="emerald"
          backendSdf={foodSdf}
          backendSmiles={foodSmiles}
          backendMw={foodTelemetry?.mw}
          backendLogp={foodTelemetry?.logp}
          backendTpsa={foodTelemetry?.tpsa}
          backendHbd={foodTelemetry?.hbd}
          backendHba={foodTelemetry?.hba}
          backendRot={foodTelemetry?.rotatable_bonds}
          backendHeavy={foodTelemetry?.heavy_atom_count}
          backendInchikey={foodTelemetry?.inchikey}
          backendInchi={foodTelemetry?.inchi}
          backendCid={foodTelemetry?.pubchem_cid}
          backendFormula={foodTelemetry?.formula}
          onDataReady={setFoodData}
        />
      </div>

      {/* Molecular Feature Comparison Table */}
      <div className="border border-slate-200 rounded-lg overflow-hidden bg-white">
        <div className="px-4 py-3 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-50">
          <div className="flex items-center gap-2">
            <BarChart3 className="w-4 h-4 text-slate-500" />
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-800">
              Physicochemical Descriptor Comparison
            </h4>
          </div>
          <div className="flex items-center gap-4 text-xs font-medium">
            <span className="flex items-center gap-1.5 text-blue-700 capitalize">
              <span className="w-2.5 h-2.5 rounded-full bg-blue-600" />
              {drugName}
            </span>
            <span className="flex items-center gap-1.5 text-teal-700 capitalize">
              <span className="w-2.5 h-2.5 rounded-full bg-teal-600" />
              {foodName}
            </span>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/50 text-slate-500 uppercase tracking-wider text-[11px]">
                <th className="text-left px-4 py-2.5 font-semibold w-[30%]">Descriptor</th>
                <th className="text-right px-4 py-2.5 font-semibold text-blue-700 w-[20%] capitalize">{drugName}</th>
                <th className="text-right px-4 py-2.5 font-semibold text-teal-700 w-[20%] capitalize">{foodName}</th>
                <th className="text-left px-4 py-2.5 font-semibold w-[30%] hidden sm:table-cell">Relative Scale</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {compRows.map((row) => {
                const dNum = typeof row.d === 'number' ? row.d : null;
                const fNum = typeof row.f === 'number' ? row.f : null;
                const fmt = (n: number) =>
                  (row.dec > 0 ? n.toFixed(row.dec) : String(Math.round(n))) +
                  (row.unit ? ` ${row.unit}` : '');
                return (
                  <tr key={row.label} className="hover:bg-slate-50/60">
                    <td className="px-4 py-2.5 font-medium text-slate-700">{row.label}</td>
                    <td className="px-4 py-2.5 text-right font-mono font-semibold text-blue-700 tabular-nums">
                      {dNum != null ? fmt(dNum) : '—'}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono font-semibold text-teal-700 tabular-nums">
                      {fNum != null ? fmt(fNum) : '—'}
                    </td>
                    <td className="px-4 py-2.5 hidden sm:table-cell">
                      {dNum != null && fNum != null ? (
                        <CompareBar dVal={dNum} fVal={fNum} max={row.max} />
                      ) : (
                        <span className="text-slate-300">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Mechanistic Pathway Summary */}
      {affectedEnzymes.length > 0 && (
        <div className="border border-slate-200 rounded-lg p-4 bg-slate-50">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-800 flex items-center gap-1.5">
              <ShieldAlert className="w-4 h-4 text-amber-700" />
              CYP450 Reference Pathway Note
            </h4>
            <span className="font-mono text-xs font-semibold px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-700">
              {primaryEnzyme}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs mb-3 p-2.5 rounded-md bg-white border border-slate-200">
            <span className="font-semibold text-teal-700 capitalize">{foodName}</span>
            <ArrowRight className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
            <span className="font-mono font-semibold text-slate-800">{primaryEnzyme}</span>
            <ArrowRight className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
            <span className="font-semibold text-blue-700 capitalize">{drugName}</span>
            <ArrowRight className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
            <span className="font-semibold text-zinc-800">{severityLabel}</span>
          </div>

          {mechanismDescription && (
            <p className="text-xs text-slate-600 leading-relaxed">{mechanismDescription}</p>
          )}
        </div>
      )}

      {affectedEnzymes.length === 0 && (
        <div className="border border-stone-200 rounded-lg p-4 bg-stone-50 flex items-start gap-2.5">
          <ShieldCheck className="w-4 h-4 text-stone-600 flex-shrink-0 mt-0.5" />
          <p className="text-xs text-stone-700 leading-relaxed">
            No curated CYP450 isoform rule matches{' '}
            <span className="font-semibold capitalize">{drugName}</span> and{' '}
            <span className="font-semibold capitalize">{foodName}</span>. The XGBoost interaction
            prediction ({severityLabel}) is computed independently from the 18 RDKit MOE chemical
            descriptors.
          </p>
        </div>
      )}
    </div>
  );
}

export const MolecularInteractionViewer = MolecularComparisonPanel;
export default MolecularComparisonPanel;
