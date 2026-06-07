import { useState } from 'react';
import { Play, FileSpreadsheet, AlertTriangle, FlaskConical, Globe } from 'lucide-react';
import { startAnalysis } from '../api';
import { UploadResponse } from '../types';

interface Props {
  data: UploadResponse;
  onStartAnalysis: (jobId: string) => void;
}

export default function KeywordPreview({ data, onStartAnalysis }: Props) {
  const [isStarting, setIsStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [testMode, setTestMode] = useState(false);
  const [testLimit, setTestLimit] = useState(100);
  const [language, setLanguage] = useState('es');
  const [country, setCountry] = useState('es');

  const activeCount = testMode ? Math.min(testLimit, data.total) : data.total;

  const handleStart = async () => {
    setIsStarting(true);
    setError(null);
    try {
      const response = await startAnalysis(data.file_id, {
        limit: testMode ? testLimit : 0,
        language,
        country,
      });
      onStartAnalysis(response.job_id);
    } catch (err: unknown) {
      const errorMsg = err instanceof Error ? err.message : 'Error al iniciar el análisis';
      setError(errorMsg);
      setIsStarting(false);
    }
  };

  const estimatedTime = Math.max(1, Math.ceil(activeCount * 0.5 / 60));

  return (
    <div className="max-w-4xl mx-auto">
      <div className="bg-white rounded-2xl border border-gray-200 shadow-sm overflow-hidden">
        {/* Header */}
        <div className="px-6 py-5 border-b border-gray-100 bg-gray-50/50">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <FileSpreadsheet className="w-5 h-5 text-brand-600" />
              <div>
                <h3 className="font-semibold text-gray-900">Keywords detectadas</h3>
                <p className="text-sm text-gray-500">
                  Columna: <span className="font-medium">{data.keyword_column}</span>
                </p>
              </div>
            </div>
            <div className="text-right">
              <p className="text-2xl font-bold text-brand-600">{data.total}</p>
              <p className="text-xs text-gray-500">keywords</p>
            </div>
          </div>
        </div>

        {/* Keywords list */}
        <div className="px-6 py-4 max-h-80 overflow-y-auto">
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2">
            {data.keywords.map((kw, i) => (
              <div
                key={i}
                className="px-3 py-2 bg-gray-50 rounded-lg text-sm text-gray-700 border border-gray-100 truncate"
                title={kw}
              >
                <span className="text-gray-400 mr-2">{i + 1}.</span>
                {kw}
              </div>
            ))}
          </div>
        </div>

        {/* Language/Country selector */}
        <div className="px-6 py-4 border-t border-gray-100">
          <div className="flex items-center gap-4 flex-wrap">
            <div className="flex items-center gap-2">
              <Globe className="w-4 h-4 text-gray-400" />
              <span className="text-sm text-gray-600">Idioma:</span>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                className="text-sm border border-gray-200 rounded-lg px-2 py-1 bg-white"
              >
                <option value="es">Español</option>
                <option value="en">English</option>
                <option value="pt">Português</option>
                <option value="fr">Français</option>
                <option value="de">Deutsch</option>
                <option value="it">Italiano</option>
              </select>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-sm text-gray-600">País:</span>
              <select
                value={country}
                onChange={(e) => setCountry(e.target.value)}
                className="text-sm border border-gray-200 rounded-lg px-2 py-1 bg-white"
              >
                <option value="es">España</option>
                <option value="mx">México</option>
                <option value="ar">Argentina</option>
                <option value="co">Colombia</option>
                <option value="cl">Chile</option>
                <option value="pe">Perú</option>
                <option value="us">Estados Unidos</option>
                <option value="gb">Reino Unido</option>
                <option value="br">Brasil</option>
                <option value="fr">Francia</option>
                <option value="de">Alemania</option>
                <option value="it">Italia</option>
              </select>
            </div>
          </div>
        </div>

        {/* Test mode toggle */}
        <div className="px-6 py-4 border-t border-gray-100">
          <div className="flex items-center justify-between">
            <label className="flex items-center gap-3 cursor-pointer select-none">
              <div
                onClick={() => setTestMode(!testMode)}
                className={`relative w-11 h-6 rounded-full transition-colors ${
                  testMode ? 'bg-amber-500' : 'bg-gray-300'
                }`}
              >
                <div
                  className={`absolute top-0.5 left-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform ${
                    testMode ? 'translate-x-5' : ''
                  }`}
                />
              </div>
              <div className="flex items-center gap-2">
                <FlaskConical className={`w-4 h-4 ${testMode ? 'text-amber-600' : 'text-gray-400'}`} />
                <span className={`text-sm font-medium ${testMode ? 'text-amber-700' : 'text-gray-600'}`}>
                  Modo prueba
                </span>
              </div>
            </label>
            {testMode && (
              <div className="flex items-center gap-2">
                <span className="text-sm text-gray-500">Procesar primeras</span>
                <select
                  value={testLimit}
                  onChange={(e) => setTestLimit(Number(e.target.value))}
                  className="text-sm border border-amber-300 bg-amber-50 rounded-lg px-2 py-1 font-medium text-amber-800"
                >
                  <option value={10}>10</option>
                  <option value={25}>25</option>
                  <option value={50}>50</option>
                  <option value={100}>100</option>
                  <option value={200}>200</option>
                </select>
                <span className="text-sm text-gray-500">de {data.total} keywords</span>
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-5 border-t border-gray-100 bg-gray-50/50">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm text-gray-600">
              <AlertTriangle className="w-4 h-4 text-amber-500" />
              <span>
                Tiempo estimado: <strong>~{estimatedTime} min</strong>
                {' '}({activeCount} keywords · procesamiento concurrente)
              </span>
            </div>
            <button
              onClick={handleStart}
              disabled={isStarting}
              className={`flex items-center gap-2 px-6 py-2.5 text-white rounded-xl font-medium
                transition-colors disabled:opacity-50 disabled:cursor-not-allowed shadow-sm ${
                  testMode
                    ? 'bg-amber-500 hover:bg-amber-600'
                    : 'bg-brand-600 hover:bg-brand-700'
                }`}
            >
              <Play className="w-4 h-4" />
              {isStarting ? 'Iniciando...' : testMode ? `Probar con ${activeCount} keywords` : 'Iniciar Análisis SEO'}
            </button>
          </div>
          {error && (
            <p className="mt-3 text-sm text-red-600">{error}</p>
          )}
        </div>
      </div>

      {/* Workflow explanation */}
      <div className="mt-6 bg-white rounded-xl border border-gray-200 p-6">
        <h4 className="font-semibold text-gray-900 mb-3">El análisis ejecutará este workflow por cada keyword:</h4>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="flex items-start gap-3">
            <div className="w-7 h-7 rounded-full bg-brand-100 flex items-center justify-center flex-shrink-0 mt-0.5">
              <span className="text-xs font-bold text-brand-700">1</span>
            </div>
            <div>
              <p className="text-sm font-medium text-gray-900">SERP Analysis</p>
              <p className="text-xs text-gray-500">Buscar en Google via Serper.dev y obtener top 10 resultados</p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <div className="w-7 h-7 rounded-full bg-brand-100 flex items-center justify-center flex-shrink-0 mt-0.5">
              <span className="text-xs font-bold text-brand-700">2</span>
            </div>
            <div>
              <p className="text-sm font-medium text-gray-900">Web Scraping</p>
              <p className="text-xs text-gray-500">Scrapear H1, H2s e intro de los top 3 resultados</p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <div className="w-7 h-7 rounded-full bg-brand-100 flex items-center justify-center flex-shrink-0 mt-0.5">
              <span className="text-xs font-bold text-brand-700">3</span>
            </div>
            <div>
              <p className="text-sm font-medium text-gray-900">AI Classification</p>
              <p className="text-xs text-gray-500">Clasificar intención con LLM usando evidencia real</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
