/* pages/PerformanceAnalytics.tsx */
import { useQuery } from '@tanstack/react-query';
import { ChartPie } from 'lucide-react';
import { fetchModelMetrics } from '../services/api';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';

export default function PerformanceAnalytics() {
  const { data: metrics, isLoading } = useQuery({ queryKey: ['model-metrics'], queryFn: fetchModelMetrics });
  // ablation data available on AblationStudy page

  const m = metrics as any;
  const pct = (v: unknown) => v != null ? `${(Number(v) * 100).toFixed(2)}%` : '—';

  return (
    <div>
      <PageHeader
        title="Performance Analytics"
        subtitle="Final model evaluation on held-out test set"
        icon={<ChartPie size={18} strokeWidth={1.6} />}
      />

      {isLoading ? <SkeletonBlock lines={8} /> : !m?.model ? (
        <div style={{ padding: 20, color: '#9BA8A3', fontSize: '0.85rem' }}>
          No metrics available. Train the model first.
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12 }}>
            {[
              { label: 'PR-AUC (primary)', value: pct(m.pr_auc), color: '#0095FF', desc: 'Main selection metric' },
              { label: 'ROC-AUC', value: pct(m.roc_auc), color: '#19B947', desc: 'Discrimination ability' },
              { label: 'Recall', value: pct(m.recall), color: '#F59E0B', desc: 'No-show detection rate' },
              { label: 'Precision', value: pct(m.precision), color: '#8B5CF6', desc: 'Positive predictive value' },
              { label: 'F1-Score', value: pct(m.f1), color: '#06B6D4', desc: 'Harmonic mean P&R' },
              { label: 'F2-Score', value: pct(m.f2), color: '#FF5268', desc: 'Recall-weighted F' },
              { label: 'MCC', value: m.mcc != null ? Number(m.mcc).toFixed(4) : '—', color: 'var(--kpi-value)', desc: 'Matthew Corr. Coef.' },
              { label: 'Brier Score', value: m.brier != null ? Number(m.brier).toFixed(4) : '—', color: 'var(--kpi-value)', desc: 'Calibration quality' },
            ].map(({ label, value, color, desc }) => (
              <div key={label} style={{ padding: '14px', background: 'var(--kpi-bg)', borderRadius: 12, border: '1px solid var(--kpi-border)' }}>
                <div style={{ fontSize: '0.68rem', color: 'var(--kpi-label)', marginBottom: 4, textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 600 }}>{label}</div>
                <div style={{ fontSize: '1.4rem', fontWeight: 700, color, letterSpacing: '-0.03em', lineHeight: 1.1 }}>{value}</div>
                <div style={{ fontSize: '0.68rem', color: 'var(--kpi-sub)', marginTop: 4 }}>{desc}</div>
              </div>
            ))}
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
            <Card title="Confusion Matrix" tint="blue">
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, maxWidth: 300 }}>
                {[
                  { label: 'True Negative', value: m.tn, color: '#19B947', desc: 'Correctly predicted Show' },
                  { label: 'False Positive', value: m.fp, color: '#F59E0B', desc: 'Predicted No-Show, Actually Showed' },
                  { label: 'False Negative', value: m.fn, color: '#FF5268', desc: 'Predicted Show, Actually No-Show' },
                  { label: 'True Positive', value: m.tp, color: '#0095FF', desc: 'Correctly predicted No-Show' },
                ].map(({ label, value, color, desc }) => (
                  <div key={label} style={{ padding: 12, borderRadius: 10, background: `${color}15`, border: `1px solid ${color}30`, textAlign: 'center' }}>
                    <div style={{ fontSize: '1.4rem', fontWeight: 700, color }}>{value?.toLocaleString() ?? '—'}</div>
                    <div style={{ fontSize: '0.68rem', fontWeight: 600, color, marginTop: 2 }}>{label}</div>
                    <div style={{ fontSize: '0.62rem', color: '#9BA8A3', marginTop: 2 }}>{desc}</div>
                  </div>
                ))}
              </div>
            </Card>

            <Card title="Model Info" tint="green">
              {[
                ['Selected Model', m.model],
                ['Training Mode', m.mode === 'quick' ? 'Quick (fewer estimators)' : 'Full'],
                ['Optimal Threshold', m.threshold != null ? Number(m.threshold).toFixed(4) : '—'],
                ['FN Cost Weight', m.fn_cost ?? '—'],
                ['FP Cost Weight', m.fp_cost ?? '—'],
                ['Brier (uncalibrated)', m.brier_uncalibrated != null ? Number(m.brier_uncalibrated).toFixed(4) : '—'],
                ['Brier (calibrated)', m.brier_calibrated != null ? Number(m.brier_calibrated).toFixed(4) : '—'],
                ['Val PR-AUC', pct(m.val_pr_auc)],
              ].map(([label, value]) => (
                <div key={label} style={{ display: 'flex', justifyContent: 'space-between', padding: '5px 0', borderBottom: '1px solid var(--color-border-subtle)', fontSize: '0.78rem' }}>
                  <span style={{ color: 'var(--card-subtitle)' }}>{label}</span>
                  <span style={{ fontWeight: 600, color: 'var(--card-title)' }}>{String(value ?? '—')}</span>
                </div>
              ))}
              <p style={{ marginTop: 8, fontSize: '0.68rem', color: 'var(--card-subtitle)', lineHeight: 1.4 }}>
                Threshold optimized on calibration set (not test set).
                All test metrics computed after model selection.
              </p>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
