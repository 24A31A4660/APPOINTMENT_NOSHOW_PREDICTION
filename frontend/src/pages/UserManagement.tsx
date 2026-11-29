/* pages/UserManagement.tsx — Admin user CRUD, pending signup approval, and lifecycle controls */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Plus, ShieldAlert, Users, X } from 'lucide-react';
import { useState } from 'react';
import Card from '../components/Card';
import PageHeader from '../components/PageHeader';
import { SkeletonBlock } from '../components/Skeleton';
import { useAuth } from '../contexts/AuthContext';
import {
  approveSignup,
  createUser,
  fetchSignups,
  fetchUsers,
  reactivateUser,
  rejectSignup,
  suspendUser,
  updateUser,
  type ManagedUserRecord,
} from '../services/api';
import styles from './UserManagement.module.css';

const ROLES = ['admin', 'clinician', 'care_coordinator', 'front_desk', 'analyst', 'viewer'] as const;

const ROLE_LABELS: Record<string, string> = {
  admin: 'Admin',
  clinician: 'Clinician',
  care_coordinator: 'Care Coordinator',
  front_desk: 'Front Desk',
  analyst: 'Analyst',
  viewer: 'Viewer',
};

function statusClass(status: string): string {
  switch (status) {
    case 'active':
      return styles.badgeActive;
    case 'pending':
      return styles.badgePending;
    case 'rejected':
      return styles.badgeRejected;
    default:
      return styles.badgeSuspended;
  }
}

export default function UserManagement() {
  const qc = useQueryClient();
  const { user: currentUser, hasPermission } = useAuth();
  const canApprove = hasPermission('users:approve');

  const [activeTab, setActiveTab] = useState<'pending' | 'all'>(canApprove ? 'pending' : 'all');
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ username: '', full_name: '', email: '', password: '', role: 'viewer' });
  const [msg, setMsg] = useState<{ text: string; isError?: boolean } | null>(null);

  const [assignedRoles, setAssignedRoles] = useState<Record<number, string>>({});
  const [rejectingId, setRejectingId] = useState<number | null>(null);
  const [rejectReason, setRejectReason] = useState('');

  const { data: usersData, isLoading: usersLoading } = useQuery({
    queryKey: ['users'],
    queryFn: fetchUsers,
  });

  const { data: pendingData, isLoading: pendingLoading } = useQuery({
    queryKey: ['signups', 'pending'],
    queryFn: () => fetchSignups('pending'),
    enabled: canApprove,
  });

  const users: ManagedUserRecord[] = usersData?.users ?? [];
  const pendingSignups: ManagedUserRecord[] = pendingData?.signups ?? [];
  const pendingCount = pendingData?.pending_count ?? pendingSignups.length;

  const refreshAll = () => {
    void qc.invalidateQueries({ queryKey: ['users'] });
    void qc.invalidateQueries({ queryKey: ['signups'] });
  };

  const createMut = useMutation({
    mutationFn: () => createUser(form),
    onSuccess: () => {
      refreshAll();
      setShowCreate(false);
      setForm({ username: '', full_name: '', email: '', password: '', role: 'viewer' });
      setMsg({ text: 'User created cleanly.' });
    },
    onError: (e: Error) => setMsg({ text: e.message, isError: true }),
  });

  const roleMut = useMutation({
    mutationFn: ({ id, role }: { id: number; role: string }) => updateUser(id, { role }),
    onSuccess: () => {
      refreshAll();
      setMsg({ text: 'User role updated.' });
    },
    onError: (e: Error) => setMsg({ text: e.message, isError: true }),
  });

  const approveMut = useMutation({
    mutationFn: ({ id, role }: { id: number; role: string }) => approveSignup(id, role),
    onSuccess: (res) => {
      refreshAll();
      setMsg({ text: `Approved ${res.user.username} as ${ROLE_LABELS[res.user.role] ?? res.user.role}.` });
    },
    onError: (e: Error) => setMsg({ text: e.message, isError: true }),
  });

  const rejectMut = useMutation({
    mutationFn: ({ id, reason }: { id: number; reason?: string }) => rejectSignup(id, reason),
    onSuccess: (res) => {
      refreshAll();
      setRejectingId(null);
      setRejectReason('');
      setMsg({ text: `Rejected registration for ${res.user.username}.` });
    },
    onError: (e: Error) => setMsg({ text: e.message, isError: true }),
  });

  const suspendMut = useMutation({
    mutationFn: (id: number) => suspendUser(id),
    onSuccess: (res) => {
      refreshAll();
      setMsg({ text: `Suspended ${res.user.username}.` });
    },
    onError: (e: Error) => setMsg({ text: e.message, isError: true }),
  });

  const reactivateMut = useMutation({
    mutationFn: (id: number) => reactivateUser(id),
    onSuccess: (res) => {
      refreshAll();
      setMsg({ text: `Reactivated ${res.user.username}.` });
    },
    onError: (e: Error) => setMsg({ text: e.message, isError: true }),
  });

  return (
    <div>
      <PageHeader
        title="User Management"
        subtitle="Approve pending sign-ups, assign RBAC roles, and manage active workspace accounts"
        icon={<Users size={18} strokeWidth={1.6} />}
        actions={
          <button type="button" onClick={() => setShowCreate((v) => !v)} className={styles.primaryBtn}>
            <Plus size={14} strokeWidth={2.2} />
            <span>Add User</span>
          </button>
        }
      />

      {canApprove && (
        <div className={styles.tabs} role="tablist" aria-label="User views">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'pending'}
            onClick={() => setActiveTab('pending')}
            className={`${styles.tabBtn} ${activeTab === 'pending' ? styles.tabBtnActive : ''}`}
          >
            <span>Pending requests</span>
            <span className={styles.countBadge} aria-label={`${pendingCount} pending requests`}>
              {pendingCount}
            </span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'all'}
            onClick={() => setActiveTab('all')}
            className={`${styles.tabBtn} ${activeTab === 'all' ? styles.tabBtnActive : ''}`}
          >
            <span>All users ({users.length})</span>
          </button>
        </div>
      )}

      {msg && (
        <div
          role={msg.isError ? 'alert' : 'status'}
          className={`${styles.banner} ${msg.isError ? styles.errorBanner : ''}`}
        >
          {msg.text}
        </div>
      )}

      {showCreate && (
        <Card title="Create User" tint="blue">
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'flex-end' }}>
            <div>
              <label className={styles.label} htmlFor="create-username">Username</label>
              <input
                id="create-username"
                value={form.username}
                onChange={(e) => setForm((f) => ({ ...f, username: e.target.value }))}
                className={styles.input}
              />
            </div>
            <div>
              <label className={styles.label} htmlFor="create-fullname">Full Name</label>
              <input
                id="create-fullname"
                value={form.full_name}
                onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))}
                className={styles.input}
              />
            </div>
            <div>
              <label className={styles.label} htmlFor="create-email">Email (optional)</label>
              <input
                id="create-email"
                type="email"
                value={form.email}
                onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
                className={styles.input}
              />
            </div>
            <div>
              <label className={styles.label} htmlFor="create-password">Password (8+ chars)</label>
              <input
                id="create-password"
                type="password"
                value={form.password}
                onChange={(e) => setForm((f) => ({ ...f, password: e.target.value }))}
                className={styles.input}
              />
            </div>
            <div>
              <label className={styles.label} htmlFor="create-role">Role</label>
              <select
                id="create-role"
                value={form.role}
                onChange={(e) => setForm((f) => ({ ...f, role: e.target.value }))}
                className={styles.input}
              >
                {ROLES.map((r) => (
                  <option key={r} value={r}>
                    {ROLE_LABELS[r]}
                  </option>
                ))}
              </select>
            </div>
            <button
              type="button"
              onClick={() => createMut.mutate()}
              disabled={createMut.isPending || !form.username || form.password.length < 8}
              className={styles.approveBtn}
              style={{ height: 32 }}
            >
              {createMut.isPending ? 'Creating…' : 'Create'}
            </button>
          </div>
        </Card>
      )}

      {canApprove && activeTab === 'pending' && (
        pendingLoading ? (
          <SkeletonBlock lines={5} />
        ) : (
          <div className={styles.tableWrap}>
            {pendingSignups.length === 0 ? (
              <div className={styles.emptyState}>
                No pending registration requests right now. New self-registrations appear here for review.
              </div>
            ) : (
              <table className={styles.table}>
                <thead>
                  <tr className={styles.theadRow}>
                    <th className={styles.th}>Applicant</th>
                    <th className={styles.th}>Email</th>
                    <th className={styles.th}>Requested role</th>
                    <th className={styles.th}>Requested at</th>
                    <th className={styles.th}>Assign role</th>
                    <th className={styles.th}>Decision</th>
                  </tr>
                </thead>
                <tbody>
                  {pendingSignups.map((u) => {
                    const selectedRole =
                      assignedRoles[u.id] ??
                      (u.requested_role && ROLES.includes(u.requested_role as (typeof ROLES)[number])
                        ? u.requested_role
                        : 'viewer');
                    const isRejecting = rejectingId === u.id;
                    return (
                      <tr key={u.id} className={styles.tr}>
                        <td className={styles.td}>
                          <strong>{u.full_name || u.username}</strong>
                          <div className={styles.subText}>@{u.username}</div>
                        </td>
                        <td className={styles.td}>{u.email || '—'}</td>
                        <td className={styles.td}>
                          <span className={`${styles.badge} ${styles.badgePending}`}>
                            {u.requested_role ? (ROLE_LABELS[u.requested_role] ?? u.requested_role) : 'Not specified'}
                          </span>
                        </td>
                        <td className={styles.td}>{u.created_at?.slice(0, 16) ?? '—'}</td>
                        <td className={styles.td}>
                          <select
                            aria-label={`Assign role for ${u.username}`}
                            value={selectedRole}
                            onChange={(e) =>
                              setAssignedRoles((prev) => ({ ...prev, [u.id]: e.target.value }))
                            }
                            className={styles.input}
                          >
                            {ROLES.map((r) => (
                              <option key={r} value={r}>
                                {ROLE_LABELS[r]}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className={styles.td}>
                          {isRejecting ? (
                            <div className={styles.rejectInline}>
                              <input
                                type="text"
                                aria-label={`Rejection reason for ${u.username}`}
                                placeholder="Optional reason"
                                value={rejectReason}
                                onChange={(e) => setRejectReason(e.target.value)}
                                className={styles.input}
                                style={{ width: 155 }}
                              />
                              <button
                                type="button"
                                onClick={() => rejectMut.mutate({ id: u.id, reason: rejectReason })}
                                disabled={rejectMut.isPending}
                                className={styles.rejectBtn}
                              >
                                Confirm Reject
                              </button>
                              <button
                                type="button"
                                onClick={() => {
                                  setRejectingId(null);
                                  setRejectReason('');
                                }}
                                className={styles.secondaryBtn}
                              >
                                Cancel
                              </button>
                            </div>
                          ) : (
                            <div className={styles.actionsCell}>
                              <button
                                type="button"
                                onClick={() => approveMut.mutate({ id: u.id, role: selectedRole })}
                                disabled={approveMut.isPending}
                                className={styles.approveBtn}
                              >
                                <Check size={12} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                                Approve
                              </button>
                              <button
                                type="button"
                                onClick={() => {
                                  setRejectingId(u.id);
                                  setRejectReason('');
                                }}
                                className={styles.rejectBtn}
                              >
                                <X size={12} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                                Reject
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        )
      )}

      {(!canApprove || activeTab === 'all') && (
        usersLoading ? (
          <SkeletonBlock lines={6} />
        ) : (
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr className={styles.theadRow}>
                  <th className={styles.th}>ID</th>
                  <th className={styles.th}>User</th>
                  <th className={styles.th}>Email</th>
                  <th className={styles.th}>Role</th>
                  <th className={styles.th}>Status</th>
                  <th className={styles.th}>Created</th>
                  <th className={styles.th}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => {
                  const isSelf = currentUser?.id === u.id;
                  const statusVal = u.status || (u.is_active ? 'active' : 'suspended');
                  return (
                    <tr key={u.id} className={styles.tr}>
                      <td className={styles.td}>{u.id}</td>
                      <td className={styles.td}>
                        <strong>{u.full_name || u.username}</strong>
                        <div className={styles.subText}>@{u.username}</div>
                      </td>
                      <td className={styles.td}>{u.email || '—'}</td>
                      <td className={styles.td}>
                        {u.role ? (
                          <select
                            aria-label={`Role for ${u.username}`}
                            value={u.role}
                            disabled={isSelf}
                            onChange={(e) => roleMut.mutate({ id: u.id, role: e.target.value })}
                            className={styles.input}
                          >
                            {ROLES.map((r) => (
                              <option key={r} value={r}>
                                {ROLE_LABELS[r]}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <span className={styles.subText}>Unassigned</span>
                        )}
                      </td>
                      <td className={styles.td}>
                        <span className={`${styles.badge} ${statusClass(statusVal)}`}>{statusVal}</span>
                        {u.rejection_reason && (
                          <div className={styles.subText} title={u.rejection_reason}>
                            {u.rejection_reason}
                          </div>
                        )}
                      </td>
                      <td className={styles.td}>{u.created_at?.slice(0, 16) ?? '—'}</td>
                      <td className={styles.td}>
                        <div className={styles.actionsCell}>
                          {statusVal === 'active' && (
                            <button
                              type="button"
                              disabled={isSelf || suspendMut.isPending}
                              title={isSelf ? 'Cannot suspend your own account' : 'Suspend account'}
                              onClick={() => suspendMut.mutate(u.id)}
                              className={styles.secondaryBtn}
                            >
                              <ShieldAlert size={12} style={{ marginRight: 4, verticalAlign: 'middle' }} />
                              Suspend
                            </button>
                          )}
                          {(statusVal === 'suspended' || (statusVal === 'rejected' && u.role)) && (
                            <button
                              type="button"
                              disabled={reactivateMut.isPending}
                              onClick={() => reactivateMut.mutate(u.id)}
                              className={styles.approveBtn}
                            >
                              Reactivate
                            </button>
                          )}
                          {statusVal === 'pending' && (
                            <button
                              type="button"
                              onClick={() => setActiveTab('pending')}
                              className={styles.secondaryBtn}
                            >
                              Review request
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )
      )}
    </div>
  );
}
