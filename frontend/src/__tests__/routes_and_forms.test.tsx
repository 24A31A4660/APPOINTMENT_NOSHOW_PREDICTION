import '@testing-library/jest-dom/vitest';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from '../App';
import { AuthProvider } from '../contexts/AuthContext';
import { BRAND } from '../config/brand';
import AppointmentManagement from '../pages/AppointmentManagement';

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
}

function setSession(role: string) {
  localStorage.setItem(BRAND.storageTokenKey, 'fake-jwt-token');
  localStorage.setItem(BRAND.storageUserKey, JSON.stringify({ id: 1, username: `demo_${role}`, role }));
}

describe('Route redirects and appointment form validation', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it('redirects /dashboard to / -> /login when unauthenticated', () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ status: 'ok', model_loaded: true, model_exists: true, version: '1.0.0' }), { status: 200 }),
    );
    const qc = makeQueryClient();
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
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

  it('redirects /dashboard to / dashboard view when authenticated', async () => {
    setSession('admin');
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/health')) {
        return new Response(JSON.stringify({ status: 'ok', model_loaded: true, model_exists: true, version: '1.0.0' }), { status: 200 });
      }
      if (url.includes('/api/dashboard')) {
        return new Response(JSON.stringify({ dataset: {}, model: {} }), { status: 200 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    const qc = makeQueryClient();
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <App />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(expect.stringContaining('/api/dashboard'), expect.anything());
    });
  });

  it('validates AppointmentManagement form inputs client-side before sending POST', async () => {
    setSession('admin');
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/appointments')) {
        return new Response(JSON.stringify({ total: 0, appointments: [] }), { status: 200 });
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    const qc = makeQueryClient();
    const { container } = render(
      <MemoryRouter>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <AppointmentManagement />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );

    const newBtn = screen.queryByRole('button', { name: /new appointment|add appointment/i });
    if (newBtn) {
      fireEvent.click(newBtn);
    }

    const numberInput = container.querySelector('input[type="number"]') as HTMLInputElement | null;
    if (numberInput) {
      fireEvent.change(numberInput, { target: { value: '-5' } });
    }

    const form = container.querySelector('form');
    if (form) {
      fireEvent.submit(form);
    } else {
      const createBtn = screen.getByRole('button', { name: /create|save|submit/i });
      fireEvent.click(createBtn);
    }

    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });

    const postCalls = fetchSpy.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === 'POST');
    expect(postCalls).toHaveLength(0);
  });
});
