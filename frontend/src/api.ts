import axios from 'axios';
import { UploadResponse, AnalysisProgress, KeywordResult, SerpData, HistoryEntry } from './types';

// Ensure cookies (httpOnly JWT) are sent with every request
axios.defaults.withCredentials = true;

const API_BASE = '/api';

// --- Auth API ---

export interface AuthUser {
  id: string;
  email: string;
  username: string;
}

export async function authLogin(login: string, password: string): Promise<AuthUser> {
  const response = await axios.post(`${API_BASE}/auth/login`, { login, password });
  return response.data.user;
}

export async function authLogout(): Promise<void> {
  await axios.post(`${API_BASE}/auth/logout`);
}

export async function authGetMe(): Promise<AuthUser> {
  const response = await axios.get(`${API_BASE}/auth/me`);
  return response.data.user;
}

export async function uploadFile(file: File): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('file', file);
  const response = await axios.post(`${API_BASE}/upload`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

export interface AnalysisParams {
  limit?: number;
  language?: string;
  country?: string;
}

export async function startAnalysis(fileId: string, params: AnalysisParams = {}): Promise<{ job_id: string }> {
  const queryParams: Record<string, string | number> = {};
  if (params.limit && params.limit > 0) queryParams.limit = params.limit;
  if (params.language) queryParams.language = params.language;
  if (params.country) queryParams.country = params.country;
  const response = await axios.post(`${API_BASE}/analyze/${fileId}`, null, { params: queryParams });
  return response.data;
}

export async function getJobStatus(jobId: string): Promise<AnalysisProgress> {
  const response = await axios.get(`${API_BASE}/status/${jobId}`);
  return response.data;
}

export async function getResults(jobId: string): Promise<{ results: KeywordResult[] }> {
  const response = await axios.get(`${API_BASE}/results/${jobId}`);
  return response.data;
}

export async function getSerpData(jobId: string, keyword: string): Promise<SerpData> {
  const response = await axios.get(`${API_BASE}/serp/${jobId}/${encodeURIComponent(keyword)}`);
  return response.data;
}

export function getDownloadUrl(jobId: string): string {
  return `${API_BASE}/download/${jobId}`;
}

export function createProgressStream(jobId: string): EventSource {
  return new EventSource(`${API_BASE}/stream/${jobId}`);
}

// --- History API ---

export async function getHistory(): Promise<HistoryEntry[]> {
  const response = await axios.get(`${API_BASE}/history`);
  return response.data;
}

export async function getHistoryDetail(analysisId: string): Promise<{ results: KeywordResult[]; serp_data: Record<string, SerpData> }> {
  const response = await axios.get(`${API_BASE}/history/${analysisId}`);
  return response.data;
}

export async function renameHistoryEntry(analysisId: string, name: string): Promise<void> {
  await axios.patch(`${API_BASE}/history/${analysisId}`, null, { params: { name } });
}

export async function deleteHistoryEntry(analysisId: string): Promise<void> {
  await axios.delete(`${API_BASE}/history/${analysisId}`);
}

export async function getAnalysisLogs(analysisId: string): Promise<{ logs: Array<{ time: string; level: 'info' | 'warn' | 'error' | 'success'; message: string }> }> {
  const response = await axios.get(`${API_BASE}/history/${analysisId}/logs`);
  return response.data;
}
