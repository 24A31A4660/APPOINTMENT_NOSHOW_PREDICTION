import '@testing-library/jest-dom/vitest';
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../contexts/AuthContext';
import App from '../App';
import { BRAND } from '../config/brand';

function renderAt(initialEntries: string[] = ['/login']) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <QueryClientProvider client={qc}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </QueryClientProvider>
    </MemoryRouter>,
  );
}

describe('SlotWise Login Page', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it('validates empty username and password fields inline', async () => {
    renderAt(['/login']);
    const fetchSpy = vi.spyOn(globalThis, 'fetch');

    fireEvent.click(screen.getByRole('button', { name: /^sign in$/i }));

    expect(await screen.findByText('Username is required')).toBeInTheDocument();
    expect(screen.getByText('Password is required')).toBeInTheDocument();
    expect(screen.getByLabelText('Username')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByLabelText('Password')).toHaveAttribute('aria-invalid', 'true');
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('shows loading state and disables submit button while request is in flight', async () => {
    let resolveLogin!: (value: Response) => void;
    vi.spyOn(globalThis, 'fetch').mockImplementation((input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/auth/login')) {
        return new Promise<Response>((resolve) => {
          resolveLogin = resolve;
        });
      }
      return Promise.resolve(new Response(JSON.stringify({ status: 'ok' }), { status: 200 }));
    });

    renderAt(['/login']);
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'admin' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'secret123' } });
    fireEvent.click(screen.getByRole('button', { name: /^sign in$/i }));

    const busyBtn = await screen.findByRole('button', { name: /signing in/i });
    expect(busyBtn).toBeDisabled();

    resolveLogin(
      new Response(
        JSON.stringify({
          access_token: 'tok-123',
          token_type: 'bearer',
          user: { id: 1, username: 'admin', role: 'admin' },
        }),
        { status: 200 },
      ),
    );

    await waitFor(() => {
      expect(screen.queryByRole('heading', { name: 'Welcome back' })).not.toBeInTheDocument();
    });
  });

  it('redirects back to the intended protected route after login', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/auth/login')) {
        return new Response(
          JSON.stringify({
            access_token: 'tok-apt',
            token_type: 'bearer',
            user: { id: 4, username: 'frontdesk', role: 'front_desk' },
          }),
          { status: 200 },
        );
      }
      if (url.includes('/api/appointments')) {
        return new Response(JSON.stringify({ total: 0, appointments: [] }), { status: 200 });
      }
      return new Response(JSON.stringify({ status: 'ok', model_loaded: true }), { status: 200 });
    });

    // Visit protected route while logged out -> redirected to /login
    renderAt(['/appointments']);
    expect(await screen.findByRole('heading', { name: 'Welcome back' })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'frontdesk' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'demo-pass' } });
    fireEvent.click(screen.getByRole('button', { name: /^sign in$/i }));

    // Should return directly to Appointment Management instead of Dashboard
    expect(await screen.findByText('Appointment Management')).toBeInTheDocument();
  });

  it('displays generic error messages for 401 and 429 responses', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch');
    renderAt(['/login']);

    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'bad credentials' }), { status: 401 }),
    );
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'admin' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'wrong' } });
    fireEvent.click(screen.getByRole('button', { name: /^sign in$/i }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid username or password');

    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: 'rate limit' }), { status: 429 }),
    );
    fireEvent.click(screen.getByRole('button', { name: /^sign in$/i }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts. Try again later.');
  });

  it('toggles password visibility and updates aria-label', () => {
    renderAt(['/login']);
    const passwordInput = screen.getByLabelText('Password') as HTMLInputElement;
    expect(passwordInput.type).toBe('password');

    const toggle = screen.getByRole('button', { name: 'Show password' });
    fireEvent.click(toggle);
    expect(passwordInput.type).toBe('text');
    expect(screen.getByRole('button', { name: 'Hide password' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Hide password' }));
    expect(passwordInput.type).toBe('password');
  });

  it('logs in directly on demo chip click without putting passwords in the UI', async () => {
    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', 'true');
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/auth/demo-login')) {
        return new Response(
          JSON.stringify({
            access_token: 'tok-clinician',
            token_type: 'bearer',
            user: { id: 2, username: 'clinician', role: 'clinician' },
          }),
          { status: 200 },
        );
      }
      return new Response(JSON.stringify({ status: 'ok', model_loaded: true }), { status: 200 });
    });

    renderAt(['/login']);

    expect(
      screen.getByText('Click any role to sign in directly to its demo workspace'),
    ).toBeInTheDocument();

    const passwordInput = screen.getByLabelText('Password') as HTMLInputElement;
    expect(passwordInput.value).toBe('');

    const chip = screen.getByRole('button', { name: 'Clinician' });
    fireEvent.click(chip);

    expect(await screen.findByRole('heading', { name: 'Clinical Risk Dashboard' })).toBeInTheDocument();
    expect(screen.queryByLabelText('Password')).not.toBeInTheDocument();

    const demoCall = fetchMock.mock.calls.find(([u]) => String(u).includes('/api/auth/demo-login'));
    expect(demoCall).toBeDefined();
    if (demoCall) {
      expect(JSON.parse(String((demoCall[1] as RequestInit).body))).toEqual({
        username: 'clinician',
        remember_me: false,
      });
    }
  });

  it('hides demo chips when VITE_SHOW_DEMO_ACCOUNTS is not true', () => {
    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', 'false');
    renderAt(['/login']);

    expect(screen.queryByText('Demo accounts')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Admin' })).not.toBeInTheDocument();
  });

  it('redirects authenticated users away from /login to dashboard', async () => {
    localStorage.setItem(BRAND.storageTokenKey, 'active-token');
    localStorage.setItem(BRAND.storageUserKey, JSON.stringify({ id: 1, username: 'admin', role: 'admin' }));

    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ status: 'ok', dataset: {}, model: {} }), { status: 200 }),
    );

    renderAt(['/login']);
    expect(await screen.findByRole('heading', { name: 'System & Cohort Dashboard' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Welcome back' })).not.toBeInTheDocument();
  });

  it('persists to localStorage only when Keep me signed in is checked', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/auth/login')) {
        return new Response(
          JSON.stringify({
            access_token: 'tok-session',
            token_type: 'bearer',
            user: { id: 1, username: 'admin', role: 'admin' },
          }),
          { status: 200 },
        );
      }
      return new Response(JSON.stringify({ dataset: {}, model: {} }), { status: 200 });
    });

    renderAt(['/login']);
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'admin' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'pw' } });

    // Unchecked -> sessionStorage
    fireEvent.click(screen.getByRole('button', { name: /^sign in$/i }));
    await waitFor(() => {
      expect(sessionStorage.getItem(BRAND.storageTokenKey)).toBe('tok-session');
    });
    expect(localStorage.getItem(BRAND.storageTokenKey)).toBeNull();

    // Verify remember_me=false sent
    const loginCall = fetchMock.mock.calls.find(([u]) => String(u).includes('/api/auth/login'));
    expect(JSON.parse(String(loginCall?.[1]?.body))).toMatchObject({ remember_me: false });
  });
});
