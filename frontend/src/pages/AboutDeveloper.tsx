/* pages/AboutDeveloper.tsx */
import { BRAND } from '../config/brand';

export default function AboutDeveloper() {
  return (
    <div style={{ maxWidth: 700, margin: '0 auto' }}>
      <div style={{ background: 'linear-gradient(135deg, rgba(37,152,208,0.08) 0%, rgba(196,249,250,0.3) 100%)', borderRadius: 16, padding: 32, marginBottom: 20, border: '1px solid rgba(37,152,208,0.12)' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 20, marginBottom: 20 }}>
          <div style={{ width: 72, height: 72, borderRadius: '50%', background: 'linear-gradient(135deg, #2598D0, #0A4F7E)', display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '1.8rem', color: 'white' }}>
            AT
          </div>
          <div>
            <h1 style={{ fontSize: '1.25rem', fontWeight: 700, color: '#15231D', margin: 0, letterSpacing: '-0.02em' }}>Akshay Kountesh Tolem</h1>
            <p style={{ fontSize: '0.82rem', color: '#6B7772', margin: '4px 0 0' }}>Machine Learning Engineer · Full-Stack Developer · Healthcare AI</p>
            <p style={{ fontSize: '0.78rem', color: '#2598D0', margin: '4px 0 0', fontWeight: 500 }}>{BRAND.name} — {BRAND.tagline}</p>
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
          {[
            ['Product', BRAND.name],
            ['Methodology', BRAND.methodologyFull],
            ['Domain', 'AI · ML · Healthcare Analytics'],
            ['Type', 'Binary Classification · Supervised Learning'],
            ['Dataset', 'Kaggle — Medical Appointment No Shows (~110K records)'],
            ['Tagline', BRAND.tagline],
          ].map(([label, value]) => (
            <div key={label} style={{ padding: '10px 14px', background: 'rgba(255,255,255,0.7)', borderRadius: 10, border: '1px solid rgba(37,152,208,0.1)' }}>
              <div style={{ fontSize: '0.68rem', color: '#9BA8A3', marginBottom: 2, textTransform: 'uppercase', letterSpacing: '0.05em' }}>{label}</div>
              <div style={{ fontSize: '0.8rem', fontWeight: 600, color: '#15231D' }}>{value}</div>
            </div>
          ))}
        </div>
      </div>

      <div style={{ padding: '16px 20px', background: 'rgba(237,231,255,0.5)', borderRadius: 12, border: '1px solid rgba(139,92,246,0.15)', fontSize: '0.8rem', color: '#3A5A6E', lineHeight: 1.6 }}>
        <strong>About {BRAND.name}:</strong> This application implements a complete healthcare appointment intelligence platform powered by the {BRAND.methodologyFull} methodology. It compares 14 ML/DL algorithms on the real Kaggle dataset with leakage-safe temporal feature engineering, probability calibration, cost-sensitive threshold optimization, and SHAP explainability. {BRAND.safetyNote}
      </div>
    </div>
  );
}
