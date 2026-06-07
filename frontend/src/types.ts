export interface UploadResponse {
  file_id: string;
  keyword_column: string;
  volume_column: string | null;
  cpc_column: string | null;
  keywords: string[];
  total: number;
  columns: string[];
}

export interface LogEntry {
  time: string;
  level: 'info' | 'warn' | 'error' | 'success';
  message: string;
}

export interface AnalysisProgress {
  status: 'starting' | 'analyzing' | 'completed' | 'error';
  progress: number;
  total: number;
  current_keyword: string;
  current_step: string;
  error: string | null;
  has_results: boolean;
  logs?: LogEntry[];
}

export interface KeywordResult {
  keyword: string;
  volumen: number | string;
  cpc: number | string;
  intencion_clasica: string;
  intencion_especifica: string;
  verbo_accion: string;
  publico_objetivo: string;
  cluster_semantico: string;
  formato_contenido: string;
  justificacion: string;
  serp_features: string;
  top_urls: string;
  people_also_ask: string;
  grupo_overlap: number;
  pagina_pilar: string;
  pilar_slug: string;
  tipo_contenido: string;
}

export interface SerpResult {
  position: number;
  title: string;
  link: string;
  snippet: string;
  date?: string;
  sitelinks?: { title: string; link: string }[];
}

export interface SerpData {
  organic_results: SerpResult[];
  serp_features: string[];
  people_also_ask: string[];
}

export interface HistoryEntry {
  id: string;
  name: string;
  created_at: string;
  total_keywords: number;
  settings: { language: string; country: string; limit: number };
}

export type AppStep = 'upload' | 'preview' | 'analyzing' | 'results';
