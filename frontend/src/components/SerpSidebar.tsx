import { useState, useEffect } from 'react';
import { X, ExternalLink, Search, Loader2, MessageSquare, Sparkles } from 'lucide-react';
import { getSerpData } from '../api';
import { SerpData } from '../types';

interface Props {
  keyword: string;
  jobId: string;
  onClose: () => void;
}

export default function SerpSidebar({ keyword, jobId, onClose }: Props) {
  const [serpData, setSerpData] = useState<SerpData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getSerpData(jobId, keyword)
      .then(data => {
        setSerpData(data);
        setLoading(false);
      })
      .catch(() => {
        setError('No se encontraron datos SERP para esta keyword');
        setLoading(false);
      });
  }, [keyword, jobId]);

  const getDomain = (url: string) => {
    try {
      return new URL(url).hostname.replace('www.', '');
    } catch {
      return url;
    }
  };

  const getFavicon = (url: string) => {
    try {
      const domain = new URL(url).hostname;
      return `https://www.google.com/s2/favicons?domain=${domain}&sz=32`;
    } catch {
      return '';
    }
  };

  return (
    <div className="fixed inset-y-0 right-0 w-[480px] bg-white shadow-2xl border-l border-gray-200 z-50 flex flex-col animate-slide-in">
      {/* Header */}
      <div className="flex items-center justify-between px-5 py-4 border-b border-gray-100 bg-gray-50/80">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-brand-100 flex items-center justify-center flex-shrink-0">
            <Search className="w-4 h-4 text-brand-700" />
          </div>
          <div className="min-w-0">
            <p className="text-xs text-gray-500 uppercase tracking-wide">Resultados SERP</p>
            <p className="text-sm font-semibold text-gray-900 truncate">{keyword}</p>
          </div>
        </div>
        <button
          onClick={onClose}
          className="p-1.5 rounded-lg hover:bg-gray-200 transition-colors"
        >
          <X className="w-5 h-5 text-gray-500" />
        </button>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto">
        {loading ? (
          <div className="flex items-center justify-center h-full">
            <Loader2 className="w-6 h-6 text-brand-500 animate-spin" />
          </div>
        ) : error ? (
          <div className="p-6 text-center text-gray-500">{error}</div>
        ) : serpData ? (
          <div className="p-4 space-y-3">
            {/* SERP Features */}
            {serpData.serp_features.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mb-4">
                {serpData.serp_features.map((f, i) => (
                  <span
                    key={i}
                    className="inline-flex items-center gap-1 px-2 py-0.5 bg-purple-50 text-purple-700 rounded-full text-xs font-medium"
                  >
                    <Sparkles className="w-3 h-3" />
                    {f}
                  </span>
                ))}
              </div>
            )}

            {/* Organic Results */}
            {serpData.organic_results.map((result, i) => (
              <a
                key={i}
                href={result.link}
                target="_blank"
                rel="noopener noreferrer"
                className="block p-3 rounded-xl border border-gray-100 hover:border-brand-200 hover:bg-brand-50/30 transition-all group"
              >
                <div className="flex items-start gap-3">
                  <img
                    src={getFavicon(result.link)}
                    alt=""
                    className="w-5 h-5 rounded mt-0.5 flex-shrink-0"
                    onError={(e) => { (e.target as HTMLImageElement).style.display = 'none'; }}
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5 mb-0.5">
                      <span className="text-xs text-gray-400 font-mono">#{result.position}</span>
                      <span className="text-xs text-green-700 truncate">{getDomain(result.link)}</span>
                      <ExternalLink className="w-3 h-3 text-gray-300 group-hover:text-brand-500 flex-shrink-0 ml-auto" />
                    </div>
                    <p className="text-sm font-medium text-blue-800 group-hover:text-brand-700 line-clamp-2">
                      {result.title}
                    </p>
                    {result.snippet && (
                      <p className="text-xs text-gray-500 mt-1 line-clamp-2">{result.snippet}</p>
                    )}
                    {result.date && (
                      <p className="text-xs text-gray-400 mt-1">{result.date}</p>
                    )}
                  </div>
                </div>
              </a>
            ))}

            {/* People Also Ask */}
            {serpData.people_also_ask.length > 0 && (
              <div className="mt-4 pt-4 border-t border-gray-100">
                <div className="flex items-center gap-2 mb-3">
                  <MessageSquare className="w-4 h-4 text-gray-400" />
                  <span className="text-xs font-medium text-gray-500 uppercase tracking-wide">People Also Ask</span>
                </div>
                <div className="space-y-2">
                  {serpData.people_also_ask.map((q, i) => (
                    <div key={i} className="px-3 py-2 bg-gray-50 rounded-lg text-sm text-gray-700">
                      {q}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}
