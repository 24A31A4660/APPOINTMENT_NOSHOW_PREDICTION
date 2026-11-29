/* frontend/src/components/GoogleSignInButton.tsx — Google Identity Services button with safe fallback */
import { useEffect, useRef, useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import styles from './GoogleSignInButton.module.css';

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (cfg: {
            client_id: string;
            callback: (resp: { credential?: string }) => void;
          }) => void;
          renderButton: (
            el: HTMLElement,
            options: {
              theme?: 'outline' | 'filled_black' | 'filled_blue';
              size?: 'large' | 'medium' | 'small';
              text?: 'signin_with' | 'signup_with' | 'continue_with';
              shape?: 'rectangular' | 'pill' | 'circle' | 'square';
              width?: number;
              logo_alignment?: 'left' | 'center';
            },
          ) => void;
        };
      };
    };
  }
}

const GSI_SCRIPT_SRC = 'https://accounts.google.com/gsi/client';

function GoogleLogoMark() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
      />
      <path
        fill="#FBBC05"
        d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
      />
      <path
        fill="#EA4335"
        d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
      />
    </svg>
  );
}

function detectDarkMode(): boolean {
  if (typeof document === 'undefined') return false;
  const attr = document.documentElement.getAttribute('data-theme');
  if (attr === 'dark') return true;
  if (attr === 'light') return false;
  return Boolean(window.matchMedia?.('(prefers-color-scheme: dark)').matches);
}

export interface GoogleSignInButtonProps {
  mode?: 'signin' | 'signup';
  rememberMe?: boolean;
  disabled?: boolean;
  onSuccess?: () => void;
  onPending?: (message: string) => void;
  onError?: (message: string) => void;
}

export default function GoogleSignInButton({
  mode = 'signin',
  rememberMe = false,
  disabled = false,
  onSuccess,
  onPending,
  onError,
}: GoogleSignInButtonProps) {
  const { googleLogin } = useAuth();
  const wrapperRef = useRef<HTMLDivElement>(null);
  const hostRef = useRef<HTMLDivElement>(null);
  const clientId = (import.meta.env.VITE_GOOGLE_CLIENT_ID ?? '').trim();
  const [gsiReady, setGsiReady] = useState<boolean>(() => Boolean(window.google?.accounts?.id));
  const [gsiFailed, setGsiFailed] = useState(false);
  const [isDark, setIsDark] = useState<boolean>(() => detectDarkMode());
  const [hostWidth, setHostWidth] = useState<number>(320);
  const [submitting, setSubmitting] = useState(false);

  const labelText = mode === 'signup' ? 'Sign up with Google' : 'Sign in with Google';

  // Keep latest callbacks in refs so GSI initialize does not need to churn on re-renders
  const handlersRef = useRef({ googleLogin, rememberMe, onSuccess, onPending, onError });
  useEffect(() => {
    handlersRef.current = { googleLogin, rememberMe, onSuccess, onPending, onError };
  });

  // Warn once if client ID is missing
  useEffect(() => {
    if (!clientId) {
      console.warn(
        'SlotWise Google Sign-In disabled: VITE_GOOGLE_CLIENT_ID is missing. Set it in .env and restart Vite.',
      );
    }
  }, [clientId]);

  // Track theme changes (both data-theme attribute and prefers-color-scheme)
  useEffect(() => {
    const mq = window.matchMedia?.('(prefers-color-scheme: dark)');
    const sync = () => setIsDark(detectDarkMode());
    mq?.addEventListener?.('change', sync);
    const observer = new MutationObserver(sync);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    return () => {
      mq?.removeEventListener?.('change', sync);
      observer.disconnect();
    };
  }, []);

  // Track container width cleanly across desktop and 390px mobile viewports
  useEffect(() => {
    const el = wrapperRef.current;
    if (!el) return;
    const updateWidth = () => {
      const w = Math.floor(el.getBoundingClientRect().width);
      if (w > 0) {
        setHostWidth(Math.max(220, Math.min(400, w)));
      }
    };
    updateWidth();
    if (typeof ResizeObserver !== 'undefined') {
      const ro = new ResizeObserver(updateWidth);
      ro.observe(el);
      return () => ro.disconnect();
    }
    window.addEventListener('resize', updateWidth);
    return () => window.removeEventListener('resize', updateWidth);
  }, []);

  // Load Google Identity Services script only when configured
  useEffect(() => {
    if (!clientId || window.google?.accounts?.id) return;
    let script = document.querySelector<HTMLScriptElement>(`script[src="${GSI_SCRIPT_SRC}"]`);
    const onLoad = () => {
      if (window.google?.accounts?.id) {
        setGsiReady(true);
      } else {
        setGsiFailed(true);
      }
    };
    const onScriptError = () => setGsiFailed(true);

    if (!script) {
      script = document.createElement('script');
      script.src = GSI_SCRIPT_SRC;
      script.async = true;
      script.defer = true;
      document.head.appendChild(script);
    }
    script.addEventListener('load', onLoad);
    script.addEventListener('error', onScriptError);
    return () => {
      script?.removeEventListener('load', onLoad);
      script?.removeEventListener('error', onScriptError);
    };
  }, [clientId]);

  // Render the official GSI button when ready & configured
  useEffect(() => {
    if (!clientId || !gsiReady || !hostRef.current || !window.google?.accounts?.id) return;

    const host = hostRef.current;
    host.innerHTML = '';

    window.google.accounts.id.initialize({
      client_id: clientId,
      callback: async ({ credential }) => {
        if (!credential) {
          handlersRef.current.onError?.('Google did not return a credential.');
          return;
        }
        setSubmitting(true);
        try {
          const result = await handlersRef.current.googleLogin(
            credential,
            handlersRef.current.rememberMe,
          );
          if (result.status === 'pending') {
            handlersRef.current.onPending?.(
              result.message ?? 'Your account is awaiting admin approval.',
            );
          } else {
            handlersRef.current.onSuccess?.();
          }
        } catch (err) {
          handlersRef.current.onError?.(
            err instanceof Error ? err.message : 'Google sign-in failed.',
          );
        } finally {
          setSubmitting(false);
        }
      },
    });

    window.google.accounts.id.renderButton(host, {
      theme: isDark ? 'filled_black' : 'outline',
      size: 'large',
      text: mode === 'signup' ? 'signup_with' : 'signin_with',
      shape: 'rectangular',
      logo_alignment: 'left',
      width: hostWidth,
    });
  }, [clientId, gsiReady, hostWidth, isDark, mode]);

  return (
    <div ref={wrapperRef} className={styles.wrapper} data-testid="google-signin-section">
      <div className={styles.divider}>or</div>

      {!clientId ? (
        <>
          <button
            type="button"
            disabled
            aria-disabled="true"
            className={styles.googleBtn}
          >
            <GoogleLogoMark />
            <span>{labelText}</span>
          </button>
          <p className={styles.hint}>Google sign-in is not configured</p>
        </>
      ) : (
        <>
          <div
            ref={hostRef}
            className={styles.gsiHost}
            data-testid="google-gsi-container"
            style={!gsiReady || gsiFailed ? { display: 'none' } : undefined}
          />
          {(!gsiReady || gsiFailed) && (
            <button
              type="button"
              disabled={disabled || submitting}
              className={styles.googleBtn}
              onClick={() => {
                onError?.(
                  'Google Sign-In script could not be loaded. Check your connection or use username and password.',
                );
              }}
            >
              <GoogleLogoMark />
              <span>{submitting ? 'Verifying Google account…' : labelText}</span>
            </button>
          )}
        </>
      )}
    </div>
  );
}
