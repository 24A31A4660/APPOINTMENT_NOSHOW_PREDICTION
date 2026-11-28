/* pages/BatchPrediction.tsx */
import { useState, useRef } from 'react';
import { Files, Download, Upload } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { requestBlob } from '../services/api';
import { BRAND } from '../config/brand';

export default function BatchPrediction() {
  const [status, setStatus] = useState<'idle'|'uploading'|'done'|'error'>('idle');
  const [msg, setMsg] = useState('');
  const [resultUrl, setResultUrl] = useState<string|null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const handleUpload = async () => {
    const file = fileRef.current?.files?.[0];
    if (!file) return;
    setStatus('uploading'); setMsg('');
    const form = new FormData();
    form.append('file', file);
    try {
      const blob = await requestBlob('/api/predict/batch', { method: 'POST', body: form });
      const url = URL.createObjectURL(blob);
      setResultUrl(url); setStatus('done');
      setMsg(`Predictions ready for ${file.name}`);
    } catch (e: any) { setStatus('error'); setMsg(e.message); }
  };

  const handleTemplate = async () => {
    try {
      const blob = await requestBlob('/api/predict/template');
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'prediction_template.csv';
      a.click();
    } catch (e: any) { setMsg(e.message); }
  };

  return (
    <div>
      <PageHeader title="Batch Prediction" subtitle="Upload a CSV file to predict no-show risk for multiple appointments" icon={<Files size={18} strokeWidth={1.6} />} />

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        <Card title="Upload CSV File" tint="blue">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ padding: '20px', border: '2px dashed rgba(37,152,208,0.3)', borderRadius: 10, textAlign: 'center', background: 'rgba(220,236,249,0.3)' }}>
              <Upload size={28} strokeWidth={1.4} style={{ color: '#2598D0', marginBottom: 8 }} />
              <p style={{ fontSize: '0.8rem', color: '#6B7772', marginBottom: 10 }}>Select a CSV file (max 10 MB, up to 10,000 rows)</p>
              <input ref={fileRef} type="file" accept=".csv" style={{ fontSize: '0.78rem' }} />
            </div>
            <div style={{ display: 'flex', gap: 10 }}>
              <button onClick={handleUpload} disabled={status === 'uploading'}
                style={{ flex: 1, padding: '8px', borderRadius: 8, background: '#2598D0', color: 'white', border: 'none', fontSize: '0.82rem', fontWeight: 600, cursor: 'pointer' }}>
                {status === 'uploading' ? 'Uploading…' : '⬡ Predict Batch'}
              </button>
              <button onClick={handleTemplate}
                style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '8px 14px', borderRadius: 8, background: 'transparent', border: '1px solid rgba(37,152,208,0.3)', color: '#2598D0', fontSize: '0.78rem', fontWeight: 600, cursor: 'pointer' }}>
                <Download size={13} strokeWidth={2} /> Template
              </button>
            </div>
            {msg && (
              <div style={{ padding: '10px 14px', borderRadius: 8, background: status === 'error' ? 'rgba(255,82,104,0.08)' : 'rgba(25,185,71,0.08)', fontSize: '0.78rem', color: status === 'error' ? '#FF5268' : '#19B947' }}>
                {msg}
              </div>
            )}
            {resultUrl && (
              <a href={resultUrl} download="batch_predictions.csv"
                style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 8, padding: '10px', borderRadius: 8, background: 'linear-gradient(90deg, #D4FF70, #A8F4F5)', color: '#15231D', textDecoration: 'none', fontSize: '0.82rem', fontWeight: 700 }}>
                <Download size={15} strokeWidth={2} /> Download Results
              </a>
            )}
          </div>
        </Card>

        <Card title="Required CSV Columns" tint="lavender">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {[
              ['Gender', 'F or M', true],
              ['ScheduledDay', 'ISO date/datetime (e.g. 2016-04-29T08:00:00Z)', true],
              ['AppointmentDay', 'Date (e.g. 2016-05-03)', true],
              ['Age', 'Integer 0–115', true],
              ['Scholarship', '0 or 1 (optional, default 0)', false],
              ['Hipertension', '0 or 1 (optional)', false],
              ['Diabetes', '0 or 1 (optional)', false],
              ['Alcoholism', '0 or 1 (optional)', false],
              ['Handcap', '0–4 (optional)', false],
            ].map(([col, desc, required]) => (
              <div key={String(col)} style={{ display: 'flex', alignItems: 'flex-start', gap: 8, padding: '6px 0', borderBottom: '1px solid rgba(37,152,208,0.07)' }}>
                <span style={{ fontFamily: 'monospace', fontSize: '0.76rem', fontWeight: 600, color: required ? '#2598D0' : '#6B7772', flexShrink: 0 }}>{col}</span>
                <span style={{ fontSize: '0.72rem', color: '#6B7772' }}>{desc}</span>
                {required && <span style={{ marginLeft: 'auto', fontSize: '0.62rem', color: '#FF5268', fontWeight: 700, flexShrink: 0 }}>required</span>}
              </div>
            ))}
          </div>
          <p style={{ marginTop: 10, fontSize: '0.7rem', color: '#9BA8A3', lineHeight: 1.5 }}>
            Invalid rows are skipped and reported. The batch will not fail on partial invalid data.
            Predictions use the {BRAND.name} ({BRAND.methodologyName}) model — ensure the backend is running.
          </p>
        </Card>
      </div>
    </div>
  );
}
