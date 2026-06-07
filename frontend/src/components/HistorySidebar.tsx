import { useState, useEffect } from 'react';
import { Clock, Trash2, Pencil, Check, X, FileText, Globe } from 'lucide-react';
import { getHistory, renameHistoryEntry, deleteHistoryEntry } from '../api';
import { HistoryEntry } from '../types';

interface Props {
  onSelect: (analysisId: string) => void;
  currentId?: string;
  refreshKey?: number;
}

export default function HistorySidebar({ onSelect, currentId, refreshKey }: Props) {
  const [entries, setEntries] = useState<HistoryEntry[]>([]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState('');
  const [loading, setLoading] = useState(true);

  const fetchHistory = async () => {
    try {
      const data = await getHistory();
      setEntries(data);
    } catch {
      // empty
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, [refreshKey]);

  const handleRename = async (id: string) => {
    if (!editName.trim()) return;
    try {
      await renameHistoryEntry(id, editName.trim());
      setEditingId(null);
      fetchHistory();
    } catch {
      // empty
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm('¿Eliminar este análisis del historial?')) return;
    try {
      await deleteHistoryEntry(id);
      fetchHistory();
    } catch {
      // empty
    }
  };

  const formatDate = (iso: string) => {
    const d = new Date(iso);
    return d.toLocaleDateString('es-ES', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  };

  return (
    <div className="w-64 border-r border-gray-200 bg-gray-50/50 flex flex-col h-full">
      <div className="px-4 py-3 border-b border-gray-200 bg-white">
        <div className="flex items-center gap-2">
          <Clock className="w-4 h-4 text-gray-400" />
          <span className="text-sm font-semibold text-gray-700">Historial</span>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {loading ? (
          <p className="text-xs text-gray-400 text-center p-4">Cargando...</p>
        ) : entries.length === 0 ? (
          <p className="text-xs text-gray-400 text-center p-4">Sin análisis previos</p>
        ) : (
          entries.map(entry => (
            <div
              key={entry.id}
              className={`group rounded-lg p-2.5 cursor-pointer transition-colors ${
                currentId === entry.id ? 'bg-brand-50 border border-brand-200' : 'hover:bg-white border border-transparent'
              }`}
              onClick={() => onSelect(entry.id)}
            >
              {editingId === entry.id ? (
                <div className="flex items-center gap-1" onClick={e => e.stopPropagation()}>
                  <input
                    type="text"
                    value={editName}
                    onChange={e => setEditName(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && handleRename(entry.id)}
                    className="flex-1 text-xs border border-gray-300 rounded px-2 py-1"
                    autoFocus
                  />
                  <button onClick={() => handleRename(entry.id)} className="p-1 text-green-600 hover:bg-green-50 rounded">
                    <Check className="w-3 h-3" />
                  </button>
                  <button onClick={() => setEditingId(null)} className="p-1 text-gray-400 hover:bg-gray-100 rounded">
                    <X className="w-3 h-3" />
                  </button>
                </div>
              ) : (
                <>
                  <div className="flex items-start justify-between">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <FileText className="w-3.5 h-3.5 text-gray-400 flex-shrink-0" />
                      <span className="text-xs font-medium text-gray-800 truncate">{entry.name}</span>
                    </div>
                    <div className="hidden group-hover:flex items-center gap-0.5 flex-shrink-0" onClick={e => e.stopPropagation()}>
                      <button
                        onClick={() => { setEditingId(entry.id); setEditName(entry.name); }}
                        className="p-1 rounded hover:bg-gray-100"
                      >
                        <Pencil className="w-3 h-3 text-gray-400" />
                      </button>
                      <button
                        onClick={() => handleDelete(entry.id)}
                        className="p-1 rounded hover:bg-red-50"
                      >
                        <Trash2 className="w-3 h-3 text-red-400" />
                      </button>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 mt-1">
                    <span className="text-[10px] text-gray-400">{formatDate(entry.created_at)}</span>
                    <span className="text-[10px] text-gray-400">·</span>
                    <span className="text-[10px] text-gray-500 font-medium">{entry.total_keywords} kws</span>
                    {entry.settings?.country && (
                      <>
                        <span className="text-[10px] text-gray-400">·</span>
                        <span className="text-[10px] text-gray-400 flex items-center gap-0.5">
                          <Globe className="w-2.5 h-2.5" />
                          {entry.settings.country.toUpperCase()}
                        </span>
                      </>
                    )}
                  </div>
                </>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
