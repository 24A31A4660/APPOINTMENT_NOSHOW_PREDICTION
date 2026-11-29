import '@testing-library/jest-dom/vitest';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider, QueryCache } from '@tanstack/react-query';
import { AuthProvider } from '../contexts/AuthContext';
import App from '../App';
import Sidebar from '../components/Sidebar';
import { ApiError, fetchDashboard } from '../services/api';
import { BRAND } from '../config/brand';

function makeQueryClient() {
  return new QueryClient({
    queryCache: new QueryCache({
      onError: (err) => {
        if (err instanceof ApiError && err.status === 401) {
          window.dispatchEvent(new Event('auth:logout'));
        } else if (err instanceof ApiError && err.status === 403) {
          window.dispatchEvent(new CustomEvent('auth:forbidden', { detail: err.message }));
        }
      },
    }),
    defaultOptions: { queries: { retry: false } },
  });
}

function setSession(role: string, username = `demo_${role}`) {
  localStorage.setItem(BRAND.storageTokenKey, 'fake-jwt-token');
  localStorage.setItem(BRAND.storageUserKey, JSON.stringify({ id: 1, username, role }));
}

describe('RBAC Frontend', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
    // Default fetch stub for health/dashboard calls inside TopBar & Dashboard
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/health')) {
        return new Response(JSON.stringify({ status: 'ok', model_loaded: true, model_exists: true, version: '1.0.0' }), { status: 200 });
      }
      if (url.includes('/api/dashboard')) {
        return new Response(JSON.stringify({ dataset: {}, model: {} }), { status: 200 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });
  });

  it('redirects unauthenticated users to login page', () => {
    const qc = makeQueryClient();
    render(
      <MemoryRouter initialEntries={['/appointments']}>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <App />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText(BRAND.name)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^sign in$/i })).toBeInTheDocument();
  });

  it('renders AccessDenied page when role lacks route permission', () => {
    setSession('viewer');
    const qc = makeQueryClient();
    render(
      <MemoryRouter initialEntries={['/users']}>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <App />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText('Access Denied')).toBeInTheDocument();
  });

  it('filters sidebar menu items by role matching updated permission matrix', () => {
    const qc = new QueryClient();

    setSession('viewer');
    const { unmount } = render(
      <MemoryRouter>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <Sidebar collapsed={false} />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText('Dashboard')).toBeInTheDocument();
    expect(screen.getByText('Dataset Intelligence')).toBeInTheDocument();
    expect(screen.getByText('Model Leaderboard')).toBeInTheDocument();
    expect(screen.getByText('Model Limitations')).toBeInTheDocument();
    expect(screen.getByText('Help')).toBeInTheDocument();
    expect(screen.queryByText('Documentation')).not.toBeInTheDocument();
    expect(screen.queryByText('About Developer')).not.toBeInTheDocument();
    expect(screen.queryByText('Optimization & Ablation')).not.toBeInTheDocument();
    expect(screen.queryByText('Appointment Mgmt')).not.toBeInTheDocument();
    expect(screen.queryByText('User Management')).not.toBeInTheDocument();
    expect(screen.queryByText('Audit Log')).not.toBeInTheDocument();
    unmount();

    setSession('front_desk');
    const { unmount: unmount2 } = render(
      <MemoryRouter>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <Sidebar collapsed={false} />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText('Appointment Mgmt')).toBeInTheDocument();
    expect(screen.getByText('Individual Prediction')).toBeInTheDocument();
    expect(screen.getByText('Help')).toBeInTheDocument();
    expect(screen.queryByText('Model Limitations')).not.toBeInTheDocument();
    expect(screen.queryByText('AI Explainability')).not.toBeInTheDocument();
    expect(screen.queryByText('Dataset Intelligence')).not.toBeInTheDocument();
    expect(screen.queryByText('About Developer')).not.toBeInTheDocument();
    unmount2();

    setSession('clinician');
    const { unmount: unmount3 } = render(
      <MemoryRouter>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <Sidebar collapsed={false} />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText('Individual Prediction')).toBeInTheDocument();
    expect(screen.getByText('Model Limitations')).toBeInTheDocument();
    expect(screen.queryByText('Dataset Intelligence')).not.toBeInTheDocument();
    expect(screen.queryByText('About Developer')).not.toBeInTheDocument();
    unmount3();

    setSession('admin');
    render(
      <MemoryRouter>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <Sidebar collapsed={false} />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText('User Management')).toBeInTheDocument();
    expect(screen.getByText('Audit Log')).toBeInTheDocument();
    expect(screen.getByText('Optimization & Ablation')).toBeInTheDocument();
    expect(screen.queryByText('About Developer')).not.toBeInTheDocument();
  });

  it('shows user and role in header and logs out cleanly', () => {
    setSession('clinician', 'dr_house');
    const qc = makeQueryClient();
    render(
      <MemoryRouter initialEntries={['/']}>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <App />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText('dr_house')).toBeInTheDocument();
    expect(screen.getByText('clinician')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'About Developer' })).toHaveAttribute('href', '/about');

    fireEvent.click(screen.getByRole('button', { name: /logout/i }));
    expect(localStorage.getItem(BRAND.storageTokenKey)).toBeNull();
    expect(sessionStorage.getItem(BRAND.storageTokenKey)).toBeNull();
    expect(screen.getByRole('button', { name: /^sign in$/i })).toBeInTheDocument();
  });

  it('handles 401 by triggering auth:logout and clearing session', async () => {
    setSession('analyst');
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'Expired' }), { status: 401 }),
    );
    const logoutSpy = vi.fn();
    window.addEventListener('auth:logout', logoutSpy);

    await expect(fetchDashboard()).rejects.toThrow('Session expired');
    expect(logoutSpy).toHaveBeenCalled();
    window.removeEventListener('auth:logout', logoutSpy);
  });

  it('handles 403 globally and renders access-denied banner in AppLayout', async () => {
    setSession('viewer');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/health')) {
        return new Response(JSON.stringify({ status: 'ok', model_loaded: true, model_exists: true, version: '1.0.0' }), { status: 200 });
      }
      if (url.includes('/api/dashboard')) {
        return new Response(JSON.stringify({ detail: 'Insufficient permissions' }), { status: 403 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    const qc = makeQueryClient();
    render(
      <MemoryRouter initialEntries={['/']}>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <App />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/access denied/i);
    });
  });
});
