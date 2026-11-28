import '@testing-library/jest-dom/vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider } from '../contexts/AuthContext';
import Dashboard from '../pages/Dashboard';
import { BRAND } from '../config/brand';

const tokensCss = readFileSync(resolve(__dirname, '../styles/tokens.css'), 'utf8');
const kpiCss = readFileSync(resolve(__dirname, '../components/KpiCard.module.css'), 'utf8');

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.trim().replace('#', '');
  const full = clean.length === 3 ? clean.split('').map((c) => c + c).join('') : clean;
  const num = Number.parseInt(full, 16);
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

function relativeLuminance([r, g, b]: [number, number, number]): number {
  const linear = [r, g, b].map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
}

function contrastRatio(fgHex: string, bgHex: string): number {
  const l1 = relativeLuminance(hexToRgb(fgHex));
  const l2 = relativeLuminance(hexToRgb(bgHex));
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

function extractVar(block: string, varName: string): string {
  const m = block.match(new RegExp(`${varName}:\\s*(#[0-9a-fA-F]{3,8})`));
  if (!m) throw new Error(`Missing hex token ${varName}`);
  return m[1];
}

describe('KPI & Dashboard Metric Token Contrast', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
    vi.spyOn(globalThis, 'fetch').mockImplementation(
      async () =>
        new Response(
          JSON.stringify({
            role: 'admin',
            selected_date: '2016-06-08',
            widgets: ['kpis', 'risk_distribution', 'model_performance', 'insights', 'system_health'],
            safety_notice: 'Risk scores support decisions. They never cancel appointments or deny care.',
            kpis: [
              { id: 'total_appointments', label: 'Total Appointments', value: 110527, subtitle: '2016-04-29 – 2016-06-08', color: 'blue' },
              { id: 'unique_patients', label: 'Unique Patients', value: 62299, subtitle: 'Distinct patient IDs', color: 'purple' },
              { id: 'attended', label: 'Attended', value: 88208, subtitle: 'Showed up', color: 'green' },
              { id: 'noshows', label: 'No-Shows', value: 22319, subtitle: '20.2% of appointments', color: 'red' },
              { id: 'selected_model', label: 'Selected Model', value: 'LightGBM', subtitle: '14 models compared', color: 'blue' },
              { id: 'pr_auc', label: 'PR-AUC', value: '36.4%', subtitle: 'Test set · primary metric', color: 'green' },
            ],
            risk_distribution: { total: 21986, buckets: [{ label: 'Low Risk', key: 'low', count: 15025, pct: 68.3 }] },
            model_performance: { selected_model: 'LightGBM', pr_auc: 0.3642, roc_auc: 0.7396, recall: 0.8757, precision: 0.2764, f1: 0.4202, threshold: 0.15 },
            insights: [{ id: 'noshow_rate', color: '#0284C7', text: '20.2% overall no-show rate' }],
            system_health: { active_users: 6, last_model_retrain_date: '2026-11-28', training_mode: 'quick', drift_status: { status_label: 'Healthy', alert: false }, latest_audit_events: [] },
          }),
          { status: 200 },
        ),
    );
  });

  it('guarantees WCAG AA contrast for KPI and Model Performance Overview tokens in both light and dark themes', () => {
    expect(kpiCss).not.toMatch(/::after/);
    expect(kpiCss).not.toMatch(/linear-gradient/);
    expect(kpiCss).toMatch(/var\(--kpi-bg/);
    expect(kpiCss).toMatch(/var\(--kpi-label/);
    expect(kpiCss).toMatch(/var\(--kpi-value/);
    expect(kpiCss).toMatch(/var\(--kpi-sub/);

    const metricVars = [
      '--metric-blue',
      '--metric-green',
      '--metric-amber',
      '--metric-purple',
      '--metric-cyan',
      '--metric-danger',
      '--metric-neutral',
    ];

    // Light theme checks against --kpi-bg and --card-bg-green (Model Performance card)
    const lightBlock = tokensCss.split('@media (prefers-color-scheme: dark)')[0];
    const lightKpiBg = extractVar(lightBlock, '--kpi-bg');
    const lightGreenCardBg = extractVar(lightBlock, '--card-bg-green');
    expect(contrastRatio(extractVar(lightBlock, '--kpi-label'), lightKpiBg)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(extractVar(lightBlock, '--kpi-value'), lightKpiBg)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(extractVar(lightBlock, '--kpi-sub'), lightKpiBg)).toBeGreaterThanOrEqual(4.5);
    for (const mv of metricVars) {
      expect(contrastRatio(extractVar(lightBlock, mv), lightGreenCardBg)).toBeGreaterThanOrEqual(4.5);
    }

    // Dark theme checks against --kpi-bg (#132A3E) and --card-bg-green (#102B25)
    const darkBlock = tokensCss.split(":root[data-theme='dark']")[1];
    const darkKpiBg = extractVar(darkBlock, '--kpi-bg');
    const darkGreenCardBg = extractVar(darkBlock, '--card-bg-green');
    expect(contrastRatio(extractVar(darkBlock, '--kpi-label'), darkKpiBg)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(extractVar(darkBlock, '--kpi-value'), darkKpiBg)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(extractVar(darkBlock, '--kpi-sub'), darkKpiBg)).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio(extractVar(darkBlock, '--card-title'), darkGreenCardBg)).toBeGreaterThanOrEqual(4.5);
    for (const mv of metricVars) {
      expect(contrastRatio(extractVar(darkBlock, mv), darkGreenCardBg)).toBeGreaterThanOrEqual(4.5);
    }
  });

  it('renders admin 6-column KPI grid and Model Performance Overview without Recall/F1 duplicate KPI cards', async () => {
    localStorage.setItem(BRAND.storageTokenKey, 'tok');
    localStorage.setItem(BRAND.storageUserKey, JSON.stringify({ id: 1, username: 'admin', role: 'admin' }));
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

    expect(await screen.findByText((110527).toLocaleString())).toBeInTheDocument();
    const kpiSection = screen.getByLabelText('Key metrics');
    expect(kpiSection).toHaveAttribute('data-cols', '6');
    expect(kpiSection.children).toHaveLength(6);
    expect(screen.getByText('Model Performance Overview')).toBeInTheDocument();
    expect(screen.getByText('System Health & Governance')).toBeInTheDocument();
  });
});
