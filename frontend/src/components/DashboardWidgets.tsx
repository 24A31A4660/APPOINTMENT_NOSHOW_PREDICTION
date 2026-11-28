/* frontend/src/components/DashboardWidgets.tsx — Shared role-specific dashboard widget renderers */
import { ArrowRight, Files, ShieldCheck, Users } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts';
import Card from './Card';
import styles from '../pages/Dashboard.module.css';

const RISK_BUCKET_COLORS: Record<string, string> = {
  low: '#16A34A',
  moderate: '#D97706',
  high: '#DC2626',
};

function fmtVal(n: unknown): string {
  if (n == null || n === 'N/A') return '—';
  if (typeof n === 'number') {
    return n >= 1000 ? n.toLocaleString() : Number(n.toFixed(4)).toString();
  }
  return String(n);
}

function pctVal(n: unknown): string {
  if (n == null) return '—';
  return `${(Number(n) * 100).toFixed(1)}%`;
}

function riskBadgeClass(label: string): string {
  const lower = label.toLowerCase();
  if (lower.includes('high')) return styles.badgeHigh;
  if (lower.includes('moderate')) return styles.badgeMod;
  return styles.badgeLow;
}

export function RiskDistributionWidget({ data }: { data: any }) {
  const buckets: Array<{ label: string; key: string; count: number; pct: number }> =
    data?.buckets ?? [];

  return (
    <Card
      title="Appointment Risk Analytics"
      subtitle={data?.source ?? 'Distribution by calibrated predicted risk tier'}
      tint="blue"
    >
      {buckets.length === 0 ? (
        <p className={styles.emptyNote}>Test predictions unavailable — train the model first.</p>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={190}>
            <PieChart>
              <Pie
                data={buckets}
                cx="50%"
                cy="50%"
                innerRadius={52}
                outerRadius={78}
                paddingAngle={3}
                dataKey="count"
                nameKey="label"
                isAnimationActive={false}
              >
                {buckets.map((b) => (
                  <Cell key={b.key} fill={RISK_BUCKET_COLORS[b.key] ?? '#0284C7'} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  fontSize: '0.75rem',
                  borderRadius: 8,
                  background: 'var(--kpi-bg, #FFFFFF)',
                  border: '1px solid var(--kpi-border, #e5e7eb)',
                  color: 'var(--kpi-value, #15231D)',
                }}
                formatter={((value: unknown, _name: unknown, props: any) => [
                  `${Number(value).toLocaleString()} (${props?.payload?.pct ?? 0}%)`,
                  props?.payload?.label ?? '',
                ]) as any}
              />
            </PieChart>
          </ResponsiveContainer>
          <div className={styles.legendRow}>
            {buckets.map((b) => (
              <span key={b.key} className={styles.legendItem}>
                <span
                  className={styles.legendDot}
                  style={{ background: RISK_BUCKET_COLORS[b.key] ?? '#0284C7' }}
                />
                {b.label}: {b.count.toLocaleString()} ({b.pct}%)
              </span>
            ))}
          </div>
        </>
      )}
    </Card>
  );
}

export function ModelPerformanceWidget({ model }: { model: any }) {
  const rows = [
    { label: 'PR-AUC (primary)', value: pctVal(model?.pr_auc), color: 'var(--metric-blue)' },
    { label: 'ROC-AUC', value: pctVal(model?.roc_auc), color: 'var(--metric-green)' },
    { label: 'Recall', value: pctVal(model?.recall), color: 'var(--metric-amber)' },
    { label: 'Precision', value: pctVal(model?.precision), color: 'var(--metric-purple)' },
    { label: 'F1-Score', value: pctVal(model?.f1), color: 'var(--metric-cyan)' },
    { label: 'Threshold', value: fmtVal(model?.threshold), color: 'var(--metric-neutral)' },
  ];

  return (
    <Card title="Model Performance Overview" subtitle="Key metrics at optimal threshold" tint="green">
      {!model ? (
        <p className={styles.emptyNote}>Model metrics unavailable — train the pipeline first.</p>
      ) : (
        <div className={styles.metricList}>
          {rows.map((row) => (
            <div key={row.label} className={styles.metricRow}>
              <span className={styles.metricLabel}>{row.label}</span>
              <span className={styles.metricVal} style={{ color: row.color }}>
                {row.value}
              </span>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

export function InsightsWidget({ insights }: { insights: Array<{ id: string; color: string; text: string }> }) {
  return (
    <Card title="AI Insights" subtitle="Derived strictly from dataset and evaluation records" tint="lavender">
      <div className={styles.metricList}>
        {insights.map((item) => (
          <div key={item.id} style={{ display: 'flex', gap: 9, alignItems: 'flex-start' }}>
            <span
              className={styles.legendDot}
              style={{ background: item.color, marginTop: 6 }}
            />
            <span style={{ fontSize: '0.78rem', color: 'var(--card-body, #2C443B)', lineHeight: 1.5 }}>
              {item.text}
            </span>
          </div>
        ))}
      </div>
    </Card>
  );
}

export function SystemHealthWidget({ health }: { health: any }) {
  const auditEvents: Array<any> = health?.latest_audit_events ?? [];
  const driftOk = !health?.drift_status?.alert;

  return (
    <Card title="System Health & Governance" subtitle="Users, retrain status, drift & latest audit log" tint="amber">
      <div className={styles.statStrip2} style={{ marginBottom: 12 }}>
        <div className={styles.statBox}>
          <span className={styles.statBoxLabel}>
            <Users size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
            Active Users
          </span>
          <span className={styles.statBoxVal}>{health?.active_users ?? 0}</span>
        </div>
        <div className={styles.statBox}>
          <span className={styles.statBoxLabel}>
            <ShieldCheck size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
            Drift Status
          </span>
          <span className={styles.statBoxVal} style={{ fontSize: '1.05rem' }}>
            <span className={`${styles.badge} ${driftOk ? styles.badgeLow : styles.badgeHigh}`}>
              {health?.drift_status?.status_label ?? 'Unknown'}
            </span>
          </span>
        </div>
      </div>

      <div className={styles.metricList} style={{ marginBottom: 12 }}>
        <div className={styles.metricRow}>
          <span className={styles.metricLabel}>Last Model Retrain</span>
          <span className={styles.metricVal} style={{ color: 'var(--metric-blue)', fontSize: '0.78rem' }}>
            {health?.last_model_retrain_date ?? 'Not trained'} ({health?.training_mode ?? '—'})
          </span>
        </div>
      </div>

      <div className={styles.rowSecondary} style={{ fontWeight: 600, marginBottom: 6 }}>
        Latest Audit Events (system actions only)
      </div>
      {auditEvents.length === 0 ? (
        <p className={styles.emptyNote}>No audit events logged yet.</p>
      ) : (
        <div className={styles.listRows}>
          {auditEvents.map((ev) => (
            <div key={ev.id} className={styles.listRow}>
              <div>
                <div className={styles.rowPrimary}>{ev.action}</div>
                <div className={styles.rowSecondary}>{ev.username} · {String(ev.timestamp ?? '').slice(0, 19)}</div>
              </div>
              <span className={`${styles.badge} ${ev.outcome === 'success' ? styles.badgeLow : styles.badgeHigh}`}>
                {ev.outcome}
              </span>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

export function RiskCountsWidget({ riskCounts }: { riskCounts: any }) {
  return (
    <Card
      title="Predicted Risk Tiers"
      subtitle={`Calibrated breakdown for ${riskCounts?.selected_date ?? 'selected date'}`}
      tint="blue"
    >
      {!riskCounts ? (
        <p className={styles.emptyNote}>Predicted risk counts unavailable for this date.</p>
      ) : (
        <div className={styles.statStrip3}>
          <div className={styles.statBox}>
            <span className={styles.statBoxLabel}>High Risk</span>
            <span className={styles.statBoxVal} style={{ color: 'var(--metric-danger)' }}>
              {Number(riskCounts.high ?? 0).toLocaleString()}
            </span>
            <span className={styles.statBoxSub}>P &gt;= 50%</span>
          </div>
          <div className={styles.statBox}>
            <span className={styles.statBoxLabel}>Moderate Risk</span>
            <span className={styles.statBoxVal} style={{ color: 'var(--metric-amber)' }}>
              {Number(riskCounts.moderate ?? 0).toLocaleString()}
            </span>
            <span className={styles.statBoxSub}>25% – 49%</span>
          </div>
          <div className={styles.statBox}>
            <span className={styles.statBoxLabel}>Low Risk</span>
            <span className={styles.statBoxVal} style={{ color: 'var(--metric-green)' }}>
              {Number(riskCounts.low ?? 0).toLocaleString()}
            </span>
            <span className={styles.statBoxSub}>&lt; 25%</span>
          </div>
        </div>
      )}
    </Card>
  );
}

export function HighRiskAppointmentsWidget({ items }: { items: Array<any> }) {
  return (
    <Card
      title="Highest-Risk Appointments"
      subtitle="Click any record to inspect full prediction & SHAP details"
      tint="none"
    >
      {items.length === 0 ? (
        <p className={styles.emptyNote}>No scored appointments available on this date.</p>
      ) : (
        <div className={styles.listRows}>
          {items.map((item) => {
            const qs = new URLSearchParams(item.link_params ?? {}).toString();
            return (
              <Link
                key={item.appointment_id}
                to={`/predict?${qs}`}
                className={`${styles.listRow} ${styles.listRowInteractive}`}
              >
                <div>
                  <div className={styles.rowPrimary}>
                    Appt #{item.appointment_id} · Patient #{String(item.patient_id).slice(-6)}
                  </div>
                  <div className={styles.rowSecondary}>
                    Age {item.age} · {item.gender} · Booked {item.scheduled_date}
                  </div>
                </div>
                <span className={`${styles.badge} ${riskBadgeClass(item.risk_category)}`}>
                  {pctVal(item.prob_noshow)} · {item.risk_category}
                </span>
              </Link>
            );
          })}
        </div>
      )}
    </Card>
  );
}

export function RiskDriversWidget({ riskDrivers }: { riskDrivers: any }) {
  const drivers: Array<any> = riskDrivers?.drivers ?? [];
  return (
    <Card
      title="Top Risk Drivers (SHAP)"
      subtitle={`Most frequent positive contributors (${riskDrivers?.method ?? 'SHAP'})`}
      tint="lavender"
    >
      {drivers.length === 0 ? (
        <p className={styles.emptyNote}>No SHAP driver summary available for this date.</p>
      ) : (
        <div className={styles.metricList}>
          {drivers.map((d) => (
            <div key={d.feature} className={styles.metricRow}>
              <div>
                <div className={styles.metricLabel}>{d.label}</div>
                <div className={styles.rowSecondary}>
                  {d.feature} · in {d.count}/{d.sample_size} top-risk visits
                </div>
              </div>
              <span className={styles.metricVal} style={{ color: 'var(--metric-purple)' }}>
                +{Number(d.mean_shap).toFixed(3)}
              </span>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}

export function FollowUpQueueWidget({ queue }: { queue: Array<any> }) {
  return (
    <Card
      title="Follow-Up Outreach Queue"
      subtitle="High-risk appointments with no logged outreach or reminder"
      tint="blue"
    >
      {queue.length === 0 ? (
        <p className={styles.emptyNote}>No unlogged high-risk appointments on this date.</p>
      ) : (
        <div className={styles.listRows}>
          {queue.map((item) => (
            <Link
              key={`${item.source}-${item.appointment_id}`}
              to="/interventions"
              className={`${styles.listRow} ${styles.listRowInteractive}`}
            >
              <div>
                <div className={styles.rowPrimary}>
                  {item.appointment_id} · Patient #{String(item.patient_id).slice(-6)}
                </div>
                <div className={styles.rowSecondary}>
                  {item.recommended_action} · {pctVal(item.prob_noshow)}
                </div>
              </div>
              <span className={`${styles.badge} ${riskBadgeClass(item.risk_category)}`}>
                {item.intervention_status}
              </span>
            </Link>
          ))}
        </div>
      )}
    </Card>
  );
}

export function InterventionSummaryWidget({ summary }: { summary: any }) {
  return (
    <Card
      title="Intervention Status"
      subtitle={summary?.source_note ?? 'Outreach prioritization breakdown'}
      tint="green"
    >
      <div className={styles.statStrip3}>
        <div className={styles.statBox}>
          <span className={styles.statBoxLabel}>Planned</span>
          <span className={styles.statBoxVal} style={{ color: 'var(--metric-blue)' }}>
            {Number(summary?.planned ?? 0).toLocaleString()}
          </span>
          <span className={styles.statBoxSub}>Within daily cap (50)</span>
        </div>
        <div className={styles.statBox}>
          <span className={styles.statBoxLabel}>Done</span>
          <span className={styles.statBoxVal} style={{ color: 'var(--metric-green)' }}>
            {Number(summary?.done ?? 0).toLocaleString()}
          </span>
          <span className={styles.statBoxSub}>SMS / completed</span>
        </div>
        <div className={styles.statBox}>
          <span className={styles.statBoxLabel}>Pending</span>
          <span className={styles.statBoxVal} style={{ color: 'var(--metric-amber)' }}>
            {Number(summary?.pending ?? 0).toLocaleString()}
          </span>
          <span className={styles.statBoxSub}>Awaiting action</span>
        </div>
      </div>
    </Card>
  );
}

export function BatchShortcutWidget({ shortcut }: { shortcut: any }) {
  return (
    <Card
      title="Batch Schedule Scoring"
      subtitle={shortcut?.description ?? 'Upload an appointment CSV to prioritize outreach'}
      tint="amber"
    >
      <Link to={shortcut?.to ?? '/batch'} className={styles.ctaBtn}>
        <Files size={16} strokeWidth={1.8} />
        <span>{shortcut?.label ?? 'Open Batch Prediction'}</span>
        <ArrowRight size={15} strokeWidth={2} />
      </Link>
    </Card>
  );
}

export function OperationalCountsWidget({ counts }: { counts: any }) {
  return (
    <Card
      title="Check-In & Reminder Counts"
      subtitle={`Operational queue for ${counts?.selected_date ?? 'selected date'}`}
      tint="blue"
    >
      <div className={styles.statStrip2}>
        <div className={styles.statBox}>
          <span className={styles.statBoxLabel}>Reminders Pending</span>
          <span className={styles.statBoxVal} style={{ color: 'var(--metric-amber)' }}>
            {Number(counts?.reminders_pending ?? 0).toLocaleString()}
          </span>
          <span className={styles.statBoxSub}>SMS not yet sent</span>
        </div>
        <div className={styles.statBox}>
          <span className={styles.statBoxLabel}>High-Risk Flags</span>
          <span className={styles.statBoxVal} style={{ color: 'var(--metric-danger)' }}>
            {Number(counts?.high_risk_flags ?? 0).toLocaleString()}
          </span>
          <span className={styles.statBoxSub}>Confirmation priority</span>
        </div>
      </div>
    </Card>
  );
}

export function UpcomingAppointmentsWidget({ items }: { items: Array<any> }) {
  return (
    <Card
      title="Upcoming Appointments"
      subtitle="Limited operational view (ID/name, schedule status, reminder status)"
      tint="none"
    >
      {items.length === 0 ? (
        <p className={styles.emptyNote}>No upcoming appointments for this date.</p>
      ) : (
        <div className={styles.tableWrap}>
          <table className={styles.table}>
            <thead>
              <tr>
                <th>Patient / Ref</th>
                <th>Date &amp; Slot</th>
                <th>Reminder</th>
                <th>Flag</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.appointment_ref}>
                  <td>
                    <div className={styles.rowPrimary}>{item.display_name}</div>
                    <div className={styles.rowSecondary}>{item.appointment_ref}</div>
                  </td>
                  <td>
                    <div>{item.date}</div>
                    <div className={styles.rowSecondary}>{item.time_label}</div>
                  </td>
                  <td>
                    <span
                      className={`${styles.badge} ${
                        item.reminder_status === 'Sent' ? styles.badgeLow : styles.badgeMod
                      }`}
                    >
                      {item.reminder_status}
                    </span>
                  </td>
                  <td>
                    <span className={`${styles.badge} ${riskBadgeClass(item.risk_flag)}`}>
                      {item.risk_flag}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

export function FairnessSummaryWidget({ fairness }: { fairness: any }) {
  const groups: Array<any> = fairness?.groups ?? [];
  return (
    <Card
      title="Fairness Summary"
      subtitle="Descriptive subgroup metrics across evaluation cohorts"
      tint="green"
    >
      {groups.length === 0 ? (
        <p className={styles.emptyNote}>Fairness metrics unavailable — run training pipeline first.</p>
      ) : (
        <>
          <div className={styles.statStrip2} style={{ marginBottom: 10 }}>
            <div className={styles.statBox}>
              <span className={styles.statBoxLabel}>Recall Gap</span>
              <span className={styles.statBoxVal} style={{ color: 'var(--metric-amber)' }}>
                {pctVal(fairness.recall_gap)}
              </span>
            </div>
            <div className={styles.statBox}>
              <span className={styles.statBoxLabel}>PR-AUC Gap</span>
              <span className={styles.statBoxVal} style={{ color: 'var(--metric-blue)' }}>
                {pctVal(fairness.pr_auc_gap)}
              </span>
            </div>
          </div>
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>Subgroup</th>
                  <th>N</th>
                  <th>PR-AUC</th>
                  <th>Recall</th>
                </tr>
              </thead>
              <tbody>
                {groups.map((g) => (
                  <tr key={g.group}>
                    <td>{g.group}</td>
                    <td>{Number(g.n).toLocaleString()}</td>
                    <td>{pctVal(g.pr_auc)}</td>
                    <td>{pctVal(g.recall)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </Card>
  );
}

export function DriftStatusWidget({ drift }: { drift: any }) {
  const ok = !drift?.alert;
  return (
    <Card
      title="Population & Drift Status"
      subtitle={`Baseline comparison (${drift?.compared_date ?? 'training reference'})`}
      tint="amber"
    >
      <div className={styles.metricList}>
        <div className={styles.metricRow}>
          <span className={styles.metricLabel}>Drift Status</span>
          <span className={`${styles.badge} ${ok ? styles.badgeLow : styles.badgeHigh}`}>
            {drift?.status_label ?? 'Unknown'}
          </span>
        </div>
        <div className={styles.metricRow}>
          <span className={styles.metricLabel}>Reference Age Mean</span>
          <span className={styles.metricVal} style={{ color: 'var(--metric-blue)' }}>
            {fmtVal(drift?.reference_age_mean)} yrs
          </span>
        </div>
        <div className={styles.metricRow}>
          <span className={styles.metricLabel}>Selected Date Age Mean</span>
          <span className={styles.metricVal} style={{ color: 'var(--metric-green)' }}>
            {drift?.current_age_mean != null ? `${drift.current_age_mean} yrs` : '—'}
          </span>
        </div>
        <div className={styles.metricRow}>
          <span className={styles.metricLabel}>Age Mean Shift</span>
          <span className={styles.metricVal} style={{ color: 'var(--metric-amber)' }}>
            {drift?.age_shift != null ? `${drift.age_shift > 0 ? '+' : ''}${drift.age_shift} yrs` : '—'}
          </span>
        </div>
        <div className={styles.metricRow}>
          <span className={styles.metricLabel}>Missing Values</span>
          <span className={styles.metricVal} style={{ color: 'var(--metric-cyan)' }}>
            {drift?.missing_pct != null ? `${drift.missing_pct}%` : '—'}
          </span>
        </div>
      </div>
    </Card>
  );
}
