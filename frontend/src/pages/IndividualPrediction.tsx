/* pages/IndividualPrediction.tsx */
import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BrainCircuit, RefreshCw, AlertTriangle } from 'lucide-react';
import { useMutation } from '@tanstack/react-query';
import { predictSingle, explainPrediction } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';

type PredResult = {
  prob_calibrated: number;
  risk_category: string;
  predicted_noshow: boolean;
  threshold: number;
  intervention: string;
  model: string;
};

type ExplainResult = {
  method: string;
  top_positive: Array<{ feature: string; value: number }>;
  top_negative: Array<{ feature: string; value: number }>;
};

type FormState = {
  Gender: string;
  Age: string;
  ScheduledDay: string;
  AppointmentDay: string;
  Scholarship: string;
  Hipertension: string;
  Diabetes: string;
  Alcoholism: string;
  Handcap: string;
};

const RISK_COLORS: Record<string, string> = {
  Low: '#19B947', Moderate: '#F59E0B', High: '#FF5268', 'Very High': '#DC2626',
};

export default function IndividualPrediction() {
  const { hasPermission } = useAuth();
  const [searchParams] = useSearchParams();
  const canExplain = hasPermission('explain:view');
  const [form, setForm] = useState<FormState>(() => ({
    Gender: searchParams.get('Gender') || 'F',
    Age: searchParams.get('Age') || '35',
    ScheduledDay: searchParams.get('ScheduledDay') || '2016-04-29',
    AppointmentDay: searchParams.get('AppointmentDay') || '2016-05-03',
    Scholarship: searchParams.get('Scholarship') || '0',
    Hipertension: searchParams.get('Hipertension') || '0',
    Diabetes: searchParams.get('Diabetes') || '0',
    Alcoholism: searchParams.get('Alcoholism') || '0',
    Handcap: searchParams.get('Handcap') || '0',
  }));

  const predictMut = useMutation({
    mutationFn: (d: Record<string, unknown>) => predictSingle(d),
  });

  const explainMut = useMutation({
    mutationFn: (d: Record<string, unknown>) => explainPrediction(d),
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      ...form,
      Age: parseFloat(form.Age),
      ScheduledDay: form.ScheduledDay + 'T08:00:00Z',
      Scholarship: parseInt(form.Scholarship),
      Hipertension: parseInt(form.Hipertension),
      Diabetes: parseInt(form.Diabetes),
      Alcoholism: parseInt(form.Alcoholism),
      Handcap: parseInt(form.Handcap),
    };
    predictMut.mutate(payload);
    if (canExplain) {
      explainMut.mutate(payload);
    }
  };

  const handleReset = () => {
    predictMut.reset();
    explainMut.reset();
  };

  const result = predictMut.data as PredResult | undefined;
  const explain = explainMut.data as ExplainResult | undefined;
  const riskColor = result ? (RISK_COLORS[result.risk_category] ?? '#6B7772') : '#6B7772';

  return (
    <div>
      <PageHeader
        title="Individual Prediction"
        subtitle="Predict no-show probability for a single appointment"
        icon={<BrainCircuit size={18} strokeWidth={1.6} />}
      />

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        {/* Left: Input Form */}
        <Card title="Appointment Details" tint="blue">
          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <Field label="Scheduling Date" name="ScheduledDay" type="date" form={form} setForm={setForm} />
              <Field label="Appointment Date" name="AppointmentDay" type="date" form={form} setForm={setForm} />
              <Field label="Age" name="Age" type="number" form={form} setForm={setForm} />
              <Field label="Recorded Gender" name="Gender" options={['F', 'M']} form={form} setForm={setForm} />
            </div>

            <div>
              <p style={{ fontSize: '0.75rem', fontWeight: 600, color: '#6B7772', marginBottom: 8 }}>Medical Conditions & Social</p>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                <Check name="Scholarship" label="Welfare Scholarship" form={form} setForm={setForm} />
                <Check name="Hipertension" label="Hypertension" form={form} setForm={setForm} />
                <Check name="Diabetes" label="Diabetes" form={form} setForm={setForm} />
                <Check name="Alcoholism" label="Alcoholism" form={form} setForm={setForm} />
              </div>
            </div>

            <div>
              <label style={{ fontSize: '0.75rem', fontWeight: 600, color: '#6B7772' }} htmlFor="Handcap">Disability Category (0–4)</label>
              <input
                id="Handcap" type="number" min={0} max={4} value={form.Handcap}
                onChange={(e) => setForm((p) => ({ ...p, Handcap: e.target.value }))}
                style={{ ...inputStyle, marginTop: 4 }}
              />
            </div>

            <div style={{ display: 'flex', gap: 10, marginTop: 4 }}>
              <button type="submit" disabled={predictMut.isPending} style={btnStyle('#2598D0')}>
                {predictMut.isPending ? 'Predicting…' : '⬡ Predict'}
              </button>
              <button type="button" onClick={handleReset} style={btnStyle('#6B7772', true)}>
                <RefreshCw size={13} strokeWidth={2} /> Reset
              </button>
            </div>
          </form>
        </Card>

        {/* Right: Result Panel */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <Card title="Prediction Result" tint={result ? (result.predicted_noshow ? 'amber' : 'green') : 'none'}>
            {!result && !predictMut.isPending && !predictMut.isError && (
              <div style={{ textAlign: 'center', color: '#9BA8A3', fontSize: '0.8rem', padding: 20 }}>
                Fill the form and click Predict
              </div>
            )}

            {predictMut.isError && (
              <div style={{ display: 'flex', gap: 8, color: '#FF5268', fontSize: '0.8rem' }}>
                <AlertTriangle size={16} strokeWidth={2} />
                {String(predictMut.error)}
              </div>
            )}

            {result && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 16, alignItems: 'center' }}>
                {/* Gauge */}
                <div style={{
                  width: 120, height: 120, borderRadius: '50%',
                  background: `conic-gradient(${riskColor} 0% ${result.prob_calibrated * 100}%, #F3F4F6 0%)`,
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  position: 'relative',
                }}>
                  <div style={{
                    width: 86, height: 86, borderRadius: '50%', background: 'white',
                    display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
                  }}>
                    <span style={{ fontSize: '1.4rem', fontWeight: 700, color: riskColor, letterSpacing: '-0.03em' }}>
                      {(result.prob_calibrated * 100).toFixed(0)}%
                    </span>
                    <span style={{ fontSize: '0.6rem', color: '#6B7772' }}>no-show prob.</span>
                  </div>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, width: '100%' }}>
                  <MetricItem label="Risk Category" value={result.risk_category} color={riskColor} />
                  <MetricItem label="Prediction" value={result.predicted_noshow ? 'No-Show' : 'Will Attend'} color={result.predicted_noshow ? '#FF5268' : '#19B947'} />
                  <MetricItem label="Threshold" value={(result.threshold * 100).toFixed(1) + '%'} />
                  <MetricItem label="Model" value={result.model} />
                </div>

                <div style={{
                  width: '100%', padding: '10px 14px',
                  background: result.predicted_noshow ? 'rgba(245,158,11,0.08)' : 'rgba(25,185,71,0.08)',
                  border: `1px solid ${result.predicted_noshow ? 'rgba(245,158,11,0.3)' : 'rgba(25,185,71,0.3)'}`,
                  borderRadius: 10, fontSize: '0.78rem', color: '#3A5A6E',
                }}>
                  <strong>Recommended action:</strong> {result.intervention}
                </div>
              </div>
            )}
          </Card>

          {/* SHAP Explanation (hidden for roles without explain:view, e.g. Front Desk) */}
          {canExplain && (
            <Card title="Feature Contributions" subtitle={explain?.method ?? 'AI explanation'} tint="lavender">
              {!explain && !explainMut.isPending && (
                <div style={{ color: '#9BA8A3', fontSize: '0.78rem', textAlign: 'center', padding: 10 }}>
                  Explanation appears after prediction
                </div>
              )}
              {explainMut.isPending && <div style={{ color: '#9BA8A3', fontSize: '0.78rem' }}>Computing…</div>}
              {explain && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  <p style={{ fontSize: '0.72rem', color: '#6B7772', marginBottom: 4 }}>
                    <strong>Increases risk:</strong>
                  </p>
                  {explain.top_positive.slice(0, 4).map((f) => (
                    <FeatureBar key={f.feature} feature={f.feature} value={f.value} color="#FF5268" maxVal={0.1} />
                  ))}
                  <p style={{ fontSize: '0.72rem', color: '#6B7772', marginTop: 6, marginBottom: 4 }}>
                    <strong>Decreases risk:</strong>
                  </p>
                  {explain.top_negative.slice(0, 4).map((f) => (
                    <FeatureBar key={f.feature} feature={f.feature} value={Math.abs(f.value)} color="#19B947" maxVal={0.1} />
                  ))}
                  <p style={{ fontSize: '0.68rem', color: '#9BA8A3', marginTop: 8, lineHeight: 1.4 }}>
                    {explain.method === 'SHAP'
                      ? 'SHAP values indicate predictive associations, not causal effects.'
                      : `Method: ${explain.method}. Approximate feature sensitivity — set-to-zero baseline.`}
                  </p>
                </div>
              )}
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}

const inputStyle: React.CSSProperties = {
  height: 32, padding: '0 10px', borderRadius: 8,
  border: '1px solid rgba(37,152,208,0.2)',
  background: 'rgba(248,251,255,0.8)',
  fontSize: '0.8rem', fontFamily: 'inherit', color: '#15231D',
  width: '100%',
};

function btnStyle(bg: string, outline?: boolean): React.CSSProperties {
  return {
    display: 'flex', alignItems: 'center', gap: 6,
    padding: '8px 18px', borderRadius: 8, border: outline ? `1px solid ${bg}` : 'none',
    background: outline ? 'transparent' : bg, color: outline ? bg : 'white',
    fontSize: '0.82rem', fontWeight: 600, fontFamily: 'inherit', cursor: 'pointer',
  };
}

function MetricItem({ label, value, color = '#15231D' }: { label: string; value: string; color?: string }) {
  return (
    <div style={{ padding: '8px 10px', background: 'rgba(248,251,255,0.8)', borderRadius: 8, border: '1px solid rgba(37,152,208,0.1)' }}>
      <div style={{ fontSize: '0.68rem', color: '#9BA8A3', marginBottom: 2 }}>{label}</div>
      <div style={{ fontSize: '0.84rem', fontWeight: 700, color }}>{value}</div>
    </div>
  );
}

function FeatureBar({ feature, value, color, maxVal }: { feature: string; value: number; color: string; maxVal: number }) {
  const pct = Math.min((Math.abs(value) / maxVal) * 100, 100);
  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: '#3A5A6E', marginBottom: 2 }}>
        <span>{feature.replace(/_/g, ' ')}</span>
        <span style={{ fontWeight: 600, color }}>{value > 0 ? '+' : ''}{value.toFixed(4)}</span>
      </div>
      <div style={{ height: 4, background: 'rgba(37,152,208,0.1)', borderRadius: 2 }}>
        <div style={{ width: `${pct}%`, height: '100%', background: color, borderRadius: 2, transition: 'width 300ms ease' }} />
      </div>
    </div>
  );
}

function Field({
  label,
  name,
  type = 'text',
  options,
  form,
  setForm,
}: {
  label: string;
  name: keyof FormState;
  type?: string;
  options?: string[];
  form: FormState;
  setForm: React.Dispatch<React.SetStateAction<FormState>>;
}) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <label style={{ fontSize: '0.75rem', fontWeight: 600, color: '#6B7772' }} htmlFor={name}>{label}</label>
      {options ? (
        <select
          id={name} name={name} value={form[name]}
          onChange={(e) => setForm((p) => ({ ...p, [name]: e.target.value }))}
          style={inputStyle}
        >
          {options.map((o) => <option key={o} value={o}>{o}</option>)}
        </select>
      ) : (
        <input
          id={name} type={type} value={form[name]}
          onChange={(e) => setForm((p) => ({ ...p, [name]: e.target.value }))}
          style={inputStyle}
        />
      )}
    </div>
  );
}

function Check({
  name,
  label,
  form,
  setForm,
}: {
  name: keyof FormState;
  label: string;
  form: FormState;
  setForm: React.Dispatch<React.SetStateAction<FormState>>;
}) {
  return (
    <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.78rem', color: '#3A5A6E' }}>
      <input
        type="checkbox"
        checked={form[name] === '1'}
        onChange={(e) => setForm((p) => ({ ...p, [name]: e.target.checked ? '1' : '0' }))}
        style={{ accentColor: '#2598D0', width: 14, height: 14 }}
      />
      {label}
    </label>
  );
}
