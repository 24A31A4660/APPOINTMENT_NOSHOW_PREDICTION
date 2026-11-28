/* pages/ModelMonitoring.tsx */
import { useState, useRef } from 'react';
import { Activity, Upload } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { fetchMonitoringStatus, requestFormData } from '../services/api';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';

export default function ModelMonitoring() {
  const { data: status, isLoading } = useQuery({ queryKey: ['monitoring-status'], queryFn: fetchMonitoringStatus });
  const [driftResult, setDriftResult] = useState<any>(null);
  const [driftStatus, setDriftStatus] = useState<'idle'|'loading'|'done'|'error'>('idle');
  const [driftMsg, setDriftMsg] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);
  const s = status as any;

  const DRIFT_COLORS: Record<string, string> = { stable: '#19B947', moderate_drift: '#F59E0B', significant_drift: '#FF5268', missing_in_new_data: '#9BA8A3' };

  const handleDrift = async () => {
    const file = fileRef.current?.files?.[0];
    if (!file) return;
    setDriftStatus('loading'); setDriftMsg('');
    const form = new FormData(); form.append('file', file);
    try {
      const data = await requestFormData<any>('/api/monitoring/drift', form);
      setDriftResult(data); setDriftStatus('done');
    } catch (e: any) { setDriftStatus('error'); setDriftMsg(e.message); }
  };

  return (
    <div>
      <PageHeader title="Model Monitoring" subtitle="Offline drift analysis and model status — not real-time production monitoring" icon={<Activity size={18} strokeWidth={1.6} />} />

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        <Card title="Current Model Status" tint="blue">
          {isLoading ? <SkeletonBlock lines={5} /> : !s?.model_name ? (
            <div style={{ color: '#9BA8A3', fontSize: '0.8rem' }}>No model loaded. Train first.</div>
          ) : (
            [
              ['Model Name', s.model_name],
              ['Training Mode', s.mode],
              ['Feature Schema Version', s.feature_schema_version],
              ['Dataset Fingerprint (12)', s.dataset_fingerprint?.slice(0, 12)],
              ['Optimal Threshold', s.optimal_threshold?.toFixed(4)],
            ].map(([l, v]) => (
              <div key={l} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid rgba(37,152,208,0.07)', fontSize: '0.78rem' }}>
                <span style={{ color: '#6B7772' }}>{l}</span>
                <span style={{ fontWeight: 600, color: '#15231D' }}>{v ?? '—'}</span>
              </div>
            ))
          )}
        </Card>

        <Card title="Upload Dataset for Drift Analysis" tint="lavender">
          <p style={{ fontSize: '0.78rem', color: '#6B7772', marginBottom: 12, lineHeight: 1.5 }}>
            Upload a new CSV dataset to compare feature distributions against the training baseline using mean drift analysis.
          </p>
          <input ref={fileRef} type="file" accept=".csv" style={{ fontSize: '0.78rem', marginBottom: 10 }} />
          <button onClick={handleDrift} disabled={driftStatus === 'loading'}
            style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '8px 16px', borderRadius: 8, background: '#8B5CF6', color: 'white', border: 'none', fontSize: '0.78rem', fontWeight: 600, cursor: 'pointer' }}>
            <Upload size={13} strokeWidth={2} /> {driftStatus === 'loading' ? 'Analyzing…' : 'Analyze Drift'}
          </button>
          {driftMsg && <div style={{ marginTop: 8, fontSize: '0.75rem', color: '#FF5268' }}>{driftMsg}</div>}
          <p style={{ marginTop: 10, fontSize: '0.68rem', color: '#9BA8A3' }}>Offline analysis only — not real-time production monitoring.</p>
        </Card>

        {driftResult && (
          <div style={{ gridColumn: '1 / -1' }}>
            <Card title="Drift Analysis Results" tint="blue">
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4,1fr)', gap: 10, marginBottom: 14 }}>
                {[
                  ['Features Checked', driftResult.summary?.features_checked, '#6B7772'],
                  ['Stable', driftResult.summary?.stable, '#19B947'],
                  ['Moderate Drift', driftResult.summary?.moderate_drift, '#F59E0B'],
                  ['Significant Drift', driftResult.summary?.significant_drift, '#FF5268'],
                ].map(([l, v, c]) => (
                  <div key={l} style={{ padding: 10, background: 'rgba(248,251,255,0.8)', borderRadius: 8, border: '1px solid rgba(37,152,208,0.1)', textAlign: 'center' }}>
                    <div style={{ fontSize: '1.4rem', fontWeight: 700, color: c }}>{v}</div>
                    <div style={{ fontSize: '0.68rem', color: '#6B7772' }}>{l}</div>
                  </div>
                ))}
              </div>
              {driftResult.summary?.retraining_recommended && (
                <div style={{ padding: '10px 14px', background: 'rgba(255,82,104,0.08)', border: '1px solid rgba(255,82,104,0.2)', borderRadius: 8, fontSize: '0.78rem', color: '#FF5268', marginBottom: 12 }}>
                  ⚠ Retraining recommended — significant drift detected in &gt;30% of features
                </div>
              )}
              <div style={{ overflowX: 'auto', maxHeight: 300, overflowY: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.75rem' }}>
                  <thead><tr style={{ background: 'rgba(220,236,249,0.5)', position: 'sticky', top: 0 }}>
                    {['Feature', 'Reference Mean', 'New Mean', '% Change', 'Status'].map((h) => (
                      <th key={h} style={{ padding: '7px 10px', textAlign: 'left', fontSize: '0.7rem', fontWeight: 600, color: '#6B7772', borderBottom: '1px solid rgba(37,152,208,0.1)' }}>{h}</th>
                    ))}
                  </tr></thead>
                  <tbody>
                    {(driftResult.feature_drift ?? []).map((f: any, i: number) => (
                      <tr key={f.feature} style={{ background: i % 2 === 1 ? 'rgba(248,251,255,0.8)' : 'white' }}>
                        <td style={{ padding: '5px 10px', fontFamily: 'monospace', fontSize: '0.7rem' }}>{f.feature}</td>
                        <td style={{ padding: '5px 10px' }}>{f.reference_mean?.toFixed(4) ?? '—'}</td>
                        <td style={{ padding: '5px 10px' }}>{f.new_mean?.toFixed(4) ?? '—'}</td>
                        <td style={{ padding: '5px 10px' }}>{f.pct_change?.toFixed(1) ?? '—'}%</td>
                        <td style={{ padding: '5px 10px' }}>
                          <span style={{ color: DRIFT_COLORS[f.status] ?? '#6B7772', fontWeight: 600, fontSize: '0.68rem' }}>{f.status?.replace(/_/g,' ')}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
