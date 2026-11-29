import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';

/**
 * Displays a non-intrusive status pill while retrying requests against a
 * cold-starting hosted backend (e.g. Render free tier waking from sleep).
 */
export default function ColdStartBanner() {
  const [waking, setWaking] = useState(false);

  useEffect(() => {
    const handler = (event: Event) => {
      const active = Boolean((event as CustomEvent<boolean>).detail);
      setWaking(active);
    };
    window.addEventListener('api:waking', handler);
    return () => window.removeEventListener('api:waking', handler);
  }, []);

  if (!waking) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      style={{
        position: 'fixed',
        bottom: 18,
        right: 18,
        zIndex: 9999,
        display: 'flex',
        alignItems: 'center',
        gap: 10,
        padding: '10px 16px',
        borderRadius: 12,
        background: 'rgba(15, 23, 42, 0.92)',
        color: '#f8fafc',
        border: '1px solid rgba(56, 189, 248, 0.35)',
        boxShadow: '0 10px 30px rgba(0, 0, 0, 0.25)',
        fontSize: '0.85rem',
        fontWeight: 500,
        backdropFilter: 'blur(10px)',
      }}
    >
      <Loader2 size={16} style={{ animation: 'spin 1s linear infinite' }} aria-hidden="true" />
      <span>Waking up server… free-tier cold start may take up to 30–50s</span>
    </div>
  );
}
