import { useState } from 'react';
import { Search, Database, BarChart3, Zap, PanelLeftOpen, PanelLeftClose, LogOut, Loader2 } from 'lucide-react';
import FileUpload from './components/FileUpload';
import KeywordPreview from './components/KeywordPreview';
import AnalysisProgress from './components/AnalysisProgress';
import ResultsView from './components/ResultsView';
import HistorySidebar from './components/HistorySidebar';
import LogPanel from './components/LogPanel';
import LoginPage from './components/LoginPage';
import { useAuth } from './AuthContext';
import { AppStep, UploadResponse, KeywordResult, LogEntry } from './types';
import { getHistoryDetail } from './api';

function App() {
  const { user, loading, logout } = useAuth();
  const [step, setStep] = useState<AppStep>('upload');
  const [uploadData, setUploadData] = useState<UploadResponse | null>(null);
  const [jobId, setJobId] = useState<string>('');
  const [results, setResults] = useState<KeywordResult[]>([]);
  const [showHistory, setShowHistory] = useState(true);
  const [historyRefreshKey, setHistoryRefreshKey] = useState(0);
  const [liveLogs, setLiveLogs] = useState<LogEntry[]>([]);

  const handleUploadSuccess = (data: UploadResponse) => {
    setUploadData(data);
    setStep('preview');
  };

  const handleStartAnalysis = (newJobId: string) => {
    setJobId(newJobId);
    setLiveLogs([]);
    setStep('analyzing');
  };

  const handleAnalysisComplete = (analysisResults: KeywordResult[]) => {
    setResults(analysisResults);
    setStep('results');
    setHistoryRefreshKey(k => k + 1);
  };

  const handleReset = () => {
    setStep('upload');
    setUploadData(null);
    setJobId('');
    setResults([]);
    setLiveLogs([]);
  };

  const handleHistorySelect = async (analysisId: string) => {
    try {
      const data = await getHistoryDetail(analysisId);
      setResults(data.results);
      setJobId(analysisId);
      setStep('results');
    } catch (err) {
      console.error('Error loading history:', err);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gradient-to-br from-gray-50 via-white to-brand-50">
        <Loader2 className="w-8 h-8 text-brand-600 animate-spin" />
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-50 via-white to-brand-50 flex">
      {/* History Sidebar */}
      {showHistory && (
        <HistorySidebar onSelect={handleHistorySelect} currentId={jobId} refreshKey={historyRefreshKey} />
      )}

      <div className="flex-1 flex flex-col min-w-0">
        {/* Header */}
        <header className="border-b border-gray-200 bg-white/80 backdrop-blur-sm sticky top-0 z-40">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <button
                  onClick={() => setShowHistory(!showHistory)}
                  className="p-2 rounded-lg hover:bg-gray-100 transition-colors"
                  title={showHistory ? 'Ocultar historial' : 'Mostrar historial'}
                >
                  {showHistory ? (
                    <PanelLeftClose className="w-5 h-5 text-gray-500" />
                  ) : (
                    <PanelLeftOpen className="w-5 h-5 text-gray-500" />
                  )}
                </button>
                <div className="w-10 h-10 rounded-xl bg-brand-600 flex items-center justify-center">
                  <Search className="w-5 h-5 text-white" />
                </div>
                <div>
                  <h1 className="text-xl font-bold text-gray-900">Search Intent Finder</h1>
                  <p className="text-xs text-gray-500">SEO Keyword Intent Analysis & Clustering</p>
                </div>
              </div>
              <div className="flex items-center gap-3">
                {step !== 'upload' && (
                  <button
                    onClick={handleReset}
                    className="text-sm text-gray-500 hover:text-brand-600 transition-colors"
                  >
                    ← Nuevo análisis
                  </button>
                )}
                <button
                  onClick={logout}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm text-gray-500 hover:text-red-600 hover:bg-red-50 transition-colors"
                  title="Cerrar sesión"
                >
                  <LogOut className="w-4 h-4" />
                  <span className="hidden sm:inline">Salir</span>
                </button>
              </div>
            </div>
          </div>
        </header>

        {/* Progress Steps */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 w-full">
          <div className="flex items-center justify-center gap-2 mb-8">
            {[
              { id: 'upload', label: 'Subir Excel', icon: Database },
              { id: 'preview', label: 'Preview', icon: Search },
              { id: 'analyzing', label: 'Análisis', icon: Zap },
              { id: 'results', label: 'Resultados', icon: BarChart3 },
            ].map((s, i) => {
              const Icon = s.icon;
              const isActive = s.id === step;
              const isPast = ['upload', 'preview', 'analyzing', 'results'].indexOf(s.id) <
                ['upload', 'preview', 'analyzing', 'results'].indexOf(step);
              return (
                <div key={s.id} className="flex items-center gap-2">
                  <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-medium transition-all ${
                    isActive ? 'bg-brand-600 text-white shadow-md' :
                    isPast ? 'bg-brand-100 text-brand-700' :
                    'bg-gray-100 text-gray-400'
                  }`}>
                    <Icon className="w-4 h-4" />
                    <span className="hidden sm:inline">{s.label}</span>
                  </div>
                  {i < 3 && <div className={`w-8 h-0.5 ${isPast ? 'bg-brand-300' : 'bg-gray-200'}`} />}
                </div>
              );
            })}
          </div>

          {/* Content */}
          {step === 'upload' && <FileUpload onSuccess={handleUploadSuccess} />}
          {step === 'preview' && uploadData && (
            <KeywordPreview data={uploadData} onStartAnalysis={handleStartAnalysis} />
          )}
          {step === 'analyzing' && (
            <AnalysisProgress jobId={jobId} onComplete={handleAnalysisComplete} onLogsUpdate={setLiveLogs} />
          )}
          {step === 'results' && (
            <ResultsView results={results} jobId={jobId} onReset={handleReset} />
          )}
        </div>
      </div>

      {/* Floating log panel */}
      {jobId && step !== 'analyzing' && (
        <LogPanel jobId={jobId} isLive={false} />
      )}
      {jobId && step === 'analyzing' && (
        <LogPanel jobId={jobId} liveLogs={liveLogs} isLive={true} />
      )}
    </div>
  );
}

export default App;
