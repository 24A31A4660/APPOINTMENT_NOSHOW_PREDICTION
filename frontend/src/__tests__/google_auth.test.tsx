import '@testing-library/jest-dom/vitest';
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, waitFor, act } from '@testing-library/react';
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

describe('SlotWise Google Sign-In', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
    delete window.google;
    document.querySelectorAll('script[src*="accounts.google.com/gsi/client"]').forEach((el) => el.remove());
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    delete window.google;
  });

  it('renders disabled Google button with hint and console warning when VITE_GOOGLE_CLIENT_ID is missing', () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '');
    const warnSpy = vi.spyOn(console, 'warn').mockImplementation(() => {});

    const { unmount } = renderAt(['/login']);
    const loginGoogleBtn = screen.getByRole('button', { name: /sign in with google/i });
    expect(loginGoogleBtn).toBeDisabled();
    expect(screen.getByText('Google sign-in is not configured')).toBeInTheDocument();
    expect(screen.getByText('or')).toBeInTheDocument();
    expect(warnSpy).toHaveBeenCalledWith(expect.stringContaining('VITE_GOOGLE_CLIENT_ID'));
    unmount();

    renderAt(['/signup']);
    const signupGoogleBtn = screen.getByRole('button', { name: /sign up with google/i });
    expect(signupGoogleBtn).toBeDisabled();
    expect(screen.getByText('Google sign-in is not configured')).toBeInTheDocument();
  });

  it('initializes real Google Identity Services button when VITE_GOOGLE_CLIENT_ID is configured', async () => {
    const fakeClientId = '1234567890-abc.apps.googleusercontent.com';
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', fakeClientId);

    const initialize = vi.fn();
    const renderButton = vi.fn();
    window.google = { accounts: { id: { initialize, renderButton } } };

    renderAt(['/login']);

    await waitFor(() => {
      expect(initialize).toHaveBeenCalledWith(
        expect.objectContaining({
          client_id: fakeClientId,
          callback: expect.any(Function),
        }),
      );
      expect(renderButton).toHaveBeenCalledWith(
        screen.getByTestId('google-gsi-container'),
        expect.objectContaining({ text: 'signin_with' }),
      );
    });
    expect(screen.queryByText('Google sign-in is not configured')).not.toBeInTheDocument();
    expect(document.body.textContent).not.toContain(fakeClientId);
  });

  it('sends credential to POST /api/auth/google and redirects authenticated active user', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '1234567890-abc.apps.googleusercontent.com');

    const callbackHolder: { fn: ((resp: { credential?: string }) => void) | null } = { fn: null };
    window.google = {
      accounts: {
        id: {
          initialize: (cfg) => {
            callbackHolder.fn = cfg.callback;
          },
          renderButton: () => {},
        },
      },
    };

    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/auth/google')) {
        return new Response(
          JSON.stringify({
            access_token: 'slotwise-jwt-from-google',
            token_type: 'bearer',
            user: { id: 42, username: 'dr_elena', role: 'clinician' },
          }),
          { status: 200 },
        );
      }
      if (url.includes('/api/dashboard')) {
        return new Response(JSON.stringify({ role: 'clinician', widgets: {} }), { status: 200 });
      }
      return new Response(JSON.stringify({ status: 'ok', model_loaded: true }), { status: 200 });
    });

    renderAt(['/login']);

    await waitFor(() => expect(callbackHolder.fn).not.toBeNull());
    await act(async () => {
      callbackHolder.fn?.({ credential: 'mock.google.id.token' });
    });

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(
        '/api/auth/google',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ credential: 'mock.google.id.token', remember_me: false }),
        }),
      );
      expect(sessionStorage.getItem(BRAND.storageTokenKey)).toBe('slotwise-jwt-from-google');
      expect(screen.queryByRole('heading', { name: 'Welcome back' })).not.toBeInTheDocument();
    });
  });

  it('shows awaiting-approval notice without storing token when Google signup returns 202 pending', async () => {
    vi.stubEnv('VITE_GOOGLE_CLIENT_ID', '1234567890-abc.apps.googleusercontent.com');

    const callbackHolder: { fn: ((resp: { credential?: string }) => void) | null } = { fn: null };
    window.google = {
      accounts: {
        id: {
          initialize: (cfg) => {
            callbackHolder.fn = cfg.callback;
          },
          renderButton: () => {},
        },
      },
    };

    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({ status: 'pending', message: 'Your account is awaiting admin approval.' }),
        { status: 202 },
      ),
    );

    renderAt(['/login']);
    await waitFor(() => expect(callbackHolder.fn).not.toBeNull());
    await act(async () => {
      callbackHolder.fn?.({ credential: 'unregistered.google.id.token' });
    });

    expect(await screen.findByRole('status')).toHaveTextContent('Your account is awaiting admin approval.');
    expect(sessionStorage.getItem(BRAND.storageTokenKey)).toBeNull();
    expect(localStorage.getItem(BRAND.storageTokenKey)).toBeNull();
  });
});
