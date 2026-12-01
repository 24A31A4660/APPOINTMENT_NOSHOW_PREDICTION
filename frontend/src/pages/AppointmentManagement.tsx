/* pages/AppointmentManagement.tsx */
import { useState } from 'react';
import { CalendarDays, Plus, Trash2 } from 'lucide-react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { fetchAppointments, createAppointment, deleteAppointment } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';

const RISK_COLORS: Record<string, string> = { Low: '#19B947', Moderate: '#F59E0B', High: '#FF5268', 'Very High': '#DC2626' };

export default function AppointmentManagement() {
  const { hasPermission } = useAuth();
  const canCreate = hasPermission('appointments:create');
  const canDelete = hasPermission('appointments:delete');
  const canViewFullPatient = hasPermission('patients:view');

  const [page, setPage] = useState(0);
  const [showForm, setShowForm] = useState(false);
  const qc = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ['appointments', page],
    queryFn: () => fetchAppointments(20, page * 20),
  });

  const [formError, setFormError] = useState('');

  const createMut = useMutation({
    mutationFn: (d: Record<string, unknown>) => createAppointment(d),
    onSuccess: () => {
      setFormError('');
      qc.invalidateQueries({ queryKey: ['appointments'] });
      setShowForm(false);
    },
    onError: (err: Error) => {
      setFormError(err.message);
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => deleteAppointment(id),
    onSuccess: () => {
      setFormError('');
      qc.invalidateQueries({ queryKey: ['appointments'] });
    },
    onError: (err: Error) => {
      setFormError(err.message);
    },
  });

  const apts = (data as any)?.appointments ?? [];
  const total = (data as any)?.total ?? 0;

  const [form, setForm] = useState({ patient_id: '', patient_name: '', gender: 'F', age: '30', scheduled_day: '', appointment_day: '' });

  const headers = canViewFullPatient
    ? ['ID', 'Patient', 'Gender', 'Age', 'Appointment Day', 'Status', 'Risk', 'Intervention', ...(canDelete ? ['Actions'] : [])]
    : ['ID', 'Patient', 'Appointment Day', 'Status', 'Risk', 'Reminder / Intervention', ...(canDelete ? ['Actions'] : [])];

  return (
    <div>
      <PageHeader
        title="Appointment Management"
        subtitle="Demo records — SQLite local store (synthetic/anonymized identities only)"
        icon={<CalendarDays size={18} strokeWidth={1.6} />}
        actions={
          canCreate ? (
            <button onClick={() => setShowForm((v) => !v)}
              style={{ display: 'flex', alignItems: 'center', gap: 5, padding: '7px 14px', borderRadius: 8, background: '#2598D0', color: 'white', border: 'none', fontSize: '0.78rem', fontWeight: 600, cursor: 'pointer' }}>
              <Plus size={13} strokeWidth={2} /> Add Appointment
            </button>
          ) : undefined
        }
      />

      {canCreate && showForm && (
        <Card title="New Appointment" tint="blue" style={{ marginBottom: 16 }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 12 }}>
            {[['Patient ID', 'patient_id', 'text'], ['Patient Name', 'patient_name', 'text'], ['Age', 'age', 'number'],
              ['Scheduled Day', 'scheduled_day', 'date'], ['Appointment Day', 'appointment_day', 'date']].map(([label, field, type]) => (
              <div key={field} style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
                <label style={{ fontSize: '0.72rem', fontWeight: 600, color: '#6B7772' }}>{label}</label>
                <input type={type} value={(form as any)[field]}
                  onChange={(e) => setForm((p) => ({ ...p, [field]: e.target.value }))}
                  style={{ height: 30, padding: '0 8px', borderRadius: 7, border: '1px solid rgba(37,152,208,0.2)', background: 'rgba(248,251,255,0.8)', fontSize: '0.78rem', fontFamily: 'inherit' }}
                />
              </div>
            ))}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 3 }}>
              <label style={{ fontSize: '0.72rem', fontWeight: 600, color: '#6B7772' }}>Gender</label>
              <select value={form.gender} onChange={(e) => setForm((p) => ({ ...p, gender: e.target.value }))}
                style={{ height: 30, padding: '0 8px', borderRadius: 7, border: '1px solid rgba(37,152,208,0.2)', background: 'rgba(248,251,255,0.8)', fontSize: '0.78rem', fontFamily: 'inherit' }}>
                <option>F</option><option>M</option>
              </select>
            </div>
          </div>
          {formError && (
            <div role="alert" style={{ marginTop: 10, padding: '8px 10px', borderRadius: 8, background: 'rgba(220,38,38,0.08)', color: '#DC2626', fontSize: '0.78rem' }}>
              {formError}
            </div>
          )}
          <div style={{ display: 'flex', gap: 10, marginTop: 12 }}>
            <button
              onClick={() => {
                setFormError('');
                const parsedAge = Number.parseInt(form.age, 10);
                if (!form.patient_id.trim() || !form.scheduled_day || !form.appointment_day) {
                  setFormError('Patient ID, Scheduled Day, and Appointment Day are required.');
                  return;
                }
                if (!Number.isFinite(parsedAge) || parsedAge < 0 || parsedAge > 115) {
                  setFormError('Age must be a whole number between 0 and 115.');
                  return;
                }
                createMut.mutate({ ...form, patient_id: form.patient_id.trim(), age: parsedAge });
              }}
              disabled={createMut.isPending}
              style={{ padding: '7px 18px', borderRadius: 8, background: '#19B947', color: 'white', border: 'none', fontSize: '0.78rem', fontWeight: 600, cursor: 'pointer' }}>
              {createMut.isPending ? 'Saving…' : 'Save'}
            </button>
            <button onClick={() => { setFormError(''); setShowForm(false); }} style={{ padding: '7px 14px', borderRadius: 8, background: 'transparent', border: '1px solid rgba(37,152,208,0.2)', color: '#6B7772', fontSize: '0.78rem', cursor: 'pointer' }}>Cancel</button>
          </div>
        </Card>
      )}

      <Card title={`Appointments (${total} total)`} tint="blue">
        {isLoading ? <SkeletonBlock lines={6} /> : apts.length === 0 ? (
          <div style={{ textAlign: 'center', color: '#9BA8A3', padding: 24, fontSize: '0.82rem' }}>
            {canCreate ? 'No appointments yet. Add one using the button above.' : 'No appointments recorded yet.'}
            <br /><span style={{ fontSize: '0.72rem' }}>Note: These are demo records — not real patient data.</span>
          </div>
        ) : (
          <>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
                <thead>
                  <tr style={{ background: 'rgba(220,236,249,0.5)' }}>
                    {headers.map((h) => (
                      <th key={h} style={{ padding: '7px 10px', textAlign: 'left', fontSize: '0.7rem', fontWeight: 600, color: '#6B7772', borderBottom: '1px solid rgba(37,152,208,0.1)', whiteSpace: 'nowrap' }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {apts.map((a: any, i: number) => (
                    <tr key={a.id} style={{ background: i % 2 === 1 ? 'rgba(248,251,255,0.8)' : 'white' }}>
                      <td style={{ padding: '6px 10px', color: '#9BA8A3', fontFamily: 'monospace', fontSize: '0.7rem' }}>{a.id}</td>
                      <td style={{ padding: '6px 10px', fontWeight: 600, color: '#15231D' }}>{a.patient_name ?? a.patient_id}</td>
                      {canViewFullPatient && <td style={{ padding: '6px 10px' }}>{a.gender ?? '—'}</td>}
                      {canViewFullPatient && <td style={{ padding: '6px 10px' }}>{a.age ?? '—'}</td>}
                      <td style={{ padding: '6px 10px' }}>{a.appointment_day}</td>
                      <td style={{ padding: '6px 10px' }}>
                        <span style={{ padding: '2px 8px', borderRadius: 999, fontSize: '0.68rem', fontWeight: 600, background: a.status === 'scheduled' ? 'rgba(0,149,255,0.1)' : 'rgba(25,185,71,0.1)', color: a.status === 'scheduled' ? '#0095FF' : '#19B947' }}>
                          {a.status ?? 'scheduled'}
                        </span>
                      </td>
                      <td style={{ padding: '6px 10px' }}>
                        {a.risk_category ? (
                          <span style={{ color: RISK_COLORS[a.risk_category], fontWeight: 600, fontSize: '0.72rem' }}>{a.risk_category}</span>
                        ) : '—'}
                      </td>
                      <td style={{ padding: '6px 10px', fontSize: '0.7rem', color: '#6B7772' }}>{a.intervention ?? '—'}</td>
                      {canDelete && (
                        <td style={{ padding: '6px 10px' }}>
                          <button
                            onClick={() => deleteMut.mutate(a.id)}
                            disabled={deleteMut.isPending}
                            aria-label={`Delete appointment ${a.id}`}
                            style={{ background: 'none', border: 'none', color: '#FF5268', cursor: 'pointer', padding: 4 }}
                          >
                            <Trash2 size={14} strokeWidth={1.8} />
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 10 }}>
              <span style={{ fontSize: '0.72rem', color: '#9BA8A3' }}>Page {page + 1} of {Math.max(1, Math.ceil(total / 20))}</span>
              <div style={{ display: 'flex', gap: 8 }}>
                <button onClick={() => setPage((p) => Math.max(0, p - 1))} disabled={page === 0}
                  style={{ padding: '5px 12px', borderRadius: 7, border: '1px solid rgba(37,152,208,0.2)', background: 'transparent', fontSize: '0.75rem', cursor: 'pointer', color: '#3A5A6E' }}>← Prev</button>
                <button onClick={() => setPage((p) => p + 1)} disabled={(page + 1) * 20 >= total}
                  style={{ padding: '5px 12px', borderRadius: 7, border: '1px solid rgba(37,152,208,0.2)', background: 'transparent', fontSize: '0.75rem', cursor: 'pointer', color: '#3A5A6E' }}>Next →</button>
              </div>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
