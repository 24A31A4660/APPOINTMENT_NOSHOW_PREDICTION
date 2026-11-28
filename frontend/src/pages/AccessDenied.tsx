/* frontend/src/pages/AccessDenied.tsx — 403 page */
import { ShieldAlert } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

export default function AccessDenied() {
  const navigate = useNavigate();
  return (
    <div style={{
      display: 'flex', flexDirection: 'column', alignItems: 'center',
      justifyContent: 'center', minHeight: '60vh', textAlign: 'center', gap: 16,
    }}>
      <ShieldAlert size={48} strokeWidth={1.4} color="#FF5268" />
      <h1 style={{ fontSize: '1.4rem', fontWeight: 700, color: '#15231D', margin: 0 }}>
        Access Denied
      </h1>
      <p style={{ fontSize: '0.85rem', color: '#6B7772', maxWidth: 400 }}>
        Your role does not have permission to view this page.
        Contact your administrator if you believe this is an error.
      </p>
      <button
        onClick={() => navigate('/')}
        style={{
          padding: '8px 20px', borderRadius: 8, border: 'none',
          background: '#2598D0', color: 'white', fontSize: '0.82rem',
          fontWeight: 600, cursor: 'pointer', fontFamily: 'inherit',
        }}
      >Back to Dashboard</button>
    </div>
  );
}
