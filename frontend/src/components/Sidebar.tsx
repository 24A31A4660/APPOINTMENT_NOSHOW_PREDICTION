import { NavLink } from 'react-router-dom';
import {
  LayoutGrid, Database, CalendarDays, BrainCircuit, Files,
  Sparkles, SlidersHorizontal, ChartNoAxesCombined, ChartPie,
  Activity, ListChecks, Calculator, Scale, BookOpen, Info,
  ChevronDown, ChevronRight, Users, FileText,
} from 'lucide-react';
import { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { SIDEBAR_CONFIG } from '../config/permissions';
import styles from './Sidebar.module.css';

const ICON_BY_ID: Record<string, React.ReactNode> = {
  dashboard: <LayoutGrid size={16} strokeWidth={1.6} />,
  dataset: <Database size={16} strokeWidth={1.6} />,
  appointments: <CalendarDays size={16} strokeWidth={1.6} />,
  predict: <BrainCircuit size={16} strokeWidth={1.6} />,
  batch: <Files size={16} strokeWidth={1.6} />,
  explainability: <Sparkles size={16} strokeWidth={1.6} />,
  'what-if': <SlidersHorizontal size={16} strokeWidth={1.6} />,
  uncertainty: <Activity size={16} strokeWidth={1.6} />,
  leaderboard: <ChartNoAxesCombined size={16} strokeWidth={1.6} />,
  performance: <ChartPie size={16} strokeWidth={1.6} />,
  ablation: <SlidersHorizontal size={16} strokeWidth={1.6} />,
  monitoring: <Activity size={16} strokeWidth={1.6} />,
  interventions: <ListChecks size={16} strokeWidth={1.6} />,
  simulator: <Calculator size={16} strokeWidth={1.6} />,
  fairness: <Scale size={16} strokeWidth={1.6} />,
  limitations: <Info size={16} strokeWidth={1.6} />,
  help: <BookOpen size={16} strokeWidth={1.6} />,
  users: <Users size={16} strokeWidth={1.6} />,
  audit: <FileText size={16} strokeWidth={1.6} />,
};

interface SidebarProps {
  collapsed: boolean;
}

export default function Sidebar({ collapsed }: SidebarProps) {
  const [collapsedSections, setCollapsedSections] = useState<Set<string>>(new Set());
  const { hasPermission } = useAuth();

  const toggleSection = (section: string) => {
    setCollapsedSections((prev) => {
      const next = new Set(prev);
      if (next.has(section)) next.delete(section);
      else next.add(section);
      return next;
    });
  };

  return (
    <aside className={`${styles.sidebar} ${collapsed ? styles.collapsed : ''}`}>
      <nav className={styles.nav}>
        {SIDEBAR_CONFIG.map(({ section, items }) => {
          // Filter items by permission — keep items with no permission requirement
          const visible = items.filter(
            (item) => !item.permission || hasPermission(item.permission),
          );
          if (visible.length === 0) return null;

          return (
            <div key={section} className={styles.section}>
              {!collapsed && (
                <button
                  className={styles.sectionHeader}
                  onClick={() => toggleSection(section)}
                  aria-expanded={!collapsedSections.has(section)}
                >
                  <span>{section}</span>
                  {collapsedSections.has(section)
                    ? <ChevronRight size={11} strokeWidth={2} />
                    : <ChevronDown size={11} strokeWidth={2} />}
                </button>
              )}
              {(!collapsedSections.has(section) || collapsed) && (
                <ul className={styles.list}>
                  {visible.map((item) => (
                    <li key={item.id}>
                      <NavLink
                        to={item.to}
                        end={item.to === '/'}
                        className={({ isActive }) =>
                          `${styles.navItem} ${isActive ? styles.active : ''}`
                        }
                        title={collapsed ? item.label : undefined}
                      >
                        <span className={styles.icon} aria-hidden="true">{ICON_BY_ID[item.id]}</span>
                        {!collapsed && <span className={styles.label}>{item.label}</span>}
                      </NavLink>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </nav>
    </aside>
  );
}
