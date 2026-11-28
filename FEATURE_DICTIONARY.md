# 📖 FEATURE DICTIONARY — SlotWise

> Comprehensive documentation of all features used in the CARE no-show prediction model inside **SlotWise**.
> **Prediction timestamp:** The model predicts at the moment of appointment scheduling, using only information available at that time. No future information is used.

---

## 🚨 Leakage Safety Principle

All features are computed with strict temporal ordering:
- Features for appointment _i_ are computed using only appointments scheduled **before** appointment _i_
- Patient history features use **exclusive** history (appointments the patient attended/missed before the current one)
- `SMS_received` is excluded from prediction features (sent after scheduling, unavailable at prediction time)
- Dataset is sorted chronologically by `ScheduledDay` before any feature computation

---

## 🗓️ Temporal / Scheduling Features

| Feature | Type | Range | Description | Leakage-safe? |
|---------|------|-------|-------------|--------------|
| `waiting_days` | numeric | ≥0 | Days between scheduling date and appointment date: `(AppointmentDay - ScheduledDay.date()).days`, clipped to 0 minimum | ✅ Yes |
| `appointment_weekday` | integer | 0–6 | Day of week of the appointment date (Mon=0, Sun=6) | ✅ Yes |
| `appointment_month` | integer | 1–12 | Calendar month of the appointment | ✅ Yes |
| `scheduling_weekday` | integer | 0–6 | Day of week when the patient scheduled (Mon=0, Sun=6) | ✅ Yes |
| `scheduling_hour` | integer | 0–23 | Hour of day when scheduling occurred (from `ScheduledDay` timestamp) | ✅ Yes |
| `is_same_day` | binary | 0/1 | 1 if appointment was scheduled for the same day (`waiting_days == 0`) | ✅ Yes |
| `is_weekend` | binary | 0/1 | 1 if appointment falls on Saturday or Sunday | ✅ Yes |

**Insight:** `waiting_days` is the strongest individual predictor. Appointments scheduled further in advance have higher no-show rates. Same-day appointments (is_same_day=1) have very low no-show rates.

---

## 👤 Patient Demographics

| Feature | Type | Range | Description | Leakage-safe? |
|---------|------|-------|-------------|--------------|
| `age_scaled` | float | ≈0–1 | Patient age normalised by dividing by 100. Raw ages are clipped to [0, 115]. | ✅ Yes |
| `gender_encoded` | binary | 0/1 | 1 for Female, 0 for Male. Original dataset is 65% female. | ✅ Yes |

---

## 🏥 Medical Condition Flags

| Feature | Type | Range | Description | Leakage-safe? |
|---------|------|-------|-------------|--------------|
| `Hipertension` | binary | 0/1 | Patient has hypertension (self-reported at registration) | ✅ Yes |
| `Diabetes` | binary | 0/1 | Patient has diabetes (self-reported at registration) | ✅ Yes |
| `Alcoholism` | binary | 0/1 | Patient has alcoholism (self-reported at registration) | ✅ Yes |
| `Handcap` | integer | 0–4 | Disability level (0=none, 1–4=severity levels). Note: original dataset spelling preserved. | ✅ Yes |
| `Scholarship` | binary | 0/1 | Patient is enrolled in Bolsa Família welfare programme | ✅ Yes |
| `chronic_count` | integer | 0–3 | Sum of Hipertension + Diabetes + Alcoholism (comorbidity index) | ✅ Yes |

**Insight:** Chronic conditions individually have weak predictive power; `chronic_count` as an aggregate is more informative.

---

## 📈 Patient History Features (Leakage-Safe via Chronological Accumulation)

These features capture the patient's historical behaviour **strictly before** the current appointment. Computed by sorting all appointments by `ScheduledDay` and using an exclusive cumulative shift.

| Feature | Type | Range | Description | Leakage-safe? |
|---------|------|-------|-------------|--------------|
| `prev_count` | integer | ≥0 | Number of previous appointments for this patient | ✅ Yes (exclusive shift) |
| `prev_noshow_count` | integer | ≥0 | Number of previous no-shows | ✅ Yes |
| `prev_show_count` | integer | ≥0 | Number of previous attended appointments | ✅ Yes |
| `prev_noshow_rate` | float | 0–1 | Historical no-show rate: `prev_noshow_count / prev_count` (0.0 for new patients) | ✅ Yes |
| `noshow_ewma` | float | 0–1 | Exponentially weighted moving average of past no-show outcomes (α=0.3), decaying towards 0 for new patients | ✅ Yes |
| `days_since_last` | float | ≥0 | Days elapsed since the patient's most recent appointment (0 for new patients) | ✅ Yes |
| `is_new_patient` | binary | 0/1 | 1 if the patient has no prior appointment history | ✅ Yes |

**Cold-start handling:** New patients (`prev_count=0`) receive `prev_noshow_rate=0.0`, `noshow_ewma=0.0`, and `is_new_patient=1`. Division-by-zero is prevented via `np.divide` with `out` parameter.

---

## 🏢 Neighbourhood Feature

| Feature | Type | Cardinality | Description | Leakage-safe? |
|---------|------|-------------|-------------|--------------|
| `neighbourhood_encoded` | integer | ~80 | Label-encoded neighbourhood code from the original `Neighbourhood` column. Encodes geographic/socioeconomic context. | ✅ Yes |

**Note:** This is a rough encoding; a more sophisticated approach would use target-encoding or geographic embeddings with cross-validation to prevent leakage.

---

## ❌ Features Explicitly Excluded

| Feature | Reason for Exclusion |
|---------|---------------------|
| `SMS_received` | Sent after scheduling; unavailable at prediction time. Including it would constitute data leakage. Present in raw data but excluded from ML features by default. Can be enabled with `include_sms=True` for retrospective analysis only. |
| `AppointmentID` | Unique identifier; no predictive signal |
| `PatientId` | Identifier; replaced by aggregated history features |
| `No-show` | Target variable (the label to predict) |
| `ScheduledDay` | Raw timestamp; replaced by derived features (scheduling_weekday, scheduling_hour, waiting_days) |
| `AppointmentDate` | Raw date; replaced by derived features (appointment_weekday, appointment_month) |

---

## 🔢 Feature Engineering Pipeline

```
Raw CSV
  → Preprocessing (validate, sort by ScheduledDay, chronological split)
    → Feature Engineering
        → Temporal features (waiting_days, weekday, hour, etc.)
        → Demographics (age_scaled, gender_encoded)
        → Medical flags (Hipertension, Diabetes, etc., chronic_count)
        → Patient history (prev_count, prev_noshow_rate, noshow_ewma, days_since_last)
        → Neighbourhood (neighbourhood_encoded)
    → 25 features total
  → LightGBM classifier
    → Isotonic calibration
      → Cost-sensitive threshold (0.15)
        → Prediction (0 = show, 1 = no-show)
```

---

## 📊 Feature Importance (Permutation, from Quick Training)

Top features by permutation importance (approximate order):

1. `waiting_days` — strongest predictor; long waits → higher no-show
2. `prev_noshow_rate` — historical pattern is highly predictive
3. `noshow_ewma` — recency-weighted history
4. `scheduling_hour` — appointments scheduled late in day have different patterns
5. `age_scaled` — complex non-linear relationship
6. `appointment_weekday` — Monday and Friday effects observed
7. `neighbourhood_encoded` — socioeconomic context
8. `prev_count` — experienced patients more reliable
9. `days_since_last` — recent appointment → more engaged patient
10. `is_same_day` — same-day appointments rarely missed

---

## 📐 Ablation Study Summary (Feature Groups A–H)

| Experiment | Features Included | Val PR-AUC |
|-----------|------------------|-----------|
| A — Baseline demographics only | age, gender | Lower |
| B — + Medical conditions | + 5 medical flags | Marginal gain |
| C — + Temporal basics | + waiting_days, weekday, month | Significant gain |
| D — + Scheduling features | + hour, is_same_day, is_weekend | Additional gain |
| E — + Patient history | + prev_count, prev_noshow_rate, etc. | Major gain |
| F — + EWMA | + noshow_ewma | Further gain |
| G — + Neighbourhood | + neighbourhood_encoded | Minor gain |
| H — Full feature set | All 25 features | Best (0.4452) |

> Exact PR-AUC values per experiment are in `reports/metrics/ablation.csv`

---

## 🔧 Technical Implementation

- **File:** `ml/feature_engineering.py`
- **Entry function:** `build_features(df, include_sms=False, include_history=True)`
- **Output:** pandas DataFrame with 25 columns (or 26 with SMS)
- **NaN handling:** All features are guaranteed non-NaN via `.fillna(0)` on history features
- **Data type:** All features are numeric (int or float); categorical neighbourhood is label-encoded
- **Framework:** pandas 3.1.1 + numpy 2.x
