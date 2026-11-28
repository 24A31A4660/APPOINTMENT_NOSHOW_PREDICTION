import { PanelLeft, Search, Bell, CircleUser, Activity, LogOut, CalendarCheck } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { fetchHealth } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import { BRAND } from '../config/brand';
import styles from './TopBar.module.css';

interface TopBarProps {
  sidebarCollapsed: boolean;
  onToggleSidebar: () => void;
}

export default function TopBar({ sidebarCollapsed, onToggleSidebar }: TopBarProps) {
  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: fetchHealth,
    refetchInterval: 30_000,
  });
  const { user, logout } = useAuth();

  const roleBadgeColor: Record<string, string> = {
    admin: '#8B5CF6',
    clinician: '#2598D0',
    care_coordinator: '#19B947',
    front_desk: '#F59E0B',
    analyst: '#EC4899',
    viewer: '#6B7772',
  };

  return (
    <header className={styles.topbar}>
      <div className={styles.left}>
        <button
          className={styles.iconBtn}
          onClick={onToggleSidebar}
          aria-label="Toggle sidebar"
          aria-expanded={!sidebarCollapsed}
        >
          <PanelLeft size={16} strokeWidth={1.6} />
        </button>

        <div className={styles.brand}>
          <span className={styles.logo} aria-hidden="true">
            <CalendarCheck size={18} strokeWidth={2} />
          </span>
          <div className={styles.brandText}>
            <span className={styles.brandName}>
              {BRAND.namePrefix}<strong>{BRAND.nameAccent}</strong>
            </span>
            <span className={styles.brandSub}>{BRAND.tagline}</span>
          </div>
        </div>
      </div>

      <div className={styles.center}>
        <div className={styles.searchBox}>
          <Search size={13} strokeWidth={1.6} className={styles.searchIcon} />
          <input
            type="search"
            placeholder="Search appointments, features…"
            className={styles.searchInput}
            aria-label="Search"
          />
        </div>
      </div>

      <div className={styles.right}>
        <div
          className={`${styles.modelStatus} ${health?.model_loaded ? styles.loaded : styles.unloaded}`}
          title={health?.model_loaded ? 'Model loaded' : 'Model not loaded — train first'}
        >
          <Activity size={12} strokeWidth={2} />
          <span>{health?.model_loaded ? 'Model Ready' : 'No Model'}</span>
        </div>

        <button className={styles.iconBtn} aria-label="Notifications">
          <Bell size={15} strokeWidth={1.6} />
        </button>

        {user && (
          <div className={styles.userInfo}>
            <CircleUser size={15} strokeWidth={1.6} />
            <span className={styles.profileName}>{user.username}</span>
            <span
              className={styles.roleBadge}
              style={{
                background: `${roleBadgeColor[user.role] ?? '#6B7772'}18`,
                color: roleBadgeColor[user.role] ?? '#6B7772',
              }}
            >
              {user.role.replace(/_/g, ' ')}
            </span>
          </div>
        )}

        <button className={styles.iconBtn} onClick={logout} aria-label="Logout" title="Logout">
          <LogOut size={15} strokeWidth={1.6} />
        </button>
      </div>
    </header>
  );
}
