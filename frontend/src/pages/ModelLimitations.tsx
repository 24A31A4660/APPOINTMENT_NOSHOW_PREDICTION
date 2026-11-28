/* pages/ModelLimitations.tsx */
import { Info } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import Card from '../components/Card';

export default function ModelLimitations() {
  return (
    <div>
      <PageHeader title="Model Limitations & Responsible Use" subtitle="Transparent disclosure of assumptions and constraints" icon={<Info size={18} strokeWidth={1.6} />} />
      <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
        {[
          { title: 'Dataset Representativeness', tint: 'amber' as const, items: [
            'Data collected in Vitória, Espírito Santo, Brazil (2015–2016)',
            'May not generalize to other regions, healthcare systems or time periods',
            'Dataset includes historical biases present in original appointment records',
          ]},
          { title: 'Model Limitations', tint: 'blue' as const, items: [
            'Predictions are probabilistic estimates, not certainties',
            'Model trained on historical patterns that may not reflect future behavior',
            'Cold-start problem: new patients have limited history for prediction',
            'Class imbalance handled via weighting — may affect precision/recall trade-off',
            'Stacking ensemble uses CV folds that may not perfectly prevent leakage on small groups',
          ]},
          { title: 'Deployment Constraints', tint: 'lavender' as const, items: [
            'SMS_received is excluded: availability at prediction time is ambiguous',
            'Patient history features require sorted chronological data',
            'Model requires retraining as patient population shifts (monitor drift)',
            'Threshold was optimized for fn_cost=5, fp_cost=1 — adjust for your context',
          ]},
          { title: 'Responsible Use Requirements', tint: 'none' as const, items: [
            'This system is an appointment scheduling support tool — NOT a medical diagnosis system',
            'Predictions must NEVER be used to automatically cancel or deny appointments',
            'Human oversight is required for all decisions affecting patient care',
            'Do not use predicted risk as a reason to deny healthcare access',
            'Regularly audit predictions for demographic disparities',
            'Ensure patients are informed if AI supports scheduling decisions',
          ]},
        ].map(({ title, tint, items }) => (
          <Card key={title} title={title} tint={tint}>
            <ul style={{ margin: 0, padding: '0 0 0 16px', display: 'flex', flexDirection: 'column', gap: 6 }}>
              {items.map((item) => (
                <li key={item} style={{ fontSize: '0.8rem', color: '#3A5A6E', lineHeight: 1.5 }}>{item}</li>
              ))}
            </ul>
          </Card>
        ))}
      </div>
    </div>
  );
}
