/* pages/Documentation.tsx */
import { BookOpen } from 'lucide-react';
import { BRAND } from '../config/brand';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';

export default function Documentation() {
  return (
    <div>
      <PageHeader title="Documentation" subtitle={`${BRAND.name} technical reference (${BRAND.methodologyName} methodology)`} icon={<BookOpen size={18} strokeWidth={1.6} />} />
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
        {[
          { title: 'CARE Methodology', tint: 'blue' as const, content: `CARE — Calibrated Appointment Risk and Explainability powers ${BRAND.name} and integrates: (1) Leakage-safe temporal patient behavior modeling, (2) Experimentally selected ML algorithms via validation PR-AUC, (3) Hyperparameter optimization, (4) Isotonic probability calibration, (5) Cost-sensitive decision thresholds (fn_cost=5, fp_cost=1 default), (6) Prediction uncertainty via ensemble disagreement, (7) SHAP explainability, (8) Resource-constrained intervention prioritization.` },
          { title: 'Feature Engineering', tint: 'green' as const, content: `Prediction timestamp: moment of appointment scheduling. Static features: Age, Gender, Scholarship, Hipertension, Diabetes, Alcoholism, Handcap. Appointment features: waiting_days, weekday, month, hour, same_day, weekend, age_group. Leakage-safe history: prev_appointment_count, prev_noshow_rate, consecutive_prev_noshows, ewm_noshow_rate, days_since_last_appointment. Cold-start: new patients receive base-rate priors.` },
          { title: 'Training Methodology', tint: 'lavender' as const, content: `Chronological splits: Train 0–55%, Val 55–70%, Calibration 70–85%, Test 85–100% of unique appointment dates. Model selection: validation PR-AUC only. Threshold optimization: calibration set only. Test set: untouched during all selection and tuning. 14 models compared: Dummy, LogReg, Decision Tree, Random Forest, KNN, AdaBoost, Gradient Boosting, Extra Trees, XGBoost, LightGBM, CatBoost, ANN, Soft Voting, Stacking.` },
          { title: 'API Endpoints', tint: 'none' as const, content: `GET /api/health — Server and model status. GET /api/dashboard — Overview metrics. GET /api/dataset/summary — Data quality report. GET /api/models — Model leaderboard. GET /api/models/metrics — Final metrics. GET /api/models/ablation — Ablation results. POST /api/predict — Single prediction. POST /api/predict/batch — CSV batch prediction. POST /api/explain — SHAP explanation. POST /api/interventions/plan — Intervention queue. POST /api/simulator — Impact simulation. GET /api/fairness — Group metrics. POST /api/monitoring/drift — Drift analysis. GET/POST /api/appointments — Appointment management.` },
        ].map(({ title, tint, content }) => (
          <Card key={title} title={title} tint={tint}>
            <p style={{ fontSize: '0.78rem', color: '#3A5A6E', lineHeight: 1.7, margin: 0 }}>{content}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}
