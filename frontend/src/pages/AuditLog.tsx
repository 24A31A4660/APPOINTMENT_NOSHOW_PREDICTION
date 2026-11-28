/* pages/AuditLog.tsx — Admin audit log viewer */
import { useQuery } from '@tanstack/react-query';
import { FileText } from 'lucide-react';
import { useState } from 'react';
import { fetchAuditLog } from '../services/api';
import PageHeader from '../components/PageHeader';
import { SkeletonBlock } from '../components/Skeleton';

export default function AuditLog() {
  const [page, setPage] = useState(0);
  const limit = 50;
  const { data, isLoading } = useQuery({
    queryKey: ['audit', page],
    queryFn: () => fetchAuditLog(limit, page * limit),
  });
  const entries = (data as any)?.entries ?? [];
  const total = (data as any)?.total ?? 0;

  const outcomeColor = (o: string) =>
    o === 'success' ? '#19B947' : o === 'denied' ? '#FF5268' : '#F59E0B';

  return (
    <div>
      <PageHeader
        title="Audit Log"
        subtitle={`${total} entries — sensitive actions are recorded`}
        icon={<FileText size={18} strokeWidth={1.6} />}
      />

      {isLoading ? <SkeletonBlock lines={8} /> : (
        <>
          <div style={{ overflowX: 'auto', border: '1px solid rgba(37,152,208,0.1)', borderRadius: 12 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.76rem' }}>
              <thead>
                <tr style={{ background: 'rgba(220,236,249,0.5)' }}>
                  {['Timestamp', 'User', 'Action', 'Resource', 'Outcome', 'Detail', 'IP'].map(h =>
                    <th key={h} style={{ padding: '7px 10px', textAlign: 'left', fontSize: '0.7rem', fontWeight: 600, color: '#6B7772' }}>{h}</th>
                  )}
                </tr>
              </thead>
              <tbody>
                {entries.map((e: any) => (
                  <tr key={e.id} style={{ borderBottom: '1px solid rgba(37,152,208,0.06)' }}>
                    <td style={td}>{e.timestamp?.replace('T', ' ')}</td>
                    <td style={td}><strong>{e.username ?? '—'}</strong></td>
                    <td style={td}>{e.action}</td>
                    <td style={td}>{e.resource ?? '—'}</td>
                    <td style={td}><span style={{ color: outcomeColor(e.outcome), fontWeight: 600 }}>{e.outcome}</span></td>
                    <td style={{ ...td, maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{e.detail ?? '—'}</td>
                    <td style={td}>{e.ip_address ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={{ display: 'flex', gap: 8, marginTop: 10, alignItems: 'center', fontSize: '0.78rem' }}>
            <button disabled={page === 0} onClick={() => setPage(p => p - 1)} style={btn}>← Prev</button>
            <span style={{ color: '#6B7772' }}>Page {page + 1} of {Math.max(1, Math.ceil(total / limit))}</span>
            <button disabled={(page + 1) * limit >= total} onClick={() => setPage(p => p + 1)} style={btn}>Next →</button>
          </div>
        </>
      )}
    </div>
  );
}

const td: React.CSSProperties = { padding: '7px 10px' };
const btn: React.CSSProperties = {
  padding: '5px 12px', borderRadius: 6, border: '1px solid rgba(37,152,208,0.2)',
  background: 'white', fontSize: '0.74rem', cursor: 'pointer', fontFamily: 'inherit',
};
