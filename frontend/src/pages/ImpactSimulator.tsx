/* pages/ImpactSimulator.tsx */
import { useState } from 'react';
import { Calculator } from 'lucide-react';
import { useMutation } from '@tanstack/react-query';
import { runSimulator } from '../services/api';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';

type SimResult = {
  monthly: Record<string, number>;
  annual: Record<string, number>;
  disclaimer: string;
};

export default function ImpactSimulator() {
  const [form, setForm] = useState({
    monthly_appointments: 1000, noshow_rate: 0.20, cost_per_missed: 500,
    reminder_cost: 0.5, call_cost: 10.0, staff_capacity_pct: 0.3, intervention_effectiveness: 0.3,
  });

  const mut = useMutation({ mutationFn: (d: Record<string, unknown>) => runSimulator(d) });
  const result = mut.data as SimResult | undefined;

  const NumField = ({ label, field, min, max, step }: { label: string; field: keyof typeof form; min: number; max: number; step: number }) => (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
      <label style={{ fontSize: '0.75rem', fontWeight: 600, color: '#6B7772' }}>{label}</label>
      <input
        type="number" min={min} max={max} step={step} value={form[field]}
        onChange={(e) => setForm((p) => ({ ...p, [field]: parseFloat(e.target.value) || 0 }))}
        style={{ height: 32, padding: '0 10px', borderRadius: 8, border: '1px solid rgba(37,152,208,0.2)', background: 'rgba(248,251,255,0.8)', fontSize: '0.8rem', fontFamily: 'inherit' }}
      />
    </div>
  );

  const fmt = (n: number) => n >= 1000 ? n.toLocaleString('en-US', { maximumFractionDigits: 0 }) : n.toFixed(1);
  const curr = (n: number) => '$' + n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  return (
    <div>
      <PageHeader
        title="Hospital Impact Simulator"
        subtitle="Hypothetical operational scenario — all results are model-based estimates"
        icon={<Calculator size={18} strokeWidth={1.6} />}
      />

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        <Card title="Configure Scenario" tint="blue">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <NumField label="Monthly Appointments" field="monthly_appointments" min={1} max={100000} step={100} />
            <NumField label="Current No-Show Rate (0–1)" field="noshow_rate" min={0} max={1} step={0.01} />
            <NumField label="Cost per Missed Appointment ($)" field="cost_per_missed" min={0} max={10000} step={50} />
            <NumField label="SMS Reminder Cost ($)" field="reminder_cost" min={0} max={100} step={0.1} />
            <NumField label="Follow-up Call Cost ($)" field="call_cost" min={0} max={1000} step={1} />
            <NumField label="Staff Capacity (fraction of at-risk patients)" field="staff_capacity_pct" min={0} max={1} step={0.05} />
            <NumField label="Assumed Intervention Effectiveness (0–1)" field="intervention_effectiveness" min={0} max={1} step={0.05} />
            <button
              onClick={() => mut.mutate(form as unknown as Record<string, unknown>)}
              disabled={mut.isPending}
              style={{ padding: '9px 20px', borderRadius: 8, background: '#2598D0', color: 'white', border: 'none', fontSize: '0.82rem', fontWeight: 600, cursor: 'pointer', marginTop: 4 }}
            >
              {mut.isPending ? 'Calculating…' : '⬡ Run Simulation'}
            </button>
          </div>
        </Card>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <Card title="Monthly Projections" tint="green">
            {!result ? (
              <div style={{ color: '#9BA8A3', fontSize: '0.8rem', textAlign: 'center', padding: 20 }}>Configure inputs and run the simulation</div>
            ) : (
              <>
                {[
                  ['Expected No-Shows', fmt(result.monthly.expected_noshows)],
                  ['Contactable Patients', fmt(result.monthly.contactable_patients)],
                  ['Recovered Appointments', fmt(result.monthly.recovered_appointments)],
                  ['Intervention Cost', curr(result.monthly.intervention_cost)],
                  ['Gross Savings', curr(result.monthly.gross_savings)],
                  ['Net Savings', curr(result.monthly.net_savings)],
                  ['ROI', `${result.monthly.roi_pct?.toFixed(1)}%`],
                ].map(([label, value]) => (
                  <div key={label} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid rgba(37,152,208,0.07)', fontSize: '0.8rem' }}>
                    <span style={{ color: '#6B7772' }}>{label}</span>
                    <span style={{ fontWeight: 700, color: label === 'Net Savings' ? (result.monthly.net_savings >= 0 ? '#19B947' : '#FF5268') : '#15231D' }}>{value}</span>
                  </div>
                ))}
              </>
            )}
          </Card>

          <Card title="Annual Projections" tint="lavender">
            {!result ? (
              <div style={{ color: '#9BA8A3', fontSize: '0.8rem', textAlign: 'center', padding: 10 }}>—</div>
            ) : (
              <>
                {[
                  ['Annual No-Shows', fmt(result.annual.expected_noshows)],
                  ['Recovered Appointments', fmt(result.annual.recovered_appointments)],
                  ['Gross Annual Savings', curr(result.annual.gross_savings)],
                  ['Net Annual Savings', curr(result.annual.net_savings)],
                ].map(([label, value]) => (
                  <div key={label} style={{ display: 'flex', justifyContent: 'space-between', padding: '6px 0', borderBottom: '1px solid rgba(37,152,208,0.07)', fontSize: '0.8rem' }}>
                    <span style={{ color: '#6B7772' }}>{label}</span>
                    <span style={{ fontWeight: 700, color: '#15231D' }}>{value}</span>
                  </div>
                ))}
              </>
            )}
          </Card>

          {result && (
            <div style={{ padding: '10px 14px', background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.2)', borderRadius: 10, fontSize: '0.72rem', color: '#92400E', lineHeight: 1.5 }}>
              ⚠ {result.disclaimer}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
