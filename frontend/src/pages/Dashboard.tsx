import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  AlertCircle,
  BrainCircuit,
  CalendarDays,
  ChartNoAxesCombined,
  CheckCircle,
  Database,
  LayoutGrid,
  TrendingUp,
  Users,
} from 'lucide-react';
import { fetchDashboard } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import {
  SAFETY_NOTICE,
  getRoleDashboardSpec,
  type DashboardWidgetId,
} from '../config/dashboardConfig';
import KpiCard from '../components/KpiCard';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';
import {
  BatchShortcutWidget,
  DriftStatusWidget,
  FairnessSummaryWidget,
  FollowUpQueueWidget,
  HighRiskAppointmentsWidget,
  InsightsWidget,
  InterventionSummaryWidget,
  ModelPerformanceWidget,
  OperationalCountsWidget,
  RiskCountsWidget,
  RiskDistributionWidget,
  RiskDriversWidget,
  SystemHealthWidget,
  UpcomingAppointmentsWidget,
} from '../components/DashboardWidgets';
import styles from './Dashboard.module.css';

interface ApiKpiItem {
  id: string;
  label: string;
  value: string | number | null;
  subtitle?: string;
  color?: 'blue' | 'green' | 'amber' | 'red' | 'purple' | 'cyan';
  to?: string;
}

const KPI_ICONS: Record<string, React.ReactNode> = {
  total_appointments: <CalendarDays size={18} strokeWidth={1.6} />,
  unique_patients: <Users size={18} strokeWidth={1.6} />,
  attended: <CheckCircle size={18} strokeWidth={1.6} />,
  noshows: <AlertCircle size={18} strokeWidth={1.6} />,
  noshow_rate: <TrendingUp size={18} strokeWidth={1.6} />,
  selected_model: <BrainCircuit size={18} strokeWidth={1.6} />,
  pr_auc: <ChartNoAxesCombined size={18} strokeWidth={1.6} />,
  roc_auc: <TrendingUp size={18} strokeWidth={1.6} />,
  recall: <AlertCircle size={18} strokeWidth={1.6} />,
  precision: <CheckCircle size={18} strokeWidth={1.6} />,
  f1: <Database size={18} strokeWidth={1.6} />,
  threshold: <ChartNoAxesCombined size={18} strokeWidth={1.6} />,
};

function formatKpiValue(val: string | number | null | undefined): string {
  if (val == null || val === 'N/A') return '—';
  if (typeof val === 'number') return val.toLocaleString();
  return String(val);
}

export default function Dashboard() {
  const { user } = useAuth();
  const spec = getRoleDashboardSpec(user?.role);
  const [selectedDate, setSelectedDate] = useState<string>('');

  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard', user?.role, spec.hasDateSelector ? selectedDate : 'all'],
    queryFn: () => fetchDashboard(spec.hasDateSelector && selectedDate ? selectedDate : undefined),
    refetchInterval: 60_000,
  });

  const payload = (data ?? {}) as Record<string, any>;
  const apiWidgets: readonly string[] = Array.isArray(payload.widgets) ? payload.widgets : spec.widgets;
  const activeWidgets = spec.widgets.filter((w) => apiWidgets.includes(w));
  const kpis: ApiKpiItem[] = Array.isArray(payload.kpis) ? payload.kpis : [];
  const availableDates: string[] = Array.isArray(payload.available_dates) ? payload.available_dates : [];
  const effectiveDate = selectedDate || payload.selected_date || '';

  if (error) {
    return (
      <div style={{ padding: 24, color: 'var(--color-error-text, #DC2626)' }}>
        <strong>API Error:</strong> {String(error)}
        <p style={{ color: 'var(--color-text-secondary, #475B53)', marginTop: 8, fontSize: '0.8rem' }}>
          Make sure the backend is running: <code>python -m uvicorn backend.main:app --reload</code>
        </p>
      </div>
    );
  }

  const renderWidget = (widgetId: DashboardWidgetId) => {
    if (isLoading) {
      return (
        <Card key={widgetId} title="Loading…" tint="none">
          <SkeletonBlock lines={4} />
        </Card>
      );
    }

    switch (widgetId) {
      case 'risk_distribution':
        return <RiskDistributionWidget key={widgetId} data={payload.risk_distribution} />;
      case 'model_performance':
        return <ModelPerformanceWidget key={widgetId} model={payload.model_performance ?? payload.model} />;
      case 'insights':
        return <InsightsWidget key={widgetId} insights={payload.insights ?? []} />;
      case 'system_health':
        return <SystemHealthWidget key={widgetId} health={payload.system_health} />;
      case 'risk_counts':
        return <RiskCountsWidget key={widgetId} riskCounts={payload.risk_counts} />;
      case 'high_risk_appointments':
        return <HighRiskAppointmentsWidget key={widgetId} items={payload.high_risk_appointments ?? []} />;
      case 'risk_drivers':
        return <RiskDriversWidget key={widgetId} riskDrivers={payload.risk_drivers} />;
      case 'follow_up_queue':
        return <FollowUpQueueWidget key={widgetId} queue={payload.follow_up_queue ?? []} />;
      case 'intervention_summary':
        return <InterventionSummaryWidget key={widgetId} summary={payload.intervention_summary} />;
      case 'batch_shortcut':
        return <BatchShortcutWidget key={widgetId} shortcut={payload.batch_shortcut} />;
      case 'operational_counts':
        return <OperationalCountsWidget key={widgetId} counts={payload.operational_counts} />;
      case 'upcoming_appointments':
        return <UpcomingAppointmentsWidget key={widgetId} items={payload.upcoming_appointments ?? []} />;
      case 'fairness_summary':
        return <FairnessSummaryWidget key={widgetId} fairness={payload.fairness_summary} />;
      case 'drift_status':
        return <DriftStatusWidget key={widgetId} drift={payload.drift_status} />;
      default:
        return null;
    }
  };

  const secondaryWidgets = activeWidgets.filter((w) => w !== 'kpis');

  return (
    <div className={styles.page}>
      <PageHeader
        title={spec.title}
        subtitle={spec.subtitle}
        icon={<LayoutGrid size={18} strokeWidth={1.6} />}
        actions={
          spec.hasDateSelector && availableDates.length > 0 ? (
            <div className={styles.dateControlWrap}>
              <label htmlFor="dashboard-date-select" className={styles.dateLabel}>
                Schedule date (dataset)
              </label>
              <select
                id="dashboard-date-select"
                className={styles.dateSelect}
                value={effectiveDate}
                onChange={(e) => setSelectedDate(e.target.value)}
              >
                {[...availableDates].reverse().map((d, idx) => (
                  <option key={d} value={d}>
                    {d}{idx === 0 ? ' (Latest in data)' : ''}
                  </option>
                ))}
              </select>
            </div>
          ) : undefined
        }
      />

      {activeWidgets.includes('kpis') && (
        <section
          aria-label="Key metrics"
          className={styles.kpiGrid}
          data-cols={spec.kpiCols}
        >
          {isLoading
            ? Array.from({ length: spec.kpiCols }).map((_, i) => (
                <Card key={`sk-${i}`} tint="none">
                  <SkeletonBlock lines={3} />
                </Card>
              ))
            : kpis.map((kpi) => (
                <KpiCard
                  key={kpi.id}
                  icon={KPI_ICONS[kpi.id] ?? <CalendarDays size={18} strokeWidth={1.6} />}
                  title={kpi.label}
                  subtitle={kpi.subtitle}
                  value={formatKpiValue(kpi.value)}
                  color={kpi.color ?? 'blue'}
                  to={kpi.to}
                />
              ))}
        </section>
      )}

      {secondaryWidgets.length > 0 && (
        <section className={styles.widgetsGrid} aria-label="Role widgets">
          {secondaryWidgets.map((w) => renderWidget(w))}
        </section>
      )}

      <div role="note" className={styles.safetyNotice}>
        {payload.safety_notice ?? SAFETY_NOTICE}
      </div>
    </div>
  );
}
