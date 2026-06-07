import { useState, useEffect, useRef } from 'react';
import { Terminal, X, Minimize2, Maximize2, ChevronDown } from 'lucide-react';
import { getAnalysisLogs } from '../api';
import { LogEntry } from '../types';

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

interface Props {
  jobId: string;
  liveLogs?: LogEntry[];
  isLive?: boolean;
}

export default function LogPanel({ jobId, liveLogs, isLive }: Props) {
  const [open, setOpen] = useState(false);
  const [minimized, setMinimized] = useState(false);
  const [logs, setLogs] = useState<LogEntry[]>([]);
  const [filter, setFilter] = useState<string>('all');
  const [loading, setLoading] = useState(false);
  const logsEndRef = useRef<HTMLDivElement>(null);
  const autoScrollRef = useRef(true);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (isLive && liveLogs) {
      setLogs(liveLogs);
    }
  }, [liveLogs, isLive]);

  useEffect(() => {
    if (!isLive && open && jobId) {
      setLoading(true);
      getAnalysisLogs(jobId)
        .then(data => setLogs(data.logs || []))
        .catch(() => setLogs([]))
        .finally(() => setLoading(false));
    }
  }, [jobId, open, isLive]);

  useEffect(() => {
    if (autoScrollRef.current && open && !minimized) {
      logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [logs, open, minimized]);

  const handleScroll = () => {
    const el = containerRef.current;
    if (!el) return;
    const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
    autoScrollRef.current = atBottom;
  };

  const filteredLogs = filter === 'all' ? logs : logs.filter(l => l.level === filter);
  const errorCount = logs.filter(l => l.level === 'error').length;
  const warnCount = logs.filter(l => l.level === 'warn').length;

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="fixed bottom-4 right-4 z-50 flex items-center gap-2 px-4 py-2.5 bg-gray-900 text-white rounded-xl shadow-lg hover:bg-gray-800 transition-all group"
      >
        <Terminal className="w-4 h-4 text-green-400" />
        <span className="text-sm font-medium">Logs</span>
        {isLive && (
          <span className="w-2 h-2 rounded-full bg-green-400 animate-pulse" />
        )}
        {errorCount > 0 && (
          <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-red-500/20 text-red-400">
            {errorCount}
          </span>
        )}
      </button>
    );
  }

  if (minimized) {
    return (
      <div className="fixed bottom-4 right-4 z-50 bg-gray-900 rounded-xl shadow-2xl border border-gray-700 w-72">
        <div className="flex items-center justify-between px-3 py-2">
          <div className="flex items-center gap-2">
            <Terminal className="w-3.5 h-3.5 text-green-400" />
            <span className="text-xs font-medium text-white">Logs</span>
            {isLive && <span className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />}
          </div>
          <div className="flex items-center gap-1">
            <button onClick={() => setMinimized(false)} className="p-1 hover:bg-gray-700 rounded text-gray-400 hover:text-white transition-colors">
              <Maximize2 className="w-3 h-3" />
            </button>
            <button onClick={() => setOpen(false)} className="p-1 hover:bg-gray-700 rounded text-gray-400 hover:text-white transition-colors">
              <X className="w-3 h-3" />
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed bottom-4 right-4 z-50 bg-gray-950 rounded-xl shadow-2xl border border-gray-700 w-[520px] max-w-[calc(100vw-2rem)] flex flex-col"
      style={{ maxHeight: '360px' }}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2.5 border-b border-gray-800 flex-shrink-0">
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-green-400" />
          <span className="text-sm font-medium text-white">Logs</span>
          {isLive && (
            <span className="flex items-center gap-1 text-[10px] text-green-400 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
              EN VIVO
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          <button onClick={() => setMinimized(true)} className="p-1 hover:bg-gray-800 rounded text-gray-400 hover:text-white transition-colors">
            <Minimize2 className="w-3.5 h-3.5" />
          </button>
          <button onClick={() => setOpen(false)} className="p-1 hover:bg-gray-800 rounded text-gray-400 hover:text-white transition-colors">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="flex items-center gap-1.5 px-4 py-2 border-b border-gray-800 flex-shrink-0">
        {[
          { key: 'all', label: 'Todos', count: logs.length },
          { key: 'error', label: 'Errores', count: errorCount },
          { key: 'warn', label: 'Warnings', count: warnCount },
          { key: 'success', label: 'OK', count: logs.filter(l => l.level === 'success').length },
        ].map(f => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`px-2 py-0.5 rounded text-[10px] font-medium transition-colors ${
              filter === f.key
                ? 'bg-gray-700 text-white'
                : 'bg-gray-800 text-gray-500 hover:text-gray-300'
            }`}
          >
            {f.label}{f.count > 0 ? ` (${f.count})` : ''}
          </button>
        ))}
      </div>

      {/* Log content */}
      <div
        ref={containerRef}
        onScroll={handleScroll}
        className="flex-1 overflow-y-auto p-3 font-mono text-[11px] space-y-0.5 min-h-0"
      >
        {loading ? (
          <p className="text-gray-600 text-center py-4">Cargando logs...</p>
        ) : filteredLogs.length === 0 ? (
          <p className="text-gray-600 text-center py-4">Sin logs disponibles</p>
        ) : (
          filteredLogs.map((log, i) => (
            <div key={i} className="flex items-start gap-2 py-0.5">
              <span className="text-gray-600 flex-shrink-0">{log.time}</span>
              <span className={`px-1 py-0 rounded text-[9px] font-bold uppercase flex-shrink-0 ${LOG_BADGES[log.level] || ''}`}>
                {log.level === 'success' ? 'ok' : log.level}
              </span>
              <span className={`break-all ${LOG_COLORS[log.level] || 'text-gray-400'}`}>{log.message}</span>
            </div>
          ))
        )}
        <div ref={logsEndRef} />
      </div>

      {/* Scroll to bottom button */}
      {!autoScrollRef.current && logs.length > 10 && (
        <button
          onClick={() => {
            logsEndRef.current?.scrollIntoView({ behavior: 'smooth' });
            autoScrollRef.current = true;
          }}
          className="absolute bottom-14 right-4 p-1.5 bg-gray-800 rounded-full text-gray-400 hover:text-white shadow-lg border border-gray-700"
        >
          <ChevronDown className="w-3.5 h-3.5" />
        </button>
      )}
    </div>
  );
}
