import '@testing-library/jest-dom/vitest';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../contexts/AuthContext';
import App from '../App';
import { BRAND } from '../config/brand';

function renderAt(initialEntries: string[] = ['/signup']) {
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

describe('SlotWise Sign Up & Admin Approval UI', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it('shows Sign up link on Login page and navigates to /signup', async () => {
    renderAt(['/login']);
    const signupLink = screen.getByRole('link', { name: /sign up/i });
    expect(signupLink).toHaveAttribute('href', '/signup');

    fireEvent.click(signupLink);
    expect(await screen.findByRole('heading', { name: /request an account/i })).toBeInTheDocument();
  });

  it('excludes admin from requested role choices on signup page', () => {
    renderAt(['/signup']);
    const select = screen.getByLabelText(/requested role/i) as HTMLSelectElement;
    const optionValues = Array.from(select.options).map((o) => o.value);
    expect(optionValues).not.toContain('admin');
    expect(optionValues).toEqual(['clinician', 'care_coordinator', 'front_desk', 'analyst', 'viewer']);
    expect(screen.getByText(/an admin must approve your account before you can sign in/i)).toBeInTheDocument();
  });

  it('validates email, password strength (>=10 chars & non-common), and confirmation client-side', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    renderAt(['/signup']);

    fireEvent.change(screen.getByLabelText(/full name/i), { target: { value: 'A' } });
    fireEvent.change(screen.getByLabelText(/username/i), { target: { value: 'ab' } });
    fireEvent.change(screen.getByLabelText(/work email/i), { target: { value: 'invalid' } });
    fireEvent.change(screen.getByLabelText(/^password/i), { target: { value: 'short' } });
    fireEvent.change(screen.getByLabelText(/^confirm password$/i), { target: { value: 'mismatch' } });

    fireEvent.click(screen.getByRole('button', { name: /request access/i }));

    expect(await screen.findByText(/at least 2 characters/i)).toBeInTheDocument();
    expect(screen.getByText(/valid email address/i)).toBeInTheDocument();
    expect(screen.getByText(/at least 10 characters long/i)).toBeInTheDocument();
    expect(screen.getByText(/passwords do not match/i)).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();

    // Common password check
    fireEvent.change(screen.getByLabelText(/^password/i), { target: { value: 'password123' } });
    fireEvent.change(screen.getByLabelText(/^confirm password$/i), { target: { value: 'password123' } });
    fireEvent.click(screen.getByRole('button', { name: /request access/i }));
    expect(await screen.findByText(/password is too common/i)).toBeInTheDocument();
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('submits valid signup request, renders generic confirmation without auto-login', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          message: 'If this email can be registered, your request has been received.',
          status: 'pending',
        }),
        { status: 202 },
      ),
    );

    renderAt(['/signup']);
    fireEvent.change(screen.getByLabelText(/full name/i), { target: { value: 'Dr. Priya Nair' } });
    fireEvent.change(screen.getByLabelText(/username/i), { target: { value: 'priya_nair' } });
    fireEvent.change(screen.getByLabelText(/work email/i), { target: { value: 'priya@clinic.org' } });
    fireEvent.change(screen.getByLabelText(/requested role/i), { target: { value: 'clinician' } });
    fireEvent.change(screen.getByLabelText(/^password/i), { target: { value: 'ClinicStrong#2026' } });
    fireEvent.change(screen.getByLabelText(/^confirm password$/i), { target: { value: 'ClinicStrong#2026' } });

    fireEvent.click(screen.getByRole('button', { name: /request access/i }));

    expect(
      await screen.findByText('If this email can be registered, your request has been received.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /back to sign in/i })).toHaveAttribute('href', '/login');
    expect(localStorage.getItem(BRAND.storageTokenKey)).toBeNull();
    expect(sessionStorage.getItem(BRAND.storageTokenKey)).toBeNull();
    expect(fetchSpy).toHaveBeenCalledWith(
      expect.stringContaining('/api/auth/signup'),
      expect.objectContaining({ method: 'POST' }),
    );
  });

  it('surfaces backend awaiting-approval error when a pending user logs in', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/auth/login')) {
        return new Response(
          JSON.stringify({ detail: 'Your account is awaiting admin approval.' }),
          { status: 403 },
        );
      }
      return new Response(JSON.stringify({ status: 'ok' }), { status: 200 });
    });

    renderAt(['/login']);
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'priya_nair' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'ClinicStrong#2026' } });
    fireEvent.click(screen.getByRole('button', { name: /^sign in$/i }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Your account is awaiting admin approval.');
  });

  it('renders admin Pending requests tab and sends approve with reassigned role', async () => {
    localStorage.setItem(BRAND.storageTokenKey, 'admin-jwt');
    localStorage.setItem(
      BRAND.storageUserKey,
      JSON.stringify({ id: 1, username: 'admin', role: 'admin' }),
    );

    const pendingUser = {
      id: 9,
      username: 'new_coord',
      full_name: 'Sam Patel',
      email: 'sam@clinic.org',
      role: '',
      requested_role: 'viewer',
      status: 'pending',
      is_active: 0,
      created_at: '2026-11-28 10:00:00',
    };

    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.includes('/api/health')) {
        return new Response(JSON.stringify({ status: 'ok', model_loaded: true }), { status: 200 });
      }
      if (url.includes('/api/admin/signups/9/approve') && init?.method === 'POST') {
        return new Response(
          JSON.stringify({ user: { ...pendingUser, role: 'care_coordinator', status: 'active' }, message: 'Account approved' }),
          { status: 200 },
        );
      }
      if (url.includes('/api/admin/signups')) {
        return new Response(JSON.stringify({ signups: [pendingUser], pending_count: 1 }), { status: 200 });
      }
      if (url.includes('/api/auth/users')) {
        return new Response(
          JSON.stringify({
            users: [{ id: 1, username: 'admin', role: 'admin', status: 'active', is_active: 1 }, pendingUser],
          }),
          { status: 200 },
        );
      }
      return new Response(JSON.stringify({}), { status: 200 });
    });

    renderAt(['/users']);

    expect(await screen.findByText('Sam Patel')).toBeInTheDocument();
    const roleSelect = screen.getByLabelText('Assign role for new_coord');
    fireEvent.change(roleSelect, { target: { value: 'care_coordinator' } });
    fireEvent.click(screen.getByRole('button', { name: /approve/i }));

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.stringContaining('/api/admin/signups/9/approve'),
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ role: 'care_coordinator' }),
        }),
      );
    });
  });
});
