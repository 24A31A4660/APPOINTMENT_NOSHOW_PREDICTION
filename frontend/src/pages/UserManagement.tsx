/* pages/UserManagement.tsx — Admin user CRUD */
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Users, Plus } from 'lucide-react';
import { useState } from 'react';
import { fetchUsers, createUser, updateUser } from '../services/api';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';

const ROLES = ['admin', 'clinician', 'care_coordinator', 'front_desk', 'analyst', 'viewer'];

export default function UserManagement() {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ['users'], queryFn: fetchUsers });
  const users = (data as any)?.users ?? [];

  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ username: '', password: '', role: 'viewer' });
  const [msg, setMsg] = useState('');

  const createMut = useMutation({
    mutationFn: () => createUser(form),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['users'] }); setShowCreate(false); setMsg('User created'); },
    onError: (e: any) => setMsg(e.message),
  });

  const toggleMut = useMutation({
    mutationFn: ({ id, active }: { id: number; active: boolean }) => updateUser(id, { is_active: active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }),
  });

  const roleMut = useMutation({
    mutationFn: ({ id, role }: { id: number; role: string }) => updateUser(id, { role }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['users'] }),
  });

  return (
    <div>
      <PageHeader
        title="User Management"
        subtitle="Manage platform users and roles (admin only)"
        icon={<Users size={18} strokeWidth={1.6} />}
        actions={
          <button onClick={() => setShowCreate(v => !v)} style={{
            display: 'flex', gap: 5, alignItems: 'center', padding: '7px 14px', borderRadius: 8,
            background: '#2598D0', color: 'white', border: 'none', fontSize: '0.78rem', fontWeight: 600, cursor: 'pointer',
          }}><Plus size={13} strokeWidth={2} /> Add User</button>
        }
      />

      {msg && <div style={{ padding: '8px 14px', borderRadius: 8, background: 'rgba(37,152,208,0.08)', fontSize: '0.78rem', color: '#2598D0', marginBottom: 12 }}>{msg}</div>}

      {showCreate && (
        <Card title="Create User" tint="blue">
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'flex-end' }}>
            <div>
              <label style={lbl}>Username</label>
              <input value={form.username} onChange={e => setForm(f => ({ ...f, username: e.target.value }))} style={inp} />
            </div>
            <div>
              <label style={lbl}>Password (8+ chars)</label>
              <input type="password" value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} style={inp} />
            </div>
            <div>
              <label style={lbl}>Role</label>
              <select value={form.role} onChange={e => setForm(f => ({ ...f, role: e.target.value }))} style={inp}>
                {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
              </select>
            </div>
            <button onClick={() => createMut.mutate()} disabled={createMut.isPending || !form.username || form.password.length < 8}
              style={{ padding: '7px 16px', borderRadius: 8, border: 'none', background: '#19B947', color: 'white', fontSize: '0.78rem', fontWeight: 600, cursor: 'pointer' }}>
              {createMut.isPending ? 'Creating…' : 'Create'}
            </button>
          </div>
        </Card>
      )}

      {isLoading ? <SkeletonBlock lines={6} /> : (
        <div style={{ overflowX: 'auto', border: '1px solid rgba(37,152,208,0.1)', borderRadius: 12, marginTop: 12 }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
            <thead>
              <tr style={{ background: 'rgba(220,236,249,0.5)' }}>
                {['ID','Username','Role','Active','Created','Actions'].map(h =>
                  <th key={h} style={{ padding: '8px 12px', textAlign: 'left', fontSize: '0.72rem', fontWeight: 600, color: '#6B7772' }}>{h}</th>
                )}
              </tr>
            </thead>
            <tbody>
              {users.map((u: any) => (
                <tr key={u.id} style={{ borderBottom: '1px solid rgba(37,152,208,0.06)' }}>
                  <td style={td}>{u.id}</td>
                  <td style={td}><strong>{u.username}</strong></td>
                  <td style={td}>
                    <select value={u.role} onChange={e => roleMut.mutate({ id: u.id, role: e.target.value })}
                      style={{ ...inp, padding: '3px 6px', fontSize: '0.72rem' }}>
                      {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
                    </select>
                  </td>
                  <td style={td}>
                    <span style={{ color: u.is_active ? '#19B947' : '#FF5268', fontWeight: 600 }}>
                      {u.is_active ? 'Yes' : 'No'}
                    </span>
                  </td>
                  <td style={td}>{u.created_at?.slice(0, 16)}</td>
                  <td style={td}>
                    <button onClick={() => toggleMut.mutate({ id: u.id, active: !u.is_active })}
                      style={{ padding: '3px 10px', borderRadius: 6, border: '1px solid #ccc', background: 'white', fontSize: '0.7rem', cursor: 'pointer' }}>
                      {u.is_active ? 'Deactivate' : 'Activate'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const lbl: React.CSSProperties = { display: 'block', fontSize: '0.7rem', fontWeight: 600, color: '#6B7772', marginBottom: 3 };
const inp: React.CSSProperties = { height: 30, padding: '0 8px', borderRadius: 7, border: '1px solid rgba(37,152,208,0.2)', background: 'rgba(248,251,255,0.8)', fontSize: '0.78rem', fontFamily: 'inherit' };
const td: React.CSSProperties = { padding: '8px 12px' };
