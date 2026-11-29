/* pages/WhatIfAnalysis.tsx */
import { useState } from 'react';
import { SlidersHorizontal } from 'lucide-react';
import { useMutation } from '@tanstack/react-query';
import { predictSingle } from '../services/api';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';

type PredResult = { prob_calibrated: number; risk_category: string; intervention: string };
type ScenarioForm = {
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

const RISK_COLORS: Record<string, string> = { Low: '#19B947', Moderate: '#F59E0B', High: '#FF5268', 'Very High': '#DC2626' };
const BASE_SCENARIO: ScenarioForm = {
  Gender: 'F', Age: '35', ScheduledDay: '2016-04-29', AppointmentDay: '2016-05-10',
  Scholarship: '0', Hipertension: '0', Diabetes: '0', Alcoholism: '0', Handcap: '0',
};

export default function WhatIfAnalysis() {
  const [original, setOriginal] = useState<ScenarioForm>(BASE_SCENARIO);
  const [modified, setModified] = useState<ScenarioForm>(BASE_SCENARIO);

  const buildPayload = (f: ScenarioForm) => ({
    ...f, Age: parseFloat(f.Age),
    ScheduledDay: f.ScheduledDay + 'T08:00:00Z',
    Scholarship: parseInt(f.Scholarship), Hipertension: parseInt(f.Hipertension),
    Diabetes: parseInt(f.Diabetes), Alcoholism: parseInt(f.Alcoholism), Handcap: parseInt(f.Handcap),
  });

  const origMut = useMutation({ mutationFn: (d: Record<string,unknown>) => predictSingle(d) });
  const modMut = useMutation({ mutationFn: (d: Record<string,unknown>) => predictSingle(d) });

  const handleRun = () => {
    origMut.mutate(buildPayload(original));
    modMut.mutate(buildPayload(modified));
  };

  const oRes = origMut.data as PredResult | undefined;
  const mRes = modMut.data as PredResult | undefined;
  const delta = oRes && mRes ? mRes.prob_calibrated - oRes.prob_calibrated : null;

  return (
    <div>
      <PageHeader title="What-If Analysis" subtitle="Explore how scheduling changes affect predicted no-show risk" icon={<SlidersHorizontal size={18} strokeWidth={1.6} />} />
      <div style={{ padding: '10px 14px', background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.2)', borderRadius: 10, marginBottom: 16, fontSize: '0.75rem', color: '#92400E' }}>
        ⚠ What-if results are model-based scenarios. They do not prove causal intervention effects. Only scheduling-related variables should be modified.
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        <Card title="Original Appointment" tint="blue">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            <Field label="Scheduling Date" name="ScheduledDay" form={original} setForm={setOriginal} type="date" />
            <Field label="Appointment Date" name="AppointmentDay" form={original} setForm={setOriginal} type="date" />
            <Field label="Age" name="Age" form={original} setForm={setOriginal} type="number" />
            <Field label="Gender" name="Gender" form={original} setForm={setOriginal} options={['F','M']} />
          </div>
        </Card>
        <Card title="Modified Scenario" tint="green">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            <Field label="Scheduling Date" name="ScheduledDay" form={modified} setForm={setModified} type="date" />
            <Field label="Appointment Date" name="AppointmentDay" form={modified} setForm={setModified} type="date" />
            <Field label="Age" name="Age" form={modified} setForm={setModified} type="number" />
            <Field label="Gender" name="Gender" form={modified} setForm={setModified} options={['F','M']} />
          </div>
        </Card>
      </div>
      <div style={{ display: 'flex', justifyContent: 'center', margin: '20px 0' }}>
        <button onClick={handleRun} disabled={origMut.isPending || modMut.isPending}
          style={{ padding: '10px 28px', borderRadius: 10, background: '#2598D0', color: 'white', border: 'none', fontSize: '0.86rem', fontWeight: 600, cursor: 'pointer' }}>
          {origMut.isPending ? 'Computing…' : '⬡ Compare Scenarios'}
        </button>
      </div>
      {oRes && mRes && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 16 }}>
          {[{ label: 'Original', res: oRes, color: RISK_COLORS[oRes.risk_category] ?? '#6B7772' },
            { label: 'Modified', res: mRes, color: RISK_COLORS[mRes.risk_category] ?? '#6B7772' }].map(({ label, res, color }) => (
            <Card key={label} title={label} tint="none" style={{ textAlign: 'center' }}>
              <div style={{ fontSize: '2rem', fontWeight: 700, color, letterSpacing: '-0.03em' }}>{(res.prob_calibrated * 100).toFixed(1)}%</div>
              <div style={{ fontSize: '0.8rem', color, fontWeight: 600, marginTop: 4 }}>{res.risk_category} Risk</div>
              <div style={{ fontSize: '0.72rem', color: '#6B7772', marginTop: 6, lineHeight: 1.4 }}>{res.intervention}</div>
            </Card>
          ))}
          <Card title="Δ Change" tint={delta! > 0 ? 'amber' : 'green'} style={{ textAlign: 'center' }}>
            <div style={{ fontSize: '2rem', fontWeight: 700, color: delta! > 0 ? '#FF5268' : '#19B947', letterSpacing: '-0.03em' }}>
              {delta! > 0 ? '+' : ''}{(delta! * 100).toFixed(1)}pp
            </div>
            <div style={{ fontSize: '0.78rem', color: '#6B7772', marginTop: 4 }}>Absolute probability change</div>
            <div style={{ fontSize: '0.68rem', color: '#9BA8A3', marginTop: 6 }}>Model-based scenario — not causal</div>
          </Card>
        </div>
      )}
    </div>
  );
}

const inp: React.CSSProperties = { height: 32, padding: '0 10px', borderRadius: 8, border: '1px solid rgba(37,152,208,0.2)', background: 'rgba(248,251,255,0.8)', fontSize: '0.78rem', fontFamily: 'inherit', width: '100%' };

function Field({
  label,
  name,
  form,
  setForm,
  type = 'text',
  options,
}: {
  label: string;
  name: keyof ScenarioForm;
  form: ScenarioForm;
  setForm: React.Dispatch<React.SetStateAction<ScenarioForm>>;
  type?: string;
  options?: string[];
}) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
      <label style={{ fontSize: '0.68rem', fontWeight: 600, color: '#6B7772', textTransform: 'uppercase', letterSpacing: '0.05em' }}>{label}</label>
      {options ? (
        <select value={form[name]} onChange={(e) => setForm((p) => ({ ...p, [name]: e.target.value }))} style={inp}>
          {options.map((o) => <option key={o}>{o}</option>)}
        </select>
      ) : (
        <input type={type} value={form[name]} onChange={(e) => setForm((p) => ({ ...p, [name]: e.target.value }))} style={inp} />
      )}
    </div>
  );
}
