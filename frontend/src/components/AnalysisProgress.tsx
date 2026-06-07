import { useState, useEffect, useRef } from 'react';
import { Loader2, CheckCircle2, XCircle, Globe, Bot, Search, Terminal } from 'lucide-react';
import { getResults, createProgressStream } from '../api';
import { AnalysisProgress as ProgressType, KeywordResult, LogEntry } from '../types';

interface Props {
  jobId: string;
  onComplete: (results: KeywordResult[]) => void;
  onLogsUpdate?: (logs: LogEntry[]) => void;
}

const LOG_COLORS: Record<string, string> = {
  info: 'text-blue-400',
  warn: 'text-yellow-400',
  error: 'text-red-400',
  success: 'text-green-400',
};

const LOG_BADGES: Record<string, string> = {
  info: 'bg-blue-500/20 text-blue-400',
  warn: 'bg-yellow-500/20 text-yellow-400',
  error: 'bg-red-500/20 text-red-400',
  success: 'bg-green-500/20 text-green-400',
};

export default function AnalysisProgress({ jobId, onComplete, onLogsUpdate }: Props) {
  const [progress, setProgress] = useState<ProgressType>({
    status: 'starting',
    progress: 0,
    total: 0,
    current_keyword: '',
    current_step: 'Iniciando...',
    error: null,
    has_results: false,
  });
  const [allLogs, setAllLogs] = useState<LogEntry[]>([]);
  const [filter, setFilter] = useState<string>('all');
  const eventSourceRef = useRef<EventSource | null>(null);
  const logsEndRef = useRef<HTMLDivElement>(null);
  const autoScrollRef = useRef(true);
  const logsContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const es = createProgressStream(jobId);
    eventSourceRef.current = es;

    es.addEventListener('progress', (event: MessageEvent) => {
      const data = JSON.parse(event.data);
      setProgress(data);

      if (data.logs && data.logs.length > 0) {
        setAllLogs(prev => {
          const existingKeys = new Set(prev.map((l: LogEntry) => `${l.time}-${l.message}`));
          const newLogs = data.logs.filter((l: LogEntry) => !existingKeys.has(`${l.time}-${l.message}`));
          if (newLogs.length === 0) return prev;
          const updated = [...prev, ...newLogs].slice(-200);
          onLogsUpdate?.(updated);
          return updated;
        });
      }

      if (data.status === 'completed') {
        es.close();
        fetchResults();
      } else if (data.status === 'error') {
        es.close();
      }
    });

    es.onerror = () => {
      es.close();
    };

    return () => {
      es.close();
    };
  }, [jobId]);

  useEffect(() => {
    if (autoScrollRef.current) {
      logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [allLogs]);

  const handleScroll = () => {
    const el = logsContainerRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
    autoScrollRef.current = atBottom;
  };

  const fetchResults = async () => {
    try {
      const data = await getResults(jobId);
      onComplete(data.results);
    } catch (err) {
      console.error('Error fetching results:', err);
    }
  };

  const percentage = progress.total > 0
    ? Math.round((progress.progress / progress.total) * 100)
    : 0;

  const getStepIcon = (step: string) => {
    if (step.includes('Serper') || step.includes('Google') || step.includes('SERP')) return <Search className="w-4 h-4" />;
    if (step.includes('Scrape')) return <Globe className="w-4 h-4" />;
    if (step.includes('IA') || step.includes('analizando')) return <Bot className="w-4 h-4" />;
    return <Loader2 className="w-4 h-4 animate-spin" />;
  };

  const filteredLogs = filter === 'all' ? allLogs : allLogs.filter(l => l.level === filter);

  const errorCount = allLogs.filter(l => l.level === 'error').length;
  const warnCount = allLogs.filter(l => l.level === 'warn').length;

  return (
    <div className="max-w-4xl mx-auto">
      <div className="bg-white rounded-2xl border border-gray-200 shadow-sm overflow-hidden">
        {/* Status header */}
        <div className="px-6 py-5 border-b border-gray-100">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              {progress.status === 'error' ? (
                <XCircle className="w-6 h-6 text-red-500" />
              ) : progress.status === 'completed' ? (
                <CheckCircle2 className="w-6 h-6 text-green-500" />
              ) : (
                <Loader2 className="w-6 h-6 text-brand-600 animate-spin" />
              )}
              <div>
                <h3 className="font-semibold text-gray-900">
                  {progress.status === 'completed' ? 'Análisis completado' :
                   progress.status === 'error' ? 'Error en el análisis' :
                   'Analizando keywords...'}
                </h3>
                <p className="text-sm text-gray-500">
                  {progress.progress} de {progress.total} keywords procesadas
                </p>
              </div>
            </div>
            <span className="text-2xl font-bold text-brand-600">{percentage}%</span>
          </div>

          {/* Progress bar */}
          <div className="w-full h-3 bg-gray-100 rounded-full overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-500 ease-out ${
                progress.status === 'error' ? 'bg-red-500' :
                progress.status === 'completed' ? 'bg-green-500' :
                'bg-brand-500'
              }`}
              style={{ width: `${percentage}%` }}
            />
          </div>
        </div>

        {/* Current step */}
        {progress.current_keyword && progress.status === 'analyzing' && (
          <div className="px-6 py-4 bg-brand-50/50 border-b border-gray-100">
            <div className="flex items-center gap-3">
              {getStepIcon(progress.current_step)}
              <div>
                <p className="text-sm font-medium text-gray-900">
                  Keyword: <span className="text-brand-700">{progress.current_keyword}</span>
                </p>
                <p className="text-xs text-gray-600">{progress.current_step}</p>
              </div>
            </div>
          </div>
        )}

        {/* Error message */}
        {progress.error && (
          <div className="px-6 py-4 bg-red-50 border-b border-red-100">
            <p className="text-sm text-red-700">{progress.error}</p>
          </div>
        )}

        {/* Activity log */}
        <div className="px-6 py-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Terminal className="w-4 h-4 text-gray-400" />
              <p className="text-xs font-medium text-gray-500 uppercase tracking-wide">Logs en tiempo real</p>
            </div>
            <div className="flex items-center gap-1.5">
              {[
                { key: 'all', label: 'Todos', count: allLogs.length },
                { key: 'error', label: 'Errores', count: errorCount },
                { key: 'warn', label: 'Warnings', count: warnCount },
                { key: 'success', label: 'OK', count: allLogs.filter(l => l.level === 'success').length },
              ].map(f => (
                <button
                  key={f.key}
                  onClick={() => setFilter(f.key)}
                  className={`px-2 py-0.5 rounded text-xs font-medium transition-colors ${
                    filter === f.key
                      ? 'bg-gray-700 text-white'
                      : 'bg-gray-100 text-gray-500 hover:bg-gray-200'
                  }`}
                >
                  {f.label}{f.count > 0 ? ` (${f.count})` : ''}
                </button>
              ))}
            </div>
          </div>
          <div
            ref={logsContainerRef}
            onScroll={handleScroll}
            className="h-64 overflow-y-auto bg-gray-950 rounded-xl p-4 font-mono text-xs space-y-0.5"
          >
            {filteredLogs.length === 0 ? (
              <p className="text-gray-600">Esperando inicio del análisis...</p>
            ) : (
              filteredLogs.map((log, i) => (
                <div key={i} className="flex items-start gap-2 py-0.5">
                  <span className="text-gray-600 flex-shrink-0">{log.time}</span>
                  <span className={`px-1.5 py-0 rounded text-[10px] font-bold uppercase flex-shrink-0 ${LOG_BADGES[log.level] || ''}`}>
                    {log.level === 'success' ? 'ok' : log.level}
                  </span>
                  <span className={LOG_COLORS[log.level] || 'text-gray-400'}>{log.message}</span>
                </div>
              ))
            )}
            <div ref={logsEndRef} />
          </div>
        </div>
      </div>
    </div>
  );
}
