/* pages/NotImplemented.tsx */
import { Construction } from 'lucide-react';

interface Props { title: string; }

export default function NotImplemented({ title }: Props) {
  return (
    <div style={{
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
      minHeight: 300, gap: 16, color: '#9BA8A3',
    }}>
      <Construction size={40} strokeWidth={1.2} />
      <div style={{ textAlign: 'center' }}>
        <h2 style={{ fontSize: '1rem', fontWeight: 600, color: '#6B7772', margin: 0 }}>{title}</h2>
        <p style={{ fontSize: '0.8rem', margin: '8px 0 0', color: '#9BA8A3' }}>
          Not implemented yet — listed as pending in DEVELOPMENT_PLAN.md
        </p>
      </div>
    </div>
  );
}
