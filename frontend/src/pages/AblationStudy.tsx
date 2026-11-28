/* pages/AblationStudy.tsx */
import { useQuery } from '@tanstack/react-query';
import { SlidersHorizontal } from 'lucide-react';
import { fetchAblation } from '../services/api';
import { BRAND } from '../config/brand';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

const STAGE_LABELS: Record<string, string> = {
  A_raw_baseline: 'A: Raw Baseline',
  B_appointment_features: 'B: Appointment Features',
  C_patient_history: 'C: Patient History',
  D_class_weighting: 'D: Class Weighting',
  E_hyperparameter_optimization: 'E: Hyperopt',
  F_calibration: 'F: Calibration',
  G_cost_threshold: 'G: Cost Threshold',
  H_CARE_complete: 'H: CARE Complete',
};

export default function AblationStudy() {
  const { data, isLoading } = useQuery({ queryKey: ['ablation'], queryFn: fetchAblation });
  const rows = (data as any)?.data ?? [];
  const pct = (v: unknown) => v != null ? `${(Number(v) * 100).toFixed(2)}%` : '—';

  const chartData = rows.map((r: any) => ({
    name: STAGE_LABELS[r.stage] ?? r.stage,
    pr_auc: parseFloat(r.pr_auc ?? 0),
    recall: parseFloat(r.recall ?? 0),
    f1: parseFloat(r.f1 ?? 0),
  }));

  return (
    <div>
      <PageHeader
        title="Optimization & Ablation Study"
        subtitle={`Incremental contribution of each ${BRAND.methodologyName} component`}
        icon={<SlidersHorizontal size={18} strokeWidth={1.6} />}
      />

      {isLoading ? <SkeletonBlock lines={6} /> : rows.length === 0 ? (
        <div style={{ padding: 20, color: '#9BA8A3', fontSize: '0.85rem' }}>Ablation data not available. Train first.</div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <Card title="Ablation Study: PR-AUC Progression" subtitle="Each bar = one experiment; improvements tracked from baseline" tint="blue">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={chartData} margin={{ left: 10, right: 10, bottom: 40 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(37,152,208,0.1)" />
                <XAxis dataKey="name" tick={{ fontSize: 9, fill: '#6B7772' }} angle={-25} textAnchor="end" height={60} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 10, fill: '#6B7772' }} />
                <Tooltip contentStyle={{ fontSize: '0.75rem', borderRadius: 8 }} formatter={((v: unknown) => [Number(v).toFixed(4), '']) as any} />
                <Bar dataKey="pr_auc" fill="#2598D0" radius={[4, 4, 0, 0]} name="PR-AUC" />
                <Bar dataKey="recall" fill="#19B947" radius={[4, 4, 0, 0]} name="Recall" />
                <Bar dataKey="f1" fill="#F59E0B" radius={[4, 4, 0, 0]} name="F1" />
              </BarChart>
            </ResponsiveContainer>
          </Card>

          <div style={{ overflowX: 'auto', border: '1px solid rgba(37,152,208,0.1)', borderRadius: 12 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
              <thead>
                <tr style={{ background: 'rgba(220,236,249,0.5)' }}>
                  {['Stage', 'Val PR-AUC', 'Test PR-AUC', 'Recall', 'Precision', 'F1', 'Threshold'].map((h) => (
                    <th key={h} style={{ padding: '8px 12px', textAlign: 'left', fontSize: '0.72rem', fontWeight: 600, color: '#6B7772', borderBottom: '1px solid rgba(37,152,208,0.1)', whiteSpace: 'nowrap' }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r: any, i: number) => (
                  <tr key={r.stage} style={{ background: r.stage === 'H_CARE_complete' ? 'rgba(212,255,112,0.12)' : i % 2 === 1 ? 'rgba(248,251,255,0.8)' : 'white' }}>
                    <td style={{ padding: '7px 12px', fontWeight: r.stage === 'H_CARE_complete' ? 700 : 400, color: r.stage === 'H_CARE_complete' ? '#15803D' : '#3A5A6E', whiteSpace: 'nowrap' }}>
                      {STAGE_LABELS[r.stage] ?? r.stage}
                    </td>
                    <td style={{ padding: '7px 12px' }}>{pct(r.val_pr_auc)}</td>
                    <td style={{ padding: '7px 12px', fontWeight: 600, color: '#0095FF' }}>{pct(r.pr_auc)}</td>
                    <td style={{ padding: '7px 12px' }}>{pct(r.recall)}</td>
                    <td style={{ padding: '7px 12px' }}>{pct(r.precision)}</td>
                    <td style={{ padding: '7px 12px' }}>{pct(r.f1)}</td>
                    <td style={{ padding: '7px 12px' }}>{r.threshold != null ? Number(r.threshold).toFixed(3) : '0.5'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div style={{ padding: '12px 16px', background: 'rgba(220,236,249,0.4)', borderRadius: 10, fontSize: '0.78rem', color: '#3A5A6E', lineHeight: 1.6 }}>
            <strong>Methodology:</strong> Each stage uses the same chronological train/val/calibration/test splits.
            Model selection is always based on validation PR-AUC. Test metrics are reported for transparency but not used in selection.
            Improvements and regressions are reported honestly.
          </div>
        </div>
      )}
    </div>
  );
}
