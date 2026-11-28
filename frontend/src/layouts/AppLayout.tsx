import { useState, useEffect } from 'react';
import { Link, Outlet } from 'react-router-dom';
import { ShieldAlert, X } from 'lucide-react';
import Sidebar from '../components/Sidebar';
import TopBar from '../components/TopBar';
import { BRAND } from '../config/brand';
import styles from './AppLayout.module.css';

export default function AppLayout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() =>
    typeof window !== 'undefined' ? window.innerWidth <= 768 : false,
  );
  const [forbiddenMsg, setForbiddenMsg] = useState<string | null>(null);

  useEffect(() => {
    const handler = (e: Event) => {
      const msg = (e as CustomEvent<string>).detail || 'Access denied: insufficient permissions';
      setForbiddenMsg(msg);
    };
    window.addEventListener('auth:forbidden', handler);
    return () => window.removeEventListener('auth:forbidden', handler);
  }, []);

  return (
    <div className={styles.outerFrame}>
      <div className={styles.appWindow}>
        <TopBar
          sidebarCollapsed={sidebarCollapsed}
          onToggleSidebar={() => setSidebarCollapsed((v) => !v)}
        />
        <div className={styles.body}>
          <Sidebar collapsed={sidebarCollapsed} />
          <main className={styles.content}>
            {forbiddenMsg && (
              <div
                role="alert"
                style={{
                  display: 'flex', alignItems: 'center', justifyContent: 'space-between',
                  gap: 10, padding: '10px 14px', marginBottom: 14, borderRadius: 10,
                  background: 'rgba(255,82,104,0.08)', border: '1px solid rgba(255,82,104,0.25)',
                  color: '#DC2626', fontSize: '0.82rem', fontWeight: 500,
                }}
              >
                <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <ShieldAlert size={16} strokeWidth={2} />
                  {forbiddenMsg}
                </span>
                <button
                  onClick={() => setForbiddenMsg(null)}
                  aria-label="Dismiss access denied message"
                  style={{ background: 'none', border: 'none', color: '#DC2626', cursor: 'pointer', padding: 2 }}
                >
                  <X size={14} strokeWidth={2} />
                </button>
              </div>
            )}
            <Outlet />
            <footer className={styles.footer}>
              <span>{BRAND.name} · {BRAND.tagline}</span>
              <Link to="/about" className={styles.footerLink}>
                About Developer
              </Link>
            </footer>
          </main>
        </div>
      </div>
    </div>
  );
}
