import { useState, useMemo, useCallback } from 'react';
import { Download, Table, LayoutGrid, Filter, X, ChevronDown, ChevronUp } from 'lucide-react';
import { getDownloadUrl } from '../api';
import { KeywordResult } from '../types';
import SerpSidebar from './SerpSidebar';

interface Props {
  results: KeywordResult[];
  jobId: string;
  onReset: () => void;
}

type ViewMode = 'table' | 'clusters';

const INTENT_COLORS: Record<string, string> = {
  'Informacional': 'bg-blue-100 text-blue-800',
  'Navegacional': 'bg-purple-100 text-purple-800',
  'Transaccional': 'bg-green-100 text-green-800',
  'Comercial': 'bg-amber-100 text-amber-800',
};

const VERB_COLORS: Record<string, string> = {
  'Asking': 'bg-cyan-100 text-cyan-800',
  'Doing': 'bg-orange-100 text-orange-800',
  'Expressing': 'bg-pink-100 text-pink-800',
};

const TIPO_COLORS: Record<string, string> = {
  'Sección del Pilar': 'bg-indigo-100 text-indigo-800',
  'Satélite (Blog)': 'bg-teal-100 text-teal-800',
};

export default function ResultsView({ results, jobId, onReset }: Props) {
  const [viewMode, setViewMode] = useState<ViewMode>('table');
  const [filterCluster, setFilterCluster] = useState<string>('all');
  const [filterVerb, setFilterVerb] = useState<string>('all');
  const [filterPilar, setFilterPilar] = useState<string>('all');
  const [filterIntent, setFilterIntent] = useState<string>('all');
  const [filterTipo, setFilterTipo] = useState<string>('all');
  const [filterPublico, setFilterPublico] = useState<string>('all');
  const [volMin, setVolMin] = useState<string>('');
  const [volMax, setVolMax] = useState<string>('');
  const [cpcMin, setCpcMin] = useState<string>('');
  const [cpcMax, setCpcMax] = useState<string>('');
  const [showAdvanced, setShowAdvanced] = useState<boolean>(false);
  const [showVolDropdown, setShowVolDropdown] = useState<boolean>(false);
  const [showCpcDropdown, setShowCpcDropdown] = useState<boolean>(false);
  const [selectedKeyword, setSelectedKeyword] = useState<string | null>(null);

  const clusters = useMemo(() => {
    const unique = [...new Set(results.map(r => r.cluster_semantico))];
    return unique.sort();
  }, [results]);

  const verbs = useMemo(() => {
    return [...new Set(results.map(r => r.verbo_accion))];
  }, [results]);

  const pilares = useMemo(() => {
    const unique = [...new Set(results.map(r => r.pagina_pilar).filter(Boolean))];
    return unique.sort();
  }, [results]);

  const intents = useMemo(() => {
    return [...new Set(results.map(r => r.intencion_clasica).filter(Boolean))].sort();
  }, [results]);

  const tipos = useMemo(() => {
    return [...new Set(results.map(r => r.tipo_contenido).filter(Boolean))].sort();
  }, [results]);

  const publicos = useMemo(() => {
    return [...new Set(results.map(r => r.publico_objetivo).filter(Boolean))].sort();
  }, [results]);

  const hasVolumeData = useMemo(() => {
    return results.some(r => r.volumen !== '' && r.volumen != null && Number(r.volumen) > 0);
  }, [results]);

  const hasCpcData = useMemo(() => {
    return results.some(r => r.cpc !== '' && r.cpc != null && Number(r.cpc) > 0);
  }, [results]);

  const activeFilterCount = useMemo(() => {
    let count = 0;
    if (filterCluster !== 'all') count++;
    if (filterVerb !== 'all') count++;
    if (filterPilar !== 'all') count++;
    if (filterIntent !== 'all') count++;
    if (filterTipo !== 'all') count++;
    if (filterPublico !== 'all') count++;
    if (volMin) count++;
    if (volMax) count++;
    if (cpcMin) count++;
    if (cpcMax) count++;
    return count;
  }, [filterCluster, filterVerb, filterPilar, filterIntent, filterTipo, filterPublico, volMin, volMax, cpcMin, cpcMax]);

  const clearAllFilters = useCallback(() => {
    setFilterCluster('all');
    setFilterVerb('all');
    setFilterPilar('all');
    setFilterIntent('all');
    setFilterTipo('all');
    setFilterPublico('all');
    setVolMin('');
    setVolMax('');
    setCpcMin('');
    setCpcMax('');
  }, []);

  const filteredResults = useMemo(() => {
    return results.filter(r => {
      if (filterCluster !== 'all' && r.cluster_semantico !== filterCluster) return false;
      if (filterVerb !== 'all' && r.verbo_accion !== filterVerb) return false;
      if (filterPilar !== 'all' && r.pagina_pilar !== filterPilar) return false;
      if (filterIntent !== 'all' && r.intencion_clasica !== filterIntent) return false;
      if (filterTipo !== 'all' && r.tipo_contenido !== filterTipo) return false;
      if (filterPublico !== 'all' && r.publico_objetivo !== filterPublico) return false;
      if (volMin) {
        const v = Number(r.volumen) || 0;
        if (v < Number(volMin)) return false;
      }
      if (volMax) {
        const v = Number(r.volumen) || 0;
        if (v > Number(volMax)) return false;
      }
      if (cpcMin) {
        const c = Number(r.cpc) || 0;
        if (c < Number(cpcMin)) return false;
      }
      if (cpcMax) {
        const c = Number(r.cpc) || 0;
        if (c > Number(cpcMax)) return false;
      }
      return true;
    });
  }, [results, filterCluster, filterVerb, filterPilar, filterIntent, filterTipo, filterPublico, volMin, volMax, cpcMin, cpcMax]);

  const pilarGroups = useMemo(() => {
    const groups: Record<string, Record<string, KeywordResult[]>> = {};
    filteredResults.forEach(r => {
      const pilar = r.pagina_pilar || 'Sin clasificar';
      const cluster = r.cluster_semantico || 'Sin clúster';
      if (!groups[pilar]) groups[pilar] = {};
      if (!groups[pilar][cluster]) groups[pilar][cluster] = [];
      groups[pilar][cluster].push(r);
    });
    return groups;
  }, [filteredResults]);

  return (
    <div className="max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Resultados del Análisis</h2>
          <p className="text-sm text-gray-500 mt-1">
            {results.length} keywords analizadas · {pilares.length} pilares · {clusters.length} clústeres
          </p>
        </div>
        <div className="flex items-center gap-3">
          <a
            href={getDownloadUrl(jobId)}
            className="flex items-center gap-2 px-4 py-2.5 bg-green-600 text-white rounded-xl font-medium
              hover:bg-green-700 transition-colors shadow-sm"
          >
            <Download className="w-4 h-4" />
            Descargar Excel
          </a>
          <button
            onClick={onReset}
            className="px-4 py-2.5 bg-gray-100 text-gray-700 rounded-xl font-medium
              hover:bg-gray-200 transition-colors"
          >
            Nuevo Análisis
          </button>
        </div>
      </div>

      {/* Filters & View Toggle */}
      <div className="mb-6 bg-white rounded-xl border border-gray-200">
        {/* Primary filter row */}
        <div className="flex flex-wrap items-center gap-3 p-4">
          <Filter className="w-4 h-4 text-gray-500" />
          <select
            value={filterPilar}
            onChange={e => setFilterPilar(e.target.value)}
            className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white hover:border-brand-300 transition-colors"
          >
            <option value="all">Todos los pilares</option>
            {pilares.map(p => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
          <select
            value={filterIntent}
            onChange={e => setFilterIntent(e.target.value)}
            className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white hover:border-brand-300 transition-colors"
          >
            <option value="all">Toda intención</option>
            {intents.map(i => (
              <option key={i} value={i}>{i}</option>
            ))}
          </select>
          <select
            value={filterTipo}
            onChange={e => setFilterTipo(e.target.value)}
            className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white hover:border-brand-300 transition-colors"
          >
            <option value="all">Todo tipo</option>
            {tipos.map(t => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <select
            value={filterPublico}
            onChange={e => setFilterPublico(e.target.value)}
            className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white hover:border-brand-300 transition-colors"
          >
            <option value="all">Todo público</option>
            {publicos.map(p => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
          <button
            onClick={() => setShowAdvanced(!showAdvanced)}
            className={`flex items-center gap-1 text-sm px-3 py-1.5 rounded-lg border transition-colors ${
              showAdvanced ? 'border-brand-300 bg-brand-50 text-brand-700' : 'border-gray-200 text-gray-600 hover:border-gray-300'
            }`}
          >
            {showAdvanced ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
            Más filtros
          </button>
          {activeFilterCount > 0 && (
            <button
              onClick={clearAllFilters}
              className="flex items-center gap-1 text-xs px-2.5 py-1 rounded-full bg-red-50 text-red-600 hover:bg-red-100 transition-colors"
            >
              <X className="w-3 h-3" />
              Limpiar ({activeFilterCount})
            </button>
          )}
          <div className="ml-auto flex items-center gap-1 bg-gray-100 rounded-lg p-1">
            <button
              onClick={() => setViewMode('table')}
              className={`p-1.5 rounded-md transition-colors ${viewMode === 'table' ? 'bg-white shadow-sm' : ''}`}
            >
              <Table className="w-4 h-4" />
            </button>
            <button
              onClick={() => setViewMode('clusters')}
              className={`p-1.5 rounded-md transition-colors ${viewMode === 'clusters' ? 'bg-white shadow-sm' : ''}`}
            >
              <LayoutGrid className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Advanced filters row (expandable) */}
        {showAdvanced && (
          <div className="flex flex-wrap items-center gap-4 px-4 pb-4 pt-2 border-t border-gray-100">
            <select
              value={filterCluster}
              onChange={e => setFilterCluster(e.target.value)}
              className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white hover:border-brand-300 transition-colors"
            >
              <option value="all">Todos los clústeres</option>
              {clusters.map(c => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
            <select
              value={filterVerb}
              onChange={e => setFilterVerb(e.target.value)}
              className="text-sm border border-gray-200 rounded-lg px-3 py-1.5 bg-white hover:border-brand-300 transition-colors"
            >
              <option value="all">Todos los verbos</option>
              {verbs.map(v => (
                <option key={v} value={v}>{v}</option>
              ))}
            </select>
            {hasVolumeData && (
              <div className="relative">
                <button
                  onClick={() => { setShowVolDropdown(!showVolDropdown); setShowCpcDropdown(false); }}
                  className={`flex items-center gap-1.5 text-sm border rounded-lg px-3 py-1.5 transition-colors ${
                    volMin || volMax
                      ? 'border-emerald-400 bg-emerald-50 text-emerald-700 font-medium'
                      : 'border-gray-200 text-gray-600 hover:border-emerald-300'
                  }`}
                >
                  <span className="text-xs font-medium">Vol:</span>
                  <span className="text-xs">
                    {volMin || volMax
                      ? `${volMin || '0'}${volMax ? ` – ${volMax}` : '+'}`
                      : 'Cualquiera'}
                  </span>
                  <ChevronDown className="w-3 h-3" />
                </button>
                {showVolDropdown && (
                  <div className="absolute top-full left-0 mt-1 z-[9999] bg-white border border-gray-200 rounded-lg shadow-xl p-2 min-w-[180px]">
                    {[
                      { label: 'Cualquiera', min: '', max: '' },
                      { label: '0 – 10', min: '0', max: '10' },
                      { label: '10 – 100', min: '10', max: '100' },
                      { label: '100 – 1,000', min: '100', max: '1000' },
                      { label: '1,000 – 10,000', min: '1000', max: '10000' },
                      { label: '10,000+', min: '10000', max: '' },
                    ].map(range => {
                      const isActive = volMin === range.min && volMax === range.max;
                      return (
                        <button
                          key={range.label}
                          onClick={() => { setVolMin(range.min); setVolMax(range.max); setShowVolDropdown(false); }}
                          className={`w-full text-left px-3 py-1.5 text-xs rounded-md transition-colors ${
                            isActive ? 'bg-emerald-50 text-emerald-700 font-medium' : 'text-gray-700 hover:bg-gray-50'
                          }`}
                        >
                          {range.label}
                        </button>
                      );
                    })}
                    <div className="border-t border-gray-100 mt-1.5 pt-1.5 flex items-center gap-1.5 px-1">
                      <input
                        type="number"
                        placeholder="Min"
                        value={volMin}
                        onChange={e => setVolMin(e.target.value)}
                        className="w-16 text-xs border border-gray-200 rounded px-2 py-1 focus:border-emerald-400 outline-none"
                      />
                      <span className="text-gray-400 text-xs">–</span>
                      <input
                        type="number"
                        placeholder="Max"
                        value={volMax}
                        onChange={e => setVolMax(e.target.value)}
                        className="w-16 text-xs border border-gray-200 rounded px-2 py-1 focus:border-emerald-400 outline-none"
                      />
                    </div>
                  </div>
                )}
              </div>
            )}
            {hasCpcData && (
              <div className="relative">
                <button
                  onClick={() => { setShowCpcDropdown(!showCpcDropdown); setShowVolDropdown(false); }}
                  className={`flex items-center gap-1.5 text-sm border rounded-lg px-3 py-1.5 transition-colors ${
                    cpcMin || cpcMax
                      ? 'border-violet-400 bg-violet-50 text-violet-700 font-medium'
                      : 'border-gray-200 text-gray-600 hover:border-violet-300'
                  }`}
                >
                  <span className="text-xs font-medium">CPC:</span>
                  <span className="text-xs">
                    {cpcMin || cpcMax
                      ? `$${cpcMin || '0'}${cpcMax ? ` – $${cpcMax}` : '+'}`
                      : 'Cualquiera'}
                  </span>
                  <ChevronDown className="w-3 h-3" />
                </button>
                {showCpcDropdown && (
                  <div className="absolute top-full left-0 mt-1 z-[9999] bg-white border border-gray-200 rounded-lg shadow-xl p-2 min-w-[180px]">
                    {[
                      { label: 'Cualquiera', min: '', max: '' },
                      { label: '$0 – $0.50', min: '0', max: '0.5' },
                      { label: '$0.50 – $1', min: '0.5', max: '1' },
                      { label: '$1 – $3', min: '1', max: '3' },
                      { label: '$3 – $10', min: '3', max: '10' },
                      { label: '$10+', min: '10', max: '' },
                    ].map(range => {
                      const isActive = cpcMin === range.min && cpcMax === range.max;
                      return (
                        <button
                          key={range.label}
                          onClick={() => { setCpcMin(range.min); setCpcMax(range.max); setShowCpcDropdown(false); }}
                          className={`w-full text-left px-3 py-1.5 text-xs rounded-md transition-colors ${
                            isActive ? 'bg-violet-50 text-violet-700 font-medium' : 'text-gray-700 hover:bg-gray-50'
                          }`}
                        >
                          {range.label}
                        </button>
                      );
                    })}
                    <div className="border-t border-gray-100 mt-1.5 pt-1.5 flex items-center gap-1.5 px-1">
                      <input
                        type="number"
                        step="0.01"
                        placeholder="Min"
                        value={cpcMin}
                        onChange={e => setCpcMin(e.target.value)}
                        className="w-16 text-xs border border-gray-200 rounded px-2 py-1 focus:border-violet-400 outline-none"
                      />
                      <span className="text-gray-400 text-xs">–</span>
                      <input
                        type="number"
                        step="0.01"
                        placeholder="Max"
                        value={cpcMax}
                        onChange={e => setCpcMax(e.target.value)}
                        className="w-16 text-xs border border-gray-200 rounded px-2 py-1 focus:border-violet-400 outline-none"
                      />
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Active filter count */}
        {activeFilterCount > 0 && (
          <div className="px-4 pb-3 text-xs text-gray-500">
            Mostrando {filteredResults.length} de {results.length} keywords
          </div>
        )}
      </div>

      {/* Table View */}
      {viewMode === 'table' && (
        <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-gray-50 border-b border-gray-200">
                  <th className="px-4 py-3 text-left font-semibold text-gray-700">Keyword</th>
                  <th className="px-4 py-3 text-right font-semibold text-gray-700">Vol.</th>
                  <th className="px-4 py-3 text-right font-semibold text-gray-700">CPC</th>
                  <th className="px-4 py-3 text-left font-semibold text-gray-700">Página Pilar</th>
                  <th className="px-4 py-3 text-left font-semibold text-gray-700">Tipo</th>
                  <th className="px-4 py-3 text-left font-semibold text-gray-700">Intención</th>
                  <th className="px-4 py-3 text-left font-semibold text-gray-700">Verbo</th>
                  <th className="px-4 py-3 text-left font-semibold text-gray-700">Público</th>
                  <th className="px-4 py-3 text-left font-semibold text-gray-700">Clúster</th>
                  <th className="px-4 py-3 text-left font-semibold text-gray-700">Formato</th>
                  <th className="px-4 py-3 text-left font-semibold text-gray-700">Overlap</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {filteredResults.map((r, i) => (
                  <tr key={i} className="hover:bg-gray-50/50 transition-colors">
                    <td
                      className="px-4 py-3 font-medium text-brand-700 max-w-[200px] truncate cursor-pointer hover:underline"
                      onClick={() => setSelectedKeyword(r.keyword)}
                      title="Click para ver SERP"
                    >
                      {r.keyword}
                    </td>
                    <td className="px-4 py-3 text-right text-gray-600 font-mono text-xs">
                      {r.volumen !== '' && r.volumen != null ? Number(r.volumen).toLocaleString() : '—'}
                    </td>
                    <td className="px-4 py-3 text-right text-gray-600 font-mono text-xs">
                      {r.cpc !== '' && r.cpc != null ? `$${Number(r.cpc).toFixed(2)}` : '—'}
                    </td>
                    <td className="px-4 py-3 text-gray-600 max-w-[150px] truncate" title={r.pagina_pilar}>
                      {r.pagina_pilar}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${
                        TIPO_COLORS[r.tipo_contenido] || 'bg-gray-100 text-gray-700'
                      }`}>
                        {r.tipo_contenido === 'Sección del Pilar' ? 'Pilar' : r.tipo_contenido === 'Satélite (Blog)' ? 'Satélite' : r.tipo_contenido}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${
                        INTENT_COLORS[r.intencion_clasica] || 'bg-gray-100 text-gray-700'
                      }`}>
                        {r.intencion_clasica}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${
                        VERB_COLORS[r.verbo_accion] || 'bg-gray-100 text-gray-700'
                      }`}>
                        {r.verbo_accion}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-gray-600">{r.publico_objetivo}</td>
                    <td className="px-4 py-3 text-gray-600 max-w-[150px] truncate" title={r.cluster_semantico}>
                      {r.cluster_semantico}
                    </td>
                    <td className="px-4 py-3 text-gray-500 text-xs max-w-[150px] truncate" title={r.formato_contenido}>
                      {r.formato_contenido}
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-block px-2 py-0.5 bg-gray-100 rounded text-xs font-mono">
                        G{r.grupo_overlap}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Cluster View — grouped by Pilar → Clúster */}
      {viewMode === 'clusters' && (
        <div className="space-y-6">
          {Object.entries(pilarGroups).map(([pilar, clusterMap]) => {
            const totalKws = Object.values(clusterMap).reduce((sum, kws) => sum + kws.length, 0);
            return (
              <div key={pilar} className="bg-white rounded-xl border border-gray-200 overflow-hidden">
                {/* Pilar header */}
                <div className="px-5 py-4 bg-gradient-to-r from-indigo-50 to-blue-50 border-b border-gray-200">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="font-bold text-gray-900 text-lg">📌 {pilar}</h3>
                      <p className="text-xs text-gray-500 mt-0.5">
                        {totalKws} keywords · {Object.keys(clusterMap).length} clústeres
                      </p>
                    </div>
                    <span className="text-xs px-2 py-1 bg-indigo-100 text-indigo-700 rounded-full font-medium">
                      Pilar
                    </span>
                  </div>
                </div>
                {/* Clusters within pilar */}
                <div className="divide-y divide-gray-100">
                  {Object.entries(clusterMap).map(([cluster, keywords]) => (
                    <div key={cluster} className="px-5 py-3">
                      <div className="flex items-center gap-2 mb-2">
                        <h4 className="font-semibold text-gray-700 text-sm">{cluster}</h4>
                        <span className="text-xs text-gray-400">{keywords.length} kws</span>
                      </div>
                      <div className="space-y-1.5 pl-3">
                        {keywords.map((kw, i) => (
                          <div key={i} className="flex items-center justify-between gap-2 text-sm">
                            <span className="text-gray-700 truncate">{kw.keyword}</span>
                            <div className="flex items-center gap-1.5 flex-shrink-0">
                              {kw.volumen !== '' && kw.volumen != null && (
                                <span className="px-1.5 py-0.5 rounded text-xs font-mono bg-emerald-50 text-emerald-700">
                                  Volumen: {Number(kw.volumen).toLocaleString()}
                                </span>
                              )}
                              {kw.cpc !== '' && kw.cpc != null && (
                                <span className="px-1.5 py-0.5 rounded text-xs font-mono bg-violet-50 text-violet-700">
                                  CPC: ${Number(kw.cpc).toFixed(2)}
                                </span>
                              )}
                              <span className={`px-1.5 py-0.5 rounded text-xs font-medium ${
                                TIPO_COLORS[kw.tipo_contenido] || 'bg-gray-100 text-gray-700'
                              }`}>
                                {kw.tipo_contenido === 'Sección del Pilar' ? 'Pilar' : 'Satélite'}
                              </span>
                              <span className={`px-1.5 py-0.5 rounded text-xs font-medium ${
                                VERB_COLORS[kw.verbo_accion] || 'bg-gray-100 text-gray-700'
                              }`}>
                                {kw.verbo_accion}
                              </span>
                              <span className={`px-1.5 py-0.5 rounded text-xs font-medium ${
                                INTENT_COLORS[kw.intencion_clasica] || 'bg-gray-100 text-gray-700'
                              }`}>
                                {kw.intencion_clasica}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
      {/* SERP Sidebar */}
      {selectedKeyword && (
        <SerpSidebar
          keyword={selectedKeyword}
          jobId={jobId}
          onClose={() => setSelectedKeyword(null)}
        />
      )}
    </div>
  );
}
