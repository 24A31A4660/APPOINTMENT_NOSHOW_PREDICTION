/* API service layer — all requests go through here */
import { BRAND } from '../config/brand';

const BASE = import.meta.env.VITE_API_BASE ?? '';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function getToken(): string | null {
  return localStorage.getItem(BRAND.storageTokenKey) ?? sessionStorage.getItem(BRAND.storageTokenKey);
}

function handleStatusError(status: number, detail?: string): never {
  if (status === 401) {
    window.dispatchEvent(new Event('auth:logout'));
    throw new ApiError(401, 'Session expired. Please log in again.');
  }
  if (status === 403) {
    const msg = 'Access denied: insufficient permissions';
    window.dispatchEvent(new CustomEvent('auth:forbidden', { detail: msg }));
    throw new ApiError(403, msg);
  }
  throw new ApiError(status, detail ?? `HTTP ${status}`);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(init?.headers as Record<string, string> ?? {}),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${BASE}${path}`, { ...init, headers });

  if (!res.ok) {
    if (res.status === 401 || res.status === 403) {
      handleStatusError(res.status);
    }
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, err.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

/* Helper for requests that send FormData (no Content-Type header) */
async function requestFormData<T>(path: string, body: FormData): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${BASE}${path}`, { method: 'POST', headers, body });

  if (!res.ok) {
    if (res.status === 401 || res.status === 403) {
      handleStatusError(res.status);
    }
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, err.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

/* Helper for blob downloads with auth */
async function requestBlob(path: string, init?: RequestInit): Promise<Blob> {
  const token = getToken();
  const headers: Record<string, string> = { ...(init?.headers as Record<string, string> ?? {}) };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`${BASE}${path}`, { ...init, headers });

  if (!res.ok) {
    if (res.status === 401 || res.status === 403) {
      handleStatusError(res.status);
    }
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new ApiError(res.status, err.detail ?? `HTTP ${res.status}`);
  }
  return res.blob();
}

// ── Existing endpoints ──────────────────────────────────────────────

export const fetchHealth = () => request<{
  status: string; model_loaded: boolean; model_exists: boolean; version: string;
}>('/api/health');

export const fetchDashboard = (date?: string) => {
  const qs = date ? `?date=${encodeURIComponent(date)}` : '';
  return request<Record<string, unknown>>(`/api/dashboard${qs}`);
};

export const fetchDatasetSummary = () => request<Record<string, unknown>>('/api/dataset/summary');

export const fetchModels = () => request<{ models: unknown[] }>('/api/models');

export const fetchModelMetrics = () => request<Record<string, unknown>>('/api/models/metrics');

export const fetchAblation = () => request<{ data: unknown[] }>('/api/models/ablation');

export const fetchModelMetadata = () => request<Record<string, unknown>>('/api/models/metadata');

export const fetchFeatureImportance = () => request<{ data: unknown[] }>('/api/explain/global');

export const fetchFairness = () => request<{ data: unknown[]; note: string }>('/api/fairness');

export const fetchMonitoringStatus = () => request<Record<string, unknown>>('/api/monitoring/status');

export const fetchAppointments = (limit = 50, offset = 0, risk?: string) => {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (risk) params.set('risk', risk);
  return request<{ total: number; appointments: unknown[] }>(`/api/appointments?${params}`);
};

export const createAppointment = (data: Record<string, unknown>) =>
  request<Record<string, unknown>>('/api/appointments', {
    method: 'POST',
    body: JSON.stringify(data),
  });

export const deleteAppointment = (id: number) =>
  request<{ deleted: number }>(`/api/appointments/${id}`, {
    method: 'DELETE',
  });

export const predictSingle = (data: Record<string, unknown>) =>
  request<Record<string, unknown>>('/api/predict', {
    method: 'POST',
    body: JSON.stringify(data),
  });

export const explainPrediction = (data: Record<string, unknown>) =>
  request<Record<string, unknown>>('/api/explain', {
    method: 'POST',
    body: JSON.stringify(data),
  });

export const runSimulator = (data: Record<string, unknown>) =>
  request<Record<string, unknown>>('/api/simulator', {
    method: 'POST',
    body: JSON.stringify(data),
  });

export const planInterventions = (data: Record<string, unknown>) =>
  request<Record<string, unknown>>('/api/interventions/plan', {
    method: 'POST',
    body: JSON.stringify(data),
  });

// ── Auth endpoints ──────────────────────────────────────────────────

export const fetchMe = () => request<{ id: number; username: string; role: string }>('/api/auth/me');

export const fetchUsers = () => request<{ users: unknown[] }>('/api/auth/users');

export const createUser = (data: { username: string; password: string; role: string }) =>
  request<Record<string, unknown>>('/api/auth/users', { method: 'POST', body: JSON.stringify(data) });

export const updateUser = (id: number, data: { role?: string; is_active?: boolean }) =>
  request<Record<string, unknown>>(`/api/auth/users/${id}`, { method: 'PATCH', body: JSON.stringify(data) });

export const fetchAuditLog = (limit = 100, offset = 0) =>
  request<{ total: number; entries: unknown[] }>(`/api/audit?limit=${limit}&offset=${offset}`);

// ── Blob exports (with auth) ───────────────────────────────────────

export { requestBlob, requestFormData };
