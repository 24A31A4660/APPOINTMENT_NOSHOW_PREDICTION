/* Shared component: KPI Card */
import { ArrowUpRight } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import styles from './KpiCard.module.css';

interface KpiCardProps {
  icon: React.ReactNode;
  title: string;
  subtitle?: string;
  value: string | number;
  supporting?: string;
  color?: 'blue' | 'green' | 'amber' | 'red' | 'purple' | 'cyan';
  to?: string;
}

const COLOR_MAP: Record<string, { icon: string; bg: string }> = {
  blue:   { icon: '#0095FF', bg: 'rgba(0, 149, 255, 0.08)' },
  green:  { icon: '#19B947', bg: 'rgba(25, 185, 71, 0.08)' },
  amber:  { icon: '#F59E0B', bg: 'rgba(245, 158, 11, 0.08)' },
  red:    { icon: '#FF5268', bg: 'rgba(255, 82, 104, 0.08)' },
  purple: { icon: '#8B5CF6', bg: 'rgba(139, 92, 246, 0.08)' },
  cyan:   { icon: '#06B6D4', bg: 'rgba(6, 182, 212, 0.08)' },
};

export default function KpiCard({ icon, title, subtitle, value, supporting, color = 'blue', to }: KpiCardProps) {
  const navigate = useNavigate();
  const { icon: iconColor, bg } = COLOR_MAP[color] ?? COLOR_MAP.blue;

  return (
    <div
      className={`${styles.card} ${to ? styles.clickable : ''}`}
      onClick={to ? () => navigate(to) : undefined}
      role={to ? 'button' : undefined}
      tabIndex={to ? 0 : undefined}
      onKeyDown={to ? (e) => { if (e.key === 'Enter') navigate(to); } : undefined}
    >
      <div className={styles.top}>
        <div className={styles.iconWrap} style={{ background: bg, color: iconColor }}>
          {icon}
        </div>
        {to && (
          <span className={styles.arrow} style={{ color: iconColor }}>
            <ArrowUpRight size={14} strokeWidth={2} />
          </span>
        )}
      </div>
      <div className={styles.mid}>
        <div className={styles.title}>{title}</div>
        {subtitle && <div className={styles.subtitle}>{subtitle}</div>}
      </div>
      <div className={styles.bottom}>
        <div className={styles.value}>{value}</div>
        {supporting && <div className={styles.supporting}>{supporting}</div>}
      </div>
    </div>
  );
}
