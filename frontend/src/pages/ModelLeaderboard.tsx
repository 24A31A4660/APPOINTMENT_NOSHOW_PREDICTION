/* pages/ModelLeaderboard.tsx */
import { useQuery } from '@tanstack/react-query';
import { ChartNoAxesCombined, Download } from 'lucide-react';
import { useState } from 'react';
import { BarChart, Bar, Cell, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { fetchModels, fetchModelMetrics } from '../services/api';
import { BRAND } from '../config/brand';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';

type ModelRow = Record<string, unknown>;

const METRICS = ['val_pr_auc', 'pr_auc', 'roc_auc', 'recall', 'precision', 'f1', 'accuracy', 'mcc', 'brier'];
const METRIC_LABELS: Record<string, string> = {
  val_pr_auc: 'Val PR-AUC', pr_auc: 'Test PR-AUC', roc_auc: 'ROC-AUC',
  recall: 'Recall', precision: 'Precision', f1: 'F1', accuracy: 'Accuracy',
  mcc: 'MCC', brier: 'Brier Score',
};

export default function ModelLeaderboard() {
  const [sortKey, setSortKey] = useState('val_pr_auc');
  const [search, setSearch] = useState('');
  const { data: modelsData, isLoading } = useQuery({ queryKey: ['models'], queryFn: fetchModels });
  const { data: finalMetrics } = useQuery({ queryKey: ['model-metrics'], queryFn: fetchModelMetrics });

  const models: ModelRow[] = (modelsData as any)?.models ?? [];
  const filtered = models
    .filter((m) => !search || String(m.model).toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => {
      const av = Number(a[sortKey] ?? 0);
      const bv = Number(b[sortKey] ?? 0);
      return sortKey === 'brier' ? av - bv : bv - av;
    });

  const best = (finalMetrics as any)?.model;

  const pct = (v: unknown) => v != null ? `${(Number(v) * 100).toFixed(2)}%` : '—';

  const chartData = filtered.slice(0, 10).map((m) => ({
    name: String(m.model).replace(' Classifier', '').replace('Gradient ', 'GB '),
    value: Number((m as any)[sortKey] ?? 0),
    isWinner: m.model === best,
  }));

  return (
    <div>
      <PageHeader
        title="Model Leaderboard"
        subtitle={`Comparison of 14 ML/DL algorithm candidates — ${BRAND.name} (${BRAND.methodologyName} methodology)`}
        icon={<ChartNoAxesCombined size={18} strokeWidth={1.6} />}
        actions={
          models.length > 0 ? (
            <button
              onClick={() => {
                const csv = [Object.keys(models[0]).join(','), ...models.map((m) => Object.values(m).join(','))].join('\n');
                const a = document.createElement('a');
                a.href = URL.createObjectURL(new Blob([csv]));
                a.download = 'model_comparison.csv';
                a.click();
              }}
              style={{ display: 'flex', gap: 5, alignItems: 'center', padding: '7px 14px', borderRadius: 8, background: '#2598D0', color: 'white', border: 'none', fontSize: '0.78rem', fontWeight: 600, cursor: 'pointer' }}
            >
              <Download size={13} strokeWidth={2} /> Export CSV
            </button>
          ) : undefined
        }
      />

      {isLoading ? (
        <SkeletonBlock lines={8} />
      ) : models.length === 0 ? (
        <div style={{ padding: 24, background: 'rgba(245,158,11,0.08)', borderRadius: 10, color: '#92400E', fontSize: '0.85rem' }}>
          No model results yet. Run: <code>python -m ml.train --csv data/raw/KaggleV2-May-2016.csv --quick</code>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          {/* Controls */}
          <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
            <input
              placeholder="Search model…" value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid rgba(37,152,208,0.2)', fontSize: '0.78rem', fontFamily: 'inherit', background: 'rgba(248,251,255,0.8)', width: 180 }}
            />
            <select
              value={sortKey} onChange={(e) => setSortKey(e.target.value)}
              style={{ padding: '6px 10px', borderRadius: 8, border: '1px solid rgba(37,152,208,0.2)', fontSize: '0.78rem', fontFamily: 'inherit', background: 'rgba(248,251,255,0.8)' }}
            >
              {METRICS.map((k) => <option key={k} value={k}>{METRIC_LABELS[k]}</option>)}
            </select>
          </div>

          {/* Bar chart */}
          <Card title={`Model Comparison — ${METRIC_LABELS[sortKey]}`} tint="blue">
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={chartData} margin={{ left: 10, right: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(37,152,208,0.1)" />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#6B7772' }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 10, fill: '#6B7772' }} />
                <Tooltip
                  contentStyle={{ fontSize: '0.75rem', borderRadius: 8 }}
                  formatter={((v: unknown) => [Number(v).toFixed(4), METRIC_LABELS[sortKey]]) as any}
                />
                <Bar dataKey="value" radius={[4, 4, 0, 0]}>
                  {chartData.map((d, index) => (
                    <Cell key={index} fill={d.isWinner ? '#D4FF70' : '#2598D0'} stroke={d.isWinner ? '#15803D' : 'none'} strokeWidth={d.isWinner ? 2 : 0} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </Card>

          {/* Table */}
          <div style={{ overflowX: 'auto', border: '1px solid rgba(37,152,208,0.1)', borderRadius: 12 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
              <thead>
                <tr style={{ background: 'rgba(220,236,249,0.5)' }}>
                  <th style={th}>Rank</th>
                  <th style={th}>Model</th>
                  <th style={th}>Val PR-AUC ⭐</th>
                  <th style={th}>Test PR-AUC</th>
                  <th style={th}>ROC-AUC</th>
                  <th style={th}>Recall</th>
                  <th style={th}>Precision</th>
                  <th style={th}>F1</th>
                  <th style={th}>Train Time (s)</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((m, i) => {
                  const isWinner = m.model === best;
                  return (
                    <tr key={String(m.model)} style={{ background: isWinner ? 'rgba(212,255,112,0.12)' : i % 2 === 1 ? 'rgba(248,251,255,0.8)' : 'white' }}>
                      <td style={td}>{isWinner ? '🏆' : i + 1}</td>
                      <td style={{ ...td, fontWeight: isWinner ? 700 : 400, color: isWinner ? '#15803D' : '#15231D' }}>
                        {String(m.model)}
                      </td>
                      <td style={{ ...td, fontWeight: 600, color: '#0095FF' }}>{pct(m.val_pr_auc)}</td>
                      <td style={td}>{pct(m.pr_auc)}</td>
                      <td style={td}>{pct(m.roc_auc)}</td>
                      <td style={td}>{pct(m.recall)}</td>
                      <td style={td}>{pct(m.precision)}</td>
                      <td style={td}>{pct(m.f1)}</td>
                      <td style={td}>{m.train_time_s != null ? `${Number(m.train_time_s).toFixed(1)}s` : '—'}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <p style={{ fontSize: '0.72rem', color: '#9BA8A3', marginTop: 4 }}>
            ⭐ Model selection uses <strong>validation PR-AUC</strong> only. Test metrics are for reporting.
            Validation and test sets do not overlap. Threshold optimized on calibration set.
          </p>
        </div>
      )}
    </div>
  );
}

const th: React.CSSProperties = {
  padding: '8px 12px', textAlign: 'left', fontSize: '0.72rem',
  fontWeight: 600, color: '#6B7772', borderBottom: '1px solid rgba(37,152,208,0.1)',
  whiteSpace: 'nowrap',
};

const td: React.CSSProperties = {
  padding: '7px 12px', borderBottom: '1px solid rgba(37,152,208,0.06)',
  color: '#3A5A6E', whiteSpace: 'nowrap',
};
