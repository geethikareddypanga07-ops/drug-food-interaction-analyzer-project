import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, ArrowUpRight, Pill, Leaf, Dna } from 'lucide-react';
import AppShell from '../components/layout/AppShell';
import { analysisService, cypService } from '../services/api';
import { useDebounce } from '../hooks/useDebounce';

type ExplorerTab = 'drugs' | 'foods' | 'enzymes';

export default function ExplorerPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState<ExplorerTab>('drugs');
  const [query, setQuery] = useState('');
  const debouncedQuery = useDebounce(query, 200);

  const [drugs, setDrugs] = useState<any[]>([]);
  const [foods, setFoods] = useState<any[]>([]);
  const [enzymes, setEnzymes] = useState<any[]>([]);
  const [selectedEnzyme, setSelectedEnzyme] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (tab === 'drugs') {
      setLoading(true);
      analysisService
        .searchDrugs(debouncedQuery)
        .then(setDrugs)
        .catch(() => setDrugs([]))
        .finally(() => setLoading(false));
    } else if (tab === 'foods') {
      setLoading(true);
      analysisService
        .searchFoods(debouncedQuery)
        .then(setFoods)
        .catch(() => setFoods([]))
        .finally(() => setLoading(false));
    }
  }, [tab, debouncedQuery]);

  useEffect(() => {
    if (tab === 'enzymes' && enzymes.length === 0) {
      setLoading(true);
      cypService
        .getAllEnzymes()
        .then((list) => {
          const arr = Array.isArray(list) ? list : [];
          setEnzymes(arr);
          if (arr.length > 0 && !selectedEnzyme) {
            loadEnzymeDetail(arr[0].symbol);
          }
        })
        .catch(() => setEnzymes([]))
        .finally(() => setLoading(false));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  const loadEnzymeDetail = async (symbol: string) => {
    try {
      const detail = await cypService.getEnzymeDetail(symbol);
      setSelectedEnzyme(detail);
    } catch {
      setSelectedEnzyme(null);
    }
  };

  return (
    <AppShell>
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-6">
          <div>
            <h1 className="font-display text-2xl font-bold text-zinc-900 tracking-tight">
              Compound &amp; Enzyme Explorer
            </h1>
            <p className="text-sm text-stone-600 mt-0.5">
              Browse indexed pharmaceuticals, dietary bioactives, and Cytochrome P450 metabolic enzymes.
            </p>
          </div>
        </div>

        {/* Controls Bar */}
        <div className="studio-panel p-4 mb-6 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-1 bg-stone-100 p-1 rounded-lg self-start">
            {(
              [
                { id: 'drugs', label: 'Drugs', icon: Pill },
                { id: 'foods', label: 'Foods & Bioactives', icon: Leaf },
                { id: 'enzymes', label: 'CYP450 Enzymes', icon: Dna },
              ] as const
            ).map((item) => {
              const Icon = item.icon;
              return (
                <button
                  type="button"
                  key={item.id}
                  onClick={() => {
                    setTab(item.id);
                    setQuery('');
                  }}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-semibold transition-colors ${
                    tab === item.id
                      ? 'bg-white text-zinc-900 shadow-sm'
                      : 'text-stone-600 hover:text-zinc-900'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5 text-teal-700" />
                  {item.label}
                </button>
              );
            })}
          </div>

          {tab !== 'enzymes' && (
            <div className="relative w-full sm:w-72">
              <Search className="w-4 h-4 text-stone-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={
                  tab === 'drugs'
                    ? 'Search drugs by name or class...'
                    : 'Search foods or bioactives...'
                }
                className="studio-input pl-9 py-2 text-xs"
              />
            </div>
          )}
        </div>

        {/* DRUGS TAB */}
        {tab === 'drugs' && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {loading ? (
              <div className="col-span-full studio-panel p-10 text-center text-sm text-stone-500">
                Searching pharmaceutical registry...
              </div>
            ) : drugs.length === 0 ? (
              <div className="col-span-full studio-panel p-10 text-center text-sm text-stone-500">
                No matching drugs found.
              </div>
            ) : (
              drugs.map((d) => (
                <div key={d.name} className="studio-panel p-5 flex flex-col justify-between">
                  <div>
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <h2 className="font-display text-base font-bold text-zinc-900 capitalize">
                        {d.name}
                      </h2>
                      <span className="font-mono text-[11px] px-2 py-0.5 rounded bg-stone-100 text-stone-600 border border-stone-200">
                        {d.identifier || 'Indexed'}
                      </span>
                    </div>
                    <p className="text-xs font-medium text-teal-800 mb-1">
                      {d.drug_class || d.generic_name || 'Pharmaceutical Agent'}
                    </p>
                    {d.data_source && (
                      <p className="text-[11px] text-stone-500 mb-3">Source: {d.data_source}</p>
                    )}

                    {d.relevant_enzymes?.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 mb-3">
                        {d.relevant_enzymes.map((enz: string) => (
                          <span
                            key={enz}
                            className="font-mono text-[11px] px-2 py-0.5 rounded bg-sky-50 text-sky-800 border border-sky-200"
                          >
                            {enz}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="pt-3 border-t border-stone-100 flex justify-end">
                    <button
                      type="button"
                      onClick={() => navigate(`/?drug=${encodeURIComponent(d.name)}&food=Grapefruit`)}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline"
                    >
                      Screen with Grapefruit
                      <ArrowUpRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* FOODS TAB */}
        {tab === 'foods' && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {loading ? (
              <div className="col-span-full studio-panel p-10 text-center text-sm text-stone-500">
                Searching dietary compound catalog...
              </div>
            ) : foods.length === 0 ? (
              <div className="col-span-full studio-panel p-10 text-center text-sm text-stone-500">
                No matching foods or bioactives found.
              </div>
            ) : (
              foods.map((f) => (
                <div key={f.name} className="studio-panel p-5 flex flex-col justify-between">
                  <div>
                    <div className="flex items-start justify-between gap-2 mb-1.5">
                      <h2 className="font-display text-base font-bold text-zinc-900 capitalize">
                        {f.name}
                      </h2>
                      <span
                        className={`font-mono text-[10px] px-2 py-0.5 rounded border flex-shrink-0 ${
                          f.kind === 'whole_food'
                            ? 'bg-sky-50 text-sky-800 border-sky-200'
                            : 'bg-teal-50 text-teal-800 border-teal-200'
                        }`}
                      >
                        {f.kind === 'whole_food' ? 'Whole Food' : 'Compound'}
                      </span>
                    </div>
                    <p className="text-xs font-medium text-teal-800 mb-1">
                      {f.compound || f.chemical_class || 'Dietary Bioactive'}
                    </p>
                    {f.data_source && (
                      <p className="text-[11px] text-stone-500 mb-2">
                        Source: {f.data_source}
                        {f.source_id ? ` · ${f.source_id}` : ''}
                      </p>
                    )}
                    {f.description && (
                      <p className="text-xs text-stone-600 leading-relaxed mb-3 line-clamp-2">
                        {f.description}
                      </p>
                    )}
                    {f.molecular_weight && (
                      <p className="font-mono text-[11px] text-stone-500 mb-3">
                        MW: {f.molecular_weight} g/mol
                      </p>
                    )}
                  </div>

                  <div className="pt-3 border-t border-stone-100 flex justify-end">
                    <button
                      type="button"
                      onClick={() => navigate(`/?drug=Simvastatin&food=${encodeURIComponent(f.name)}`)}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:underline"
                    >
                      Screen with Simvastatin
                      <ArrowUpRight className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* ENZYMES TAB */}
        {tab === 'enzymes' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <div className="lg:col-span-4 space-y-2">
              {enzymes.map((enz) => {
                const active = selectedEnzyme?.symbol === enz.symbol;
                return (
                  <button
                    type="button"
                    key={enz.symbol}
                    onClick={() => loadEnzymeDetail(enz.symbol)}
                    className={`w-full text-left p-4 rounded-xl border transition-all ${
                      active
                        ? 'bg-gray-900 text-white border-gray-900'
                        : 'bg-white border-stone-200 hover:border-teal-600/50 text-zinc-900'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-mono text-sm font-bold">{enz.symbol}</span>
                      <span
                        className={`text-[11px] ${
                          active ? 'text-teal-300' : 'text-stone-500'
                        }`}
                      >
                        {enz.hepatic_abundance || 'Hepatic'}
                      </span>
                    </div>
                    <p className={`text-xs ${active ? 'text-gray-300' : 'text-stone-600'}`}>
                      {enz.name}
                    </p>
                  </button>
                );
              })}
            </div>

            <div className="lg:col-span-8">
              {selectedEnzyme ? (
                <div className="studio-panel p-6 space-y-5">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <span className="font-mono text-lg font-bold text-teal-800">
                        {selectedEnzyme.symbol}
                      </span>
                      <span className="text-sm text-stone-500">·</span>
                      <span className="font-display text-lg font-bold text-zinc-900">
                        {selectedEnzyme.name}
                      </span>
                    </div>
                    <p className="text-sm text-stone-600 leading-relaxed mt-2">
                      {selectedEnzyme.description}
                    </p>
                  </div>

                  {selectedEnzyme.clinical_significance && (
                    <div className="p-4 rounded-lg bg-stone-50 border border-stone-200">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-stone-500 mb-1">
                        Clinical Significance
                      </h3>
                      <p className="text-xs text-zinc-800 leading-relaxed">
                        {selectedEnzyme.clinical_significance}
                      </p>
                    </div>
                  )}

                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                    <div>
                      <h4 className="text-xs font-semibold text-sky-800 mb-2">
                        Key Drug Substrates
                      </h4>
                      <div className="flex flex-wrap gap-1.5">
                        {(selectedEnzyme.substrates || []).map((s: string) => (
                          <span
                            key={s}
                            className="text-xs px-2 py-1 rounded bg-sky-50 text-sky-900 border border-sky-200 capitalize"
                          >
                            {s}
                          </span>
                        ))}
                      </div>
                    </div>

                    <div>
                      <h4 className="text-xs font-semibold text-rose-800 mb-2">
                        Dietary Inhibitors
                      </h4>
                      <div className="flex flex-wrap gap-1.5">
                        {(selectedEnzyme.inhibitors || []).map((s: string) => (
                          <span
                            key={s}
                            className="text-xs px-2 py-1 rounded bg-rose-50 text-rose-900 border border-rose-200 capitalize"
                          >
                            {s}
                          </span>
                        ))}
                      </div>
                    </div>

                    <div>
                      <h4 className="text-xs font-semibold text-amber-800 mb-2">
                        Inducers
                      </h4>
                      <div className="flex flex-wrap gap-1.5">
                        {(selectedEnzyme.inducers || []).map((s: string) => (
                          <span
                            key={s}
                            className="text-xs px-2 py-1 rounded bg-amber-50 text-amber-900 border border-amber-200 capitalize"
                          >
                            {s}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="studio-panel p-10 text-center text-sm text-stone-500">
                  {loading ? 'Loading CYP450 catalog...' : 'Select an enzyme to view substrates and inhibitors.'}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
