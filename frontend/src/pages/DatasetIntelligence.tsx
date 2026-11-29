/* pages/DatasetIntelligence.tsx */
import { useQuery } from '@tanstack/react-query';
import { Database } from 'lucide-react';
import { fetchDatasetSummary } from '../services/api';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';
import { SkeletonBlock } from '../components/Skeleton';

export default function DatasetIntelligence() {
  const { data, isLoading, error } = useQuery({
    queryKey: ['dataset-summary'],
    queryFn: fetchDatasetSummary,
  });

  const d = data as any;

  return (
    <div>
      <PageHeader
        title="Dataset Intelligence"
        subtitle="Medical Appointment No Shows — Kaggle Dataset Quality Report"
        icon={<Database size={18} strokeWidth={1.6} />}
      />

      {error && (
        <div style={{ color: '#FF5268', marginBottom: 16, fontSize: '0.8rem' }}>
          API error: {String(error)}. Run the backend first.
        </div>
      )}

      {d?.status === 'not_processed' && (
        <div style={{ padding: 16, background: 'rgba(245,158,11,0.08)', borderRadius: 10, marginBottom: 16, fontSize: '0.8rem', color: '#92400E' }}>
          Dataset not yet processed. Run: <code>python -m ml.train --csv data/raw/KaggleV2-May-2016.csv --quick</code>
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>
        <Card title="Dataset Overview" tint="blue">
          {isLoading ? <SkeletonBlock lines={6} /> : (
            <>
              <Row label="Total rows (raw)" value={d?.total_rows_raw?.toLocaleString()} />
              <Row label="Total rows (clean)" value={d?.total_rows_clean?.toLocaleString()} />
              <Row label="Unique patients" value={d?.unique_patients?.toLocaleString()} />
              <Row label="No-show count" value={d?.noshow_count?.toLocaleString()} />
              <Row label="Show count" value={d?.show_count?.toLocaleString()} />
              <Row label="No-show rate" value={d?.noshow_rate != null ? `${(d.noshow_rate * 100).toFixed(2)}%` : '—'} />
            </>
          )}
        </Card>

        <Card title="Data Quality" tint="green">
          {isLoading ? <SkeletonBlock lines={6} /> : (
            <>
              <Row label="Duplicate appointment IDs" value={d?.duplicate_appointment_ids} />
              <Row label="Invalid target rows" value={d?.invalid_target_rows} />
              <Row label="Unparseable date rows" value={d?.unparseable_date_rows} />
              <Row label="Retrograde date rows" value={d?.retrograde_date_rows} />
              <Row label="Invalid age rows" value={d?.invalid_age_rows} />
              <Row label="Invalid gender rows" value={d?.invalid_gender_rows} />
            </>
          )}
        </Card>

        <Card title="Date Range" tint="lavender">
          {isLoading ? <SkeletonBlock lines={4} /> : (
            <>
              <Row label="Scheduled day min" value={d?.date_range?.scheduled_min?.slice(0, 10)} />
              <Row label="Scheduled day max" value={d?.date_range?.scheduled_max?.slice(0, 10)} />
              <Row label="Appointment day min" value={d?.date_range?.appointment_min?.slice(0, 10)} />
              <Row label="Appointment day max" value={d?.date_range?.appointment_max?.slice(0, 10)} />
            </>
          )}
        </Card>

        <Card title="Dataset Fingerprint & Attribution" tint="none">
          {isLoading ? <SkeletonBlock lines={4} /> : (
            <>
              <Row label="SHA-256 (first 16)" value={d?.dataset_fingerprint?.slice(0, 16)} />
              <Row label="Source" value="Kaggle — joniarroba/noshowappointments" />
              <Row label="License" value="CC0: Public Domain" />
              <Row label="Rows in schema" value={d?.total_rows_clean?.toLocaleString() ?? '—'} />
              <div style={{ marginTop: 10, padding: 10, background: 'rgba(220,236,249,0.5)', borderRadius: 8, fontSize: '0.72rem', color: '#6B7772', lineHeight: 1.5 }}>
                This dataset does not contain any real patient names or directly identifiable information.
                Used for academic and research purposes only.
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: unknown }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '7px 0', borderBottom: '1px solid rgba(37,152,208,0.07)' }}>
      <span style={{ fontSize: '0.8rem', color: '#6B7772' }}>{label}</span>
      <span style={{ fontSize: '0.84rem', fontWeight: 600, color: '#15231D', maxWidth: '55%', textAlign: 'right', wordBreak: 'break-all' }}>
        {String(value ?? '—')}
      </span>
    </div>
  );
}
