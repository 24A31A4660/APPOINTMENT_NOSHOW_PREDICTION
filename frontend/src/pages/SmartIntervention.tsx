/* pages/SmartIntervention.tsx */
import { useState } from 'react';
import { ListChecks, Trash2 } from 'lucide-react';
import { useMutation } from '@tanstack/react-query';
import { planInterventions } from '../services/api';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';

type AptRisk = { appointment_id: string; patient_id: string; prob_noshow: number; risk_category: string };

const DEMO: AptRisk[] = [
  { appointment_id: 'A001', patient_id: 'P001', prob_noshow: 0.82, risk_category: 'Very High' },
  { appointment_id: 'A002', patient_id: 'P002', prob_noshow: 0.61, risk_category: 'High' },
  { appointment_id: 'A003', patient_id: 'P003', prob_noshow: 0.38, risk_category: 'Moderate' },
  { appointment_id: 'A004', patient_id: 'P004', prob_noshow: 0.14, risk_category: 'Low' },
  { appointment_id: 'A005', patient_id: 'P005', prob_noshow: 0.75, risk_category: 'High' },
];

const RISK_COLORS: Record<string, string> = { Low: '#19B947', Moderate: '#F59E0B', High: '#FF5268', 'Very High': '#DC2626' };

export default function SmartIntervention() {
  const [appointments, setAppointments] = useState<AptRisk[]>(DEMO);
  const [config, setConfig] = useState({ daily_capacity: 10, reminder_cost: 0.5, call_cost: 10.0, intervention_effectiveness: 0.3 });
  const mut = useMutation({ mutationFn: (d: Record<string,unknown>) => planInterventions(d) });
  const result = mut.data as any;

  const handlePlan = () => {
    mut.mutate({ appointments, ...config });
  };

  return (
    <div>
      <PageHeader title="Smart Intervention Planner" subtitle="Risk-based appointment follow-up prioritization" icon={<ListChecks size={18} strokeWidth={1.6} />} />
      <div style={{ padding: '10px 14px', background: 'rgba(255,82,104,0.06)', border: '1px solid rgba(255,82,104,0.15)', borderRadius: 10, marginBottom: 16, fontSize: '0.75rem', color: '#92400E' }}>
        ⚠ This tool prioritizes follow-up outreach. It must never be used to automatically cancel or deny appointments. Human clinical judgment is always required.
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        <div>
          <Card title="Appointments at Risk" tint="blue" style={{ marginBottom: 14 }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {appointments.map((a) => (
                <div key={a.appointment_id} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '8px 12px', background: 'rgba(248,251,255,0.8)', borderRadius: 8, border: '1px solid rgba(37,152,208,0.1)' }}>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontSize: '0.78rem', fontWeight: 600, color: '#15231D' }}>{a.appointment_id} · {a.patient_id}</div>
                    <div style={{ fontSize: '0.68rem', color: '#6B7772' }}>P(no-show) = {(a.prob_noshow * 100).toFixed(0)}%</div>
                  </div>
                  <span style={{ padding: '2px 10px', borderRadius: 999, fontSize: '0.68rem', fontWeight: 600, background: `${RISK_COLORS[a.risk_category]}18`, color: RISK_COLORS[a.risk_category] }}>
                    {a.risk_category}
                  </span>
                  <button onClick={() => setAppointments((p) => p.filter((x) => x.appointment_id !== a.appointment_id))}
                    style={{ background: 'none', border: 'none', color: '#9BA8A3', cursor: 'pointer', display: 'flex' }}>
                    <Trash2 size={13} strokeWidth={2} />
                  </button>
                </div>
              ))}
            </div>
          </Card>

          <Card title="Configuration" tint="none">
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              {([
                ['Daily Contact Capacity', 'daily_capacity', 1, 1000, 1],
                ['Reminder Cost ($)', 'reminder_cost', 0, 100, 0.1],
                ['Follow-up Call Cost ($)', 'call_cost', 0, 1000, 1],
                ['Intervention Effectiveness', 'intervention_effectiveness', 0, 1, 0.05],
              ] as const).map(([label, field, min, max, step]) => (
                <div key={field} style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
                  <label style={{ fontSize: '0.68rem', fontWeight: 600, color: '#6B7772' }}>{label}</label>
                  <input type="number" min={min} max={max} step={step} value={(config as any)[field]}
                    onChange={(e) => setConfig((p) => ({ ...p, [field]: parseFloat(e.target.value) || 0 }))}
                    style={{ height: 30, padding: '0 8px', borderRadius: 7, border: '1px solid rgba(37,152,208,0.2)', background: 'rgba(248,251,255,0.8)', fontSize: '0.78rem', fontFamily: 'inherit' }}
                  />
                </div>
              ))}
            </div>
            <button onClick={handlePlan} disabled={mut.isPending || appointments.length === 0}
              style={{ marginTop: 14, width: '100%', padding: '9px', borderRadius: 8, background: '#2598D0', color: 'white', border: 'none', fontSize: '0.82rem', fontWeight: 600, cursor: 'pointer' }}>
              {mut.isPending ? 'Planning…' : '⬡ Generate Intervention Plan'}
            </button>
          </Card>
        </div>

        <div>
          <Card title="Intervention Queue" tint={result ? 'green' : 'none'}>
            {!result ? (
              <div style={{ color: '#9BA8A3', fontSize: '0.8rem', textAlign: 'center', padding: 24 }}>Configure and generate plan</div>
            ) : (
              <>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 10, marginBottom: 14 }}>
                  {[
                    ['Total', result.summary.total_appointments],
                    ['Interventions', result.summary.interventions_planned],
                    ['Est. Cost', `$${result.summary.total_estimated_cost.toFixed(2)}`],
                    ['High Risk', result.summary.high_risk_appointments],
                    ['Expected Noshows', result.summary.expected_noshows_without_intervention.toFixed(0)],
                    ['Est. Recovered', result.summary.estimated_recovered_appointments.toFixed(1)],
                  ].map(([l, v]) => (
                    <div key={l} style={{ padding: '8px 10px', background: 'rgba(248,251,255,0.8)', borderRadius: 8, border: '1px solid rgba(37,152,208,0.1)', textAlign: 'center' }}>
                      <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#15231D' }}>{v}</div>
                      <div style={{ fontSize: '0.65rem', color: '#6B7772' }}>{l}</div>
                    </div>
                  ))}
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {result.intervention_queue.map((q: any) => (
                    <div key={q.appointment_id} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '8px 12px', background: 'rgba(248,251,255,0.8)', borderRadius: 8, border: '1px solid rgba(37,152,208,0.1)' }}>
                      <span style={{ width: 8, height: 8, borderRadius: '50%', background: RISK_COLORS[q.risk_category], flexShrink: 0 }} />
                      <div style={{ flex: 1 }}>
                        <div style={{ fontSize: '0.78rem', fontWeight: 600, color: '#15231D' }}>{q.appointment_id}</div>
                        <div style={{ fontSize: '0.7rem', color: '#6B7772' }}>{q.recommended_action} · ${q.estimated_cost}</div>
                      </div>
                      <span style={{ fontSize: '0.72rem', fontWeight: 600, color: RISK_COLORS[q.risk_category] }}>{(q.prob_noshow * 100).toFixed(0)}%</span>
                    </div>
                  ))}
                </div>
                <p style={{ marginTop: 10, fontSize: '0.68rem', color: '#9BA8A3', lineHeight: 1.4 }}>{result.disclaimer}</p>
              </>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
