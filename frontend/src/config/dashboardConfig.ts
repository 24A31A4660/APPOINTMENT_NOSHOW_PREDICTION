/* frontend/src/config/dashboardConfig.ts — Role-specific widget & layout config */
import type { RoleName } from './permissions';

export type DashboardWidgetId =
  | 'kpis'
  | 'risk_distribution'
  | 'model_performance'
  | 'insights'
  | 'system_health'
  | 'risk_counts'
  | 'high_risk_appointments'
  | 'risk_drivers'
  | 'follow_up_queue'
  | 'intervention_summary'
  | 'batch_shortcut'
  | 'operational_counts'
  | 'upcoming_appointments'
  | 'fairness_summary'
  | 'drift_status';

export interface RoleDashboardSpec {
  title: string;
  subtitle: string;
  kpiCols: 3 | 4 | 6;
  hasDateSelector: boolean;
  widgets: readonly DashboardWidgetId[];
}

export const SAFETY_NOTICE =
  'Risk scores support decisions. They never cancel appointments or deny care.';

export const ROLE_DASHBOARD_CONFIG: Record<RoleName, RoleDashboardSpec> = {
  admin: {
    title: 'System & Cohort Dashboard',
    subtitle: 'Platform operations, calibrated model metrics, and audit governance',
    kpiCols: 6,
    hasDateSelector: false,
    widgets: ['kpis', 'risk_distribution', 'model_performance', 'insights', 'system_health'],
  },
  clinician: {
    title: 'Clinical Risk Dashboard',
    subtitle: 'Selected-date patient no-show risk triage and key SHAP drivers',
    kpiCols: 3,
    hasDateSelector: true,
    widgets: ['kpis', 'risk_counts', 'high_risk_appointments', 'risk_drivers'],
  },
  care_coordinator: {
    title: 'Care Coordination Dashboard',
    subtitle: 'Follow-up outreach queue and intervention workflow status',
    kpiCols: 3,
    hasDateSelector: true,
    widgets: ['kpis', 'follow_up_queue', 'intervention_summary', 'batch_shortcut'],
  },
  front_desk: {
    title: 'Front Desk Check-In Dashboard',
    subtitle: 'Operational readiness, pending reminders, and upcoming schedule view',
    kpiCols: 3,
    hasDateSelector: true,
    widgets: ['kpis', 'operational_counts', 'upcoming_appointments'],
  },
  analyst: {
    title: 'Model & Fairness Analytics',
    subtitle: 'Evaluation performance, subgroup fairness, and population drift',
    kpiCols: 6,
    hasDateSelector: false,
    widgets: ['kpis', 'risk_distribution', 'fairness_summary', 'drift_status'],
  },
  viewer: {
    title: 'Cohort Overview',
    subtitle: 'Aggregate attendance rates and calibrated risk summary',
    kpiCols: 4,
    hasDateSelector: false,
    widgets: ['kpis', 'risk_distribution', 'insights'],
  },
};

export function getRoleDashboardSpec(role: string | undefined): RoleDashboardSpec {
  if (role && role in ROLE_DASHBOARD_CONFIG) {
    return ROLE_DASHBOARD_CONFIG[role as RoleName];
  }
  return ROLE_DASHBOARD_CONFIG.viewer;
}
