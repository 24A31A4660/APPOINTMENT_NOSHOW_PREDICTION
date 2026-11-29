import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, act, waitFor, fireEvent } from '@testing-library/react';
import { AuthProvider, useAuth } from '../contexts/AuthContext';
import { buildApiUrl, getApiBase, fetchHealth } from '../services/api';

function AuthHarness() {
  const { login, demoLogin, googleLogin } = useAuth();
  return (
    <div>
      <button type="button" onClick={() => void login('admin', 'secret')}>
        trigger-login
      </button>
      <button type="button" onClick={() => void demoLogin('clinician')}>
        trigger-demo
      </button>
      <button type="button" onClick={() => void googleLogin('mock.google.credential')}>
        trigger-google
      </button>
    </div>
  );
}

describe('API base resolution and Vercel proxy URL building', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it('uses relative "/api" base in production when VITE_API_BASE_URL is empty, without changing local dev', () => {
    expect(getApiBase({ apiBaseUrl: '', apiBase: '', isProd: true })).toBe('/api');
    expect(getApiBase({ apiBaseUrl: '   ', apiBase: '', isProd: true })).toBe('/api');
    expect(getApiBase({ apiBaseUrl: '', apiBase: '', isProd: false })).toBe('');
    expect(
      getApiBase({ apiBaseUrl: 'https://slotwise-api-xu5g.onrender.com/', isProd: true }),
    ).toBe('https://slotwise-api-xu5g.onrender.com');
  });

  it('builds single-prefix "/api/..." URLs for production proxy, local dev proxy, and explicit API base', () => {
    // Production with empty VITE_API_BASE_URL -> relative "/api/..." (never "/api/api/...")
    expect(buildApiUrl('/api/auth/login', '/api')).toBe('/api/auth/login');
    expect(buildApiUrl('/api/auth/demo-login', '/api')).toBe('/api/auth/demo-login');
    expect(buildApiUrl('/api/auth/google', '/api')).toBe('/api/auth/google');
    expect(buildApiUrl('/api/health', '/api')).toBe('/api/health');
    expect(buildApiUrl('/health', '/api')).toBe('/api/health');

    // Local dev with empty VITE_API_BASE_URL -> untouched relative "/api/..."
    expect(buildApiUrl('/api/auth/login', '')).toBe('/api/auth/login');
    expect(buildApiUrl('/api/health', '')).toBe('/api/health');

    // Explicit backend origin (with or without trailing /api)
    expect(buildApiUrl('/api/auth/login', 'https://slotwise-api-xu5g.onrender.com')).toBe(
      'https://slotwise-api-xu5g.onrender.com/api/auth/login',
    );
    expect(buildApiUrl('/api/auth/login', 'https://slotwise-api-xu5g.onrender.com/api')).toBe(
      'https://slotwise-api-xu5g.onrender.com/api/auth/login',
    );
  });

  it('routes login, demoLogin, googleLogin, and service requests through the resolved API base', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://slotwise-api-xu5g.onrender.com');

    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async () =>
      new Response(
        JSON.stringify({
          access_token: 'tok',
          token_type: 'bearer',
          user: { id: 1, username: 'admin', role: 'admin' },
          status: 'ok',
          model_loaded: true,
          model_exists: true,
          version: '1.0.0',
        }),
        { status: 200 },
      ),
    );

    render(
      <AuthProvider>
        <AuthHarness />
      </AuthProvider>,
    );

    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'trigger-login' }));
      fireEvent.click(screen.getByRole('button', { name: 'trigger-demo' }));
      fireEvent.click(screen.getByRole('button', { name: 'trigger-google' }));
      await fetchHealth();
    });

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(
        'https://slotwise-api-xu5g.onrender.com/api/auth/login',
        expect.objectContaining({ method: 'POST' }),
      );
      expect(fetchSpy).toHaveBeenCalledWith(
        'https://slotwise-api-xu5g.onrender.com/api/auth/demo-login',
        expect.objectContaining({ method: 'POST' }),
      );
      expect(fetchSpy).toHaveBeenCalledWith(
        'https://slotwise-api-xu5g.onrender.com/api/auth/google',
        expect.objectContaining({ method: 'POST' }),
      );
      expect(fetchSpy).toHaveBeenCalledWith(
        'https://slotwise-api-xu5g.onrender.com/api/health',
        expect.anything(),
      );
    });
  });
});
