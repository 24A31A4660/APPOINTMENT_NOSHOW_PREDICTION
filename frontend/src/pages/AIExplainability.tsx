/* pages/AIExplainability.tsx */
import { useQuery } from '@tanstack/react-query';
import { Sparkles } from 'lucide-react';
import { fetchFeatureImportance } from '../services/api';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export default function AIExplainability() {
  const { data, isLoading } = useQuery({ queryKey: ['feature-importance'], queryFn: fetchFeatureImportance });
  const rows = ((data as any)?.data ?? []).slice(0, 15);

  const chartData = rows.map((r: any) => ({
    name: String(r.feature).replace(/_/g, ' '),
    value: parseFloat(r.importance_mean ?? 0),
    std: parseFloat(r.importance_std ?? 0),
  }));

  return (
    <div>
      <PageHeader
        title="AI Explainability"
        subtitle="Permutation feature importance — global model explanations"
        icon={<Sparkles size={18} strokeWidth={1.6} />}
      />

      <div style={{ padding: '10px 14px', background: 'rgba(237,231,255,0.5)', border: '1px solid rgba(139,92,246,0.15)', borderRadius: 10, fontSize: '0.78rem', color: '#5B4E8D', marginBottom: 16, lineHeight: 1.5 }}>
        <strong>Interpretation:</strong> Permutation importance measures how much model performance (PR-AUC) drops when a feature's values are shuffled.
        Higher = more important. These are predictive associations, not causal relationships.
        Individual explanations are available on the Individual Prediction page.
      </div>

      {isLoading ? <SkeletonBlock lines={8} /> : rows.length === 0 ? (
        <div style={{ padding: 20, color: '#9BA8A3' }}>No feature importance data. Train the model first.</div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
          <Card title="Top 15 Features by Importance" tint="lavender">
            <ResponsiveContainer width="100%" height={340}>
              <BarChart data={chartData} layout="vertical" margin={{ left: 10, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(37,152,208,0.1)" />
                <XAxis type="number" tick={{ fontSize: 9, fill: '#6B7772' }} />
                <YAxis dataKey="name" type="category" width={160} tick={{ fontSize: 10, fill: '#3A5A6E' }} />
                <Tooltip contentStyle={{ fontSize: '0.75rem', borderRadius: 8 }} formatter={((v: unknown) => [Number(v).toFixed(5), 'Importance']) as any} />
                <Bar dataKey="value" fill="#8B5CF6" radius={[0, 4, 4, 0]} name="Importance" />
              </BarChart>
            </ResponsiveContainer>
          </Card>

          <Card title="Feature Importance Table" tint="blue">
            <div style={{ overflowY: 'auto', maxHeight: 350 }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
                <thead>
                  <tr style={{ background: 'rgba(220,236,249,0.5)', position: 'sticky', top: 0 }}>
                    <th style={{ padding: '7px 10px', textAlign: 'left', fontSize: '0.7rem', fontWeight: 600, color: '#6B7772', borderBottom: '1px solid rgba(37,152,208,0.1)' }}>Feature</th>
                    <th style={{ padding: '7px 10px', textAlign: 'right', fontSize: '0.7rem', fontWeight: 600, color: '#6B7772', borderBottom: '1px solid rgba(37,152,208,0.1)' }}>Mean Δ PR-AUC</th>
                    <th style={{ padding: '7px 10px', textAlign: 'right', fontSize: '0.7rem', fontWeight: 600, color: '#6B7772', borderBottom: '1px solid rgba(37,152,208,0.1)' }}>Std Dev</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r: any, i: number) => (
                    <tr key={r.feature} style={{ background: i % 2 === 1 ? 'rgba(248,251,255,0.8)' : 'white' }}>
                      <td style={{ padding: '6px 10px', color: '#3A5A6E' }}>{String(r.feature).replace(/_/g, ' ')}</td>
                      <td style={{ padding: '6px 10px', textAlign: 'right', fontWeight: 600, color: '#8B5CF6' }}>{Number(r.importance_mean).toFixed(5)}</td>
                      <td style={{ padding: '6px 10px', textAlign: 'right', color: '#9BA8A3' }}>±{Number(r.importance_std).toFixed(5)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
