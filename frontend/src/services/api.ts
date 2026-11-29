/* API service layer — all requests go through here */
import { BRAND } from '../config/brand';

export function getApiBase(overrides?: {
  apiBaseUrl?: string;
  apiBase?: string;
  isProd?: boolean;
}): string {
  const raw =
    overrides?.apiBaseUrl ??
    import.meta.env.VITE_API_BASE_URL ??
    overrides?.apiBase ??
    import.meta.env.VITE_API_BASE ??
    '';
  const configured = raw.trim().replace(/\/+$/, '');
  if (configured) return configured;
  const isProd = overrides?.isProd ?? import.meta.env.PROD;
  return isProd ? '/api' : '';
}

export function buildApiUrl(path: string, base: string = getApiBase()): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  if (!base) return normalizedPath;
  if (base === '/api' || base.endsWith('/api')) {
    if (normalizedPath === '/api') return base;
    if (normalizedPath.startsWith('/api/')) {
      return `${base}${normalizedPath.slice(4)}`;
    }
  }
  return `${base}${normalizedPath}`;
}

const COLD_START_STATUSES = new Set([502, 503, 504]);
const RETRY_DELAYS_MS = import.meta.env.MODE === 'test' ? [0, 0] : [2000, 4000];

function notifyWaking(active: boolean): void {
  window.dispatchEvent(new CustomEvent('api:waking', { detail: active }));
}

async function fetchWithColdStartRetry(url: string, init?: RequestInit): Promise<Response> {
  let wakingNotified = false;
  try {
    for (let attempt = 0; attempt <= RETRY_DELAYS_MS.length; attempt += 1) {
      try {
        const res = await fetch(url, init);
        if (!COLD_START_STATUSES.has(res.status) || attempt === RETRY_DELAYS_MS.length) {
          return res;
        }
      } catch (err) {
        // Retry only transient network failures (TypeError from fetch), not aborts
        if (attempt === RETRY_DELAYS_MS.length || (err instanceof DOMException && err.name === 'AbortError')) {
          throw err;
        }
      }
      if (!wakingNotified) {
        wakingNotified = true;
        notifyWaking(true);
      }
      const delay = RETRY_DELAYS_MS[attempt];
      if (delay > 0) {
        await new Promise((resolve) => setTimeout(resolve, delay));
      }
    }
    return fetch(url, init);
  } finally {
    if (wakingNotified) {
      notifyWaking(false);
    }
  }
}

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

  const res = await fetchWithColdStartRetry(buildApiUrl(path), { ...init, headers });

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

  const res = await fetchWithColdStartRetry(buildApiUrl(path), { method: 'POST', headers, body });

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

  const res = await fetchWithColdStartRetry(buildApiUrl(path), { ...init, headers });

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

// ── Auth & Signup endpoints ─────────────────────────────────────────

export interface SignupPayload {
  full_name: string;
  email: string;
  username: string;
  password: string;
  requested_role: string;
  website?: string;
}

export interface SignupResponse {
  message: string;
  status: string;
}

export interface ManagedUserRecord {
  id: number;
  username: string;
  full_name?: string;
  email?: string | null;
  role: string;
  requested_role?: string | null;
  status: 'pending' | 'active' | 'rejected' | 'suspended' | string;
  rejection_reason?: string | null;
  approved_by?: number | null;
  approved_by_username?: string | null;
  approved_at?: string | null;
  is_active: boolean | number;
  created_at?: string;
  updated_at?: string;
}

export async function requestSignup(payload: SignupPayload): Promise<SignupResponse> {
  const res = await fetchWithColdStartRetry(buildApiUrl('/api/auth/signup'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(body.detail || `Registration failed (${res.status})`);
  }
  return body as SignupResponse;
}

export const fetchMe = () => request<{ id: number; username: string; role: string }>('/api/auth/me');

export const fetchUsers = () => request<{ users: ManagedUserRecord[] }>('/api/auth/users');

export const createUser = (data: { username: string; password: string; role: string; full_name?: string; email?: string }) =>
  request<ManagedUserRecord>('/api/auth/users', { method: 'POST', body: JSON.stringify(data) });

export const updateUser = (id: number, data: { role?: string; is_active?: boolean }) =>
  request<ManagedUserRecord>(`/api/auth/users/${id}`, { method: 'PATCH', body: JSON.stringify(data) });

export const fetchSignups = (statusFilter?: string) => {
  const query = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
  return request<{ signups: ManagedUserRecord[]; pending_count: number }>(`/api/admin/signups${query}`);
};

export const approveSignup = (userId: number, role: string) =>
  request<{ user: ManagedUserRecord; message: string }>(`/api/admin/signups/${userId}/approve`, {
    method: 'POST',
    body: JSON.stringify({ role }),
  });

export const rejectSignup = (userId: number, reason?: string) =>
  request<{ user: ManagedUserRecord; message: string }>(`/api/admin/signups/${userId}/reject`, {
    method: 'POST',
    body: JSON.stringify({ reason: reason?.trim() || null }),
  });

export const suspendUser = (userId: number) =>
  request<{ user: ManagedUserRecord; message: string }>(`/api/admin/users/${userId}/suspend`, {
    method: 'POST',
  });

export const reactivateUser = (userId: number) =>
  request<{ user: ManagedUserRecord; message: string }>(`/api/admin/users/${userId}/reactivate`, {
    method: 'POST',
  });

export const fetchAuditLog = (limit = 100, offset = 0) =>
  request<{ total: number; entries: unknown[] }>(`/api/audit?limit=${limit}&offset=${offset}`);

// ── Blob exports (with auth) ───────────────────────────────────────

export { requestBlob, requestFormData };
