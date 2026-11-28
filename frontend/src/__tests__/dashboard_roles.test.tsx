import '@testing-library/jest-dom/vitest';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../contexts/AuthContext';
import Dashboard from '../pages/Dashboard';
import { BRAND } from '../config/brand';
import {
  ROLE_DASHBOARD_CONFIG,
  SAFETY_NOTICE,
} from '../config/dashboardConfig';
import type { RoleName } from '../config/permissions';

function buildMockPayload(role: RoleName) {
  const base = {
    role,
    selected_date: '2016-06-08',
    available_dates: ['2016-05-03', '2016-06-08'],
    widgets: [...ROLE_DASHBOARD_CONFIG[role].widgets],
    safety_notice: SAFETY_NOTICE,
  };

  switch (role) {
    case 'admin':
      return {
        ...base,
        kpis: [
          { id: 'total_appointments', label: 'Total Appointments', value: 110527, subtitle: '2016-04-29 – 2016-06-08', color: 'blue' },
          { id: 'unique_patients', label: 'Unique Patients', value: 62299, subtitle: 'Distinct', color: 'purple' },
          { id: 'attended', label: 'Attended', value: 88208, subtitle: 'Showed up', color: 'green' },
          { id: 'noshows', label: 'No-Shows', value: 22319, subtitle: '20.2%', color: 'red' },
          { id: 'selected_model', label: 'Selected Model', value: 'LightGBM', subtitle: '14 compared', color: 'blue' },
          { id: 'pr_auc', label: 'PR-AUC', value: '36.4%', subtitle: 'Test set', color: 'green' },
        ],
        risk_distribution: { total: 21986, buckets: [{ label: 'Low Risk', key: 'low', count: 15025, pct: 68.3 }] },
        model_performance: { pr_auc: 0.3642, roc_auc: 0.7396, recall: 0.8757, precision: 0.2764, f1: 0.4202, threshold: 0.15 },
        insights: [{ id: 'noshow_rate', color: '#0284C7', text: '20.2% no-show rate' }],
        system_health: {
          active_users: 6,
          last_model_retrain_date: '2026-11-28',
          training_mode: 'quick',
          drift_status: { status_label: 'Healthy', alert: false },
          latest_audit_events: [{ id: 1, username: 'admin', action: 'login_success', outcome: 'success', timestamp: '2026-11-28T10:00:00' }],
        },
      };
    case 'clinician':
      return {
        ...base,
        kpis: [
          { id: 'total_appointments', label: 'Total Appointments', value: 4479, subtitle: 'Appointments on 2016-06-08', color: 'blue' },
          { id: 'attended', label: 'Attended', value: 3705, subtitle: 'Recorded attended', color: 'green' },
          { id: 'noshows', label: 'No-Shows', value: 774, subtitle: '17.3% on selected date', color: 'red' },
        ],
        risk_counts: { selected_date: '2016-06-08', low: 4178, moderate: 280, high: 21, total: 4479 },
        high_risk_appointments: [
          {
            appointment_id: '5769074',
            patient_id: '9617346',
            age: 42,
            gender: 'F',
            scheduled_date: '2016-05-03',
            appointment_date: '2016-06-08',
            prob_noshow: 0.78,
            risk_category: 'High',
            link_params: { Age: '42', Gender: 'F' },
          },
        ],
        risk_drivers: {
          method: 'SHAP',
          drivers: [{ feature: 'consecutive_prev_noshows', label: 'Consecutive prior no-shows', count: 5, sample_size: 5, mean_shap: 0.847 }],
        },
      };
    case 'care_coordinator':
      return {
        ...base,
        kpis: [
          { id: 'total_appointments', label: 'Total Appointments', value: 4479, subtitle: 'Appointments on 2016-06-08', color: 'blue' },
          { id: 'attended', label: 'Attended', value: 3705, subtitle: 'Recorded attended', color: 'green' },
          { id: 'noshows', label: 'No-Shows', value: 774, subtitle: '17.3% on selected date', color: 'red' },
        ],
        follow_up_queue: [
          { appointment_id: '5770001', patient_id: '910023', appointment_date: '2016-06-08', prob_noshow: 0.72, risk_category: 'High', recommended_action: 'Follow-up call', intervention_status: 'pending', source: 'selected_date_roster' },
        ],
        intervention_summary: { planned: 50, done: 112, pending: 214, source_note: 'From queue' },
        batch_shortcut: { to: '/batch', label: 'Open Batch Prediction', description: 'Score roster CSV' },
      };
    case 'front_desk':
      return {
        ...base,
        kpis: [
          { id: 'total_appointments', label: 'Total Appointments', value: 4479, subtitle: 'Appointments on 2016-06-08', color: 'blue' },
          { id: 'attended', label: 'Attended', value: 3705, subtitle: 'Recorded attended', color: 'green' },
          { id: 'noshows', label: 'No-Shows', value: 774, subtitle: '17.3% on selected date', color: 'red' },
        ],
        operational_counts: { selected_date: '2016-06-08', reminders_pending: 2640, high_risk_flags: 21 },
        upcoming_appointments: [
          { appointment_ref: 'Appt #5769074', display_name: 'Patient #734612', date: '2016-06-08', time_label: 'Date-only slot', reminder_status: 'Pending', risk_flag: 'High' },
        ],
      };
    case 'analyst':
      return {
        ...base,
        kpis: [
          { id: 'pr_auc', label: 'PR-AUC', value: '36.4%', subtitle: 'Primary', color: 'blue' },
          { id: 'roc_auc', label: 'ROC-AUC', value: '74.0%', subtitle: 'Discrimination', color: 'green' },
          { id: 'recall', label: 'Recall', value: '87.6%', subtitle: 'Detection', color: 'amber' },
          { id: 'precision', label: 'Precision', value: '27.6%', subtitle: 'Positive', color: 'purple' },
          { id: 'f1', label: 'F1-Score', value: '42.0%', subtitle: 'Harmonic', color: 'cyan' },
          { id: 'threshold', label: 'Threshold', value: '0.15', subtitle: 'Cutoff', color: 'blue' },
        ],
        risk_distribution: { total: 21986, buckets: [{ label: 'Low Risk', key: 'low', count: 15025, pct: 68.3 }] },
        fairness_summary: {
          recall_gap: 0.2819,
          pr_auc_gap: 0.1317,
          groups: [{ group: 'Female', n: 14410, pr_auc: 0.3574, recall: 0.877, precision: 0.2709 }],
        },
        drift_status: { compared_date: '2016-06-08', reference_age_mean: 37.09, current_age_mean: 37.8, age_shift: 0.71, missing_pct: 0, alert: false, status_label: 'Healthy' },
      };
    case 'viewer':
      return {
        ...base,
        kpis: [
          { id: 'total_appointments', label: 'Total Appointments', value: 110527, subtitle: 'Cleaned cohort', color: 'blue' },
          { id: 'attended', label: 'Attended', value: 88208, subtitle: 'Showed up', color: 'green' },
          { id: 'noshows', label: 'No-Shows', value: 22319, subtitle: 'Missed visits', color: 'red' },
          { id: 'noshow_rate', label: 'No-Show Rate', value: '20.2%', subtitle: 'Cohort average', color: 'amber' },
        ],
        risk_distribution: { total: 21986, buckets: [{ label: 'Low Risk', key: 'low', count: 15025, pct: 68.3 }] },
        insights: [
          { id: 'noshow_rate', color: '#0284C7', text: '20.2% cohort no-show rate.' },
          { id: 'responsible_ai', color: '#8B5CF6', text: SAFETY_NOTICE },
        ],
      };
  }
}

describe('Role-Specific Dashboards', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
  });

  const allRoles: RoleName[] = [
    'admin',
    'clinician',
    'care_coordinator',
    'front_desk',
    'analyst',
    'viewer',
  ];

  it.each(allRoles)('renders exact KPI columns, allowed widgets, and safety notice for %s', async (role) => {
    const spec = ROLE_DASHBOARD_CONFIG[role];
    localStorage.setItem(BRAND.storageTokenKey, 'tok');
    localStorage.setItem(BRAND.storageUserKey, JSON.stringify({ id: 1, username: `u_${role}`, role }));

    vi.spyOn(globalThis, 'fetch').mockImplementation(
      async () => new Response(JSON.stringify(buildMockPayload(role)), { status: 200 }),
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <MemoryRouter>
        <QueryClientProvider client={qc}>
          <AuthProvider>
            <Dashboard />
          </AuthProvider>
        </QueryClientProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText(spec.title)).toBeInTheDocument();
    const firstKpi = buildMockPayload(role).kpis[0];
    const expectedFirstVal =
      typeof firstKpi.value === 'number' ? firstKpi.value.toLocaleString() : String(firstKpi.value);
    expect(await screen.findByText(expectedFirstVal)).toBeInTheDocument();
    expect(screen.getByRole('note')).toHaveTextContent(SAFETY_NOTICE);

    const kpiSection = screen.getByLabelText('Key metrics');
    expect(kpiSection).toHaveAttribute('data-cols', String(spec.kpiCols));
    expect(kpiSection.children).toHaveLength(spec.kpiCols);

    if (spec.hasDateSelector) {
      expect(screen.getByLabelText('Schedule date (dataset)')).toBeInTheDocument();
    } else {
      expect(screen.queryByLabelText('Schedule date (dataset)')).not.toBeInTheDocument();
    }

    if (role === 'clinician') {
      expect(screen.getByText('Predicted Risk Tiers')).toBeInTheDocument();
      expect(screen.getByText('Highest-Risk Appointments')).toBeInTheDocument();
      expect(screen.getByText('Top Risk Drivers (SHAP)')).toBeInTheDocument();
      expect(screen.queryByText('Unique Patients')).not.toBeInTheDocument();
      expect(screen.queryByText(/CARE methodology/i)).not.toBeInTheDocument();
    } else if (role === 'care_coordinator') {
      expect(screen.getByText('Follow-Up Outreach Queue')).toBeInTheDocument();
      expect(screen.getByText('Intervention Status')).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /Open Batch Prediction/i })).toBeInTheDocument();
    } else if (role === 'front_desk') {
      expect(screen.getByText('Check-In & Reminder Counts')).toBeInTheDocument();
      expect(screen.getByText('Upcoming Appointments')).toBeInTheDocument();
      expect(screen.queryByText('AI Insights')).not.toBeInTheDocument();
      expect(screen.queryByText('Appointment Risk Analytics')).not.toBeInTheDocument();
      expect(screen.queryByText(/SHAP/i)).not.toBeInTheDocument();
    } else if (role === 'analyst') {
      expect(screen.getByText('Fairness Summary')).toBeInTheDocument();
      expect(screen.getByText('Population & Drift Status')).toBeInTheDocument();
      expect(screen.queryByText('Model Performance Overview')).not.toBeInTheDocument();
      expect(screen.queryByText('Upcoming Appointments')).not.toBeInTheDocument();
    } else if (role === 'viewer') {
      expect(screen.getByText('Appointment Risk Analytics')).toBeInTheDocument();
      expect(screen.getByText('AI Insights')).toBeInTheDocument();
      expect(screen.queryByText('Model Performance Overview')).not.toBeInTheDocument();
      expect(screen.queryByText('Selected Model')).not.toBeInTheDocument();
    }
  });
});
