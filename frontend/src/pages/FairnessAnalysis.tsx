/* pages/FairnessAnalysis.tsx */
import { useQuery } from '@tanstack/react-query';
import { Scale } from 'lucide-react';
import { fetchFairness } from '../services/api';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';

export default function FairnessAnalysis() {
  const { data, isLoading } = useQuery({ queryKey: ['fairness'], queryFn: fetchFairness });
  const rows = (data as any)?.data ?? [];
  const note = (data as any)?.note ?? '';
  const pct = (v: unknown) => v != null ? `${(Number(v) * 100).toFixed(2)}%` : '—';

  return (
    <div>
      <PageHeader
        title="Fairness Analysis"
        subtitle="Group-level performance metrics — descriptive statistics only"
        icon={<Scale size={18} strokeWidth={1.6} />}
      />

      <div style={{ padding: '10px 14px', background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.2)', borderRadius: 10, fontSize: '0.78rem', color: '#92400E', marginBottom: 16, lineHeight: 1.5 }}>
        ⚠ {note || 'Group metrics are descriptive. Never deny or restrict healthcare access based on predictions. Human oversight required.'}
      </div>

      {isLoading ? <SkeletonBlock lines={6} /> : rows.length === 0 ? (
        <div style={{ padding: 20, color: '#9BA8A3', fontSize: '0.85rem' }}>
          Fairness data not available. Train the model first.
        </div>
      ) : (
        <Card title="Group Performance Comparison" tint="blue">
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
              <thead>
                <tr style={{ background: 'rgba(220,236,249,0.5)' }}>
                  {['Group', 'N', 'Precision', 'Recall', 'F1', 'PR-AUC', 'ROC-AUC', 'FPR', 'FNR'].map((h) => (
                    <th key={h} style={{ padding: '8px 12px', textAlign: 'left', fontSize: '0.72rem', fontWeight: 600, color: '#6B7772', borderBottom: '1px solid rgba(37,152,208,0.1)', whiteSpace: 'nowrap' }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r: any, i: number) => {
                  const fpr = r.fp != null && r.tn != null ? r.fp / (r.fp + r.tn + 1e-9) : null;
                  const fnr = r.fn != null && r.tp != null ? r.fn / (r.fn + r.tp + 1e-9) : null;
                  return (
                    <tr key={r.group} style={{ background: i % 2 === 1 ? 'rgba(248,251,255,0.8)' : 'white' }}>
                      <td style={{ padding: '7px 12px', fontWeight: 600, color: '#15231D' }}>{r.group}</td>
                      <td style={{ padding: '7px 12px', color: '#6B7772' }}>{r.n?.toLocaleString()}</td>
                      <td style={{ padding: '7px 12px' }}>{pct(r.precision)}</td>
                      <td style={{ padding: '7px 12px' }}>{pct(r.recall)}</td>
                      <td style={{ padding: '7px 12px' }}>{pct(r.f1)}</td>
                      <td style={{ padding: '7px 12px' }}>{pct(r.pr_auc)}</td>
                      <td style={{ padding: '7px 12px' }}>{pct(r.roc_auc)}</td>
                      <td style={{ padding: '7px 12px' }}>{fpr != null ? pct(fpr) : '—'}</td>
                      <td style={{ padding: '7px 12px' }}>{fnr != null ? pct(fnr) : '—'}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p style={{ marginTop: 12, fontSize: '0.72rem', color: '#9BA8A3', lineHeight: 1.5 }}>
            Groups evaluated: Gender (Female/Male) and Age (Child 0-17, Adult 18-64, Senior 65+).
            Sample size limitations may affect metric reliability for small groups.
            These statistics describe model behavior on historical data and do not establish causation.
          </p>
        </Card>
      )}
    </div>
  );
}
