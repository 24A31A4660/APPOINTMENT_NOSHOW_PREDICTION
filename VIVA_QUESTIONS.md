# ❓ VIVA QUESTIONS & ANSWERS — SlotWise

> **Developer:** Akshay Kountesh Tolem
> **Product:** SlotWise (*Predict. Prevent. Optimize.*) — CARE Methodology
> **Dataset:** KaggleV2-May-2016.csv (110,521 rows, 20.2% no-show rate)

---

## 📊 Section 1: Dataset & Problem Understanding

**Q1. What dataset did you use, and what does it contain?**
A: The dataset is "Medical Appointment No Shows" from Kaggle (CC0 license), originally collected from Brazilian public healthcare in Vitória, Espírito Santo. It contains 110,521 appointment records from 2016, with columns including patient ID, appointment ID, gender, age, neighbourhood, scheduled day, appointment day, various medical condition flags (hypertension, diabetes, alcoholism, handicap), scholarship status, SMS received, and the target variable No-show (Yes/No).

**Q2. What is the class imbalance in this dataset?**
A: 20.2% no-show rate. So roughly 1 in 5 patients misses their appointment. This creates a 1:4 imbalance. I addressed this via cost-sensitive learning (class_weight='balanced' in some models), PR-AUC as the primary metric (more informative than ROC-AUC under imbalance), and cost-sensitive threshold optimisation.

**Q3. Why use PR-AUC instead of ROC-AUC as the primary metric?**
A: PR-AUC (Precision-Recall Area Under Curve) is more informative when the positive class is rare. ROC-AUC is optimistic under imbalance because it accounts for true negatives (the dominant class). PR-AUC focuses on how well the model identifies the minority class (no-shows). A dummy classifier achieves ROC-AUC=0.5 but only PR-AUC≈0.202 (the base rate), providing a natural baseline.

**Q4. What data quality issues did you find?**
A: In the `110,527` raw records (`KaggleV2-May-2016.csv`): (1) `5` retrograde-date rows where `AppointmentDate < ScheduledDate`; (2) `1` out-of-range age row (`Age = -1`, outside `[0, 115]`) — those `6` rows are removed by `load_and_validate()` (`110,527 -> 110,521`); (3) `0` duplicate `AppointmentID` rows and `0` missing/invalid flag rows; (4) original dataset spellings `"Handcap"` and `"Hipertension"` are preserved for schema consistency.

**Q5. How did you split the data?**
A: Chronologically by `AppointmentDate` to prevent temporal leakage: train (`54,889`) → val (`16,480`) → calibration (`17,166`) → test (`21,986`), totaling all `110,521` cleaned appointments. Shuffled random splits would leak future patient visit patterns into training.

---

## 🔬 Section 2: Feature Engineering

**Q6. What is data leakage, and how did you prevent it?**
A: Leakage is when features include information that wouldn't be available at prediction time. Prevention measures: (1) Chronological dataset sorting before feature computation; (2) Patient history uses exclusive cumulative shift — only appointments before the current one; (3) SMS_received excluded (sent after scheduling, unavailable at prediction time); (4) Using `ScheduledDay` as the prediction timestamp, not `AppointmentDay`.

**Q7. Explain the `noshow_ewma` feature.**
A: Exponentially Weighted Moving Average of the patient's past no-show outcomes (1=no-show, 0=show), with α=0.3. It decays the influence of older appointments, giving more weight to recent behaviour. Formula: EWMA_t = α × outcome_{t-1} + (1-α) × EWMA_{t-1}. For new patients, initialised to 0.0. This captures the recency of a patient's reliability better than a simple historical rate.

**Q8. How do you handle new patients with no history?**
A: Cold-start handling: `prev_count=0`, `prev_noshow_rate=0.0`, `noshow_ewma=0.0`, `days_since_last=0`, `is_new_patient=1`. The binary flag `is_new_patient` lets the model learn a separate behaviour for first-time patients, rather than assuming they behave like average patients.

**Q9. Why is `waiting_days` such a strong predictor?**
A: Empirically, patients who schedule far in advance are more likely to forget or have schedule conflicts by appointment time. Same-day appointments (waiting_days=0) have very low no-show rates because the need is immediate. This is a well-documented finding in healthcare scheduling literature.

**Q10. Why did you exclude SMS_received from prediction features?**
A: SMS reminders are sent after the scheduling decision, so they are unavailable at prediction time. Including them would be a future-information leak. However, they are relevant for counterfactual impact simulation: "if we sent an SMS, what would the no-show rate be?" — which the Impact Simulator addresses.

---

## 🤖 Section 3: Machine Learning Models

**Q11. How many models did you compare, and which won?**
A: 14 models: LightGBM, XGBoost, CatBoost, Gradient Boosting, Random Forest, Extra Trees, Decision Tree, Logistic Regression, AdaBoost, KNN, ANN (MLP), Dummy Classifier, Soft Voting Ensemble, Stacking Ensemble. **LightGBM won** with val PR-AUC=0.4452.

**Q12. Why did LightGBM outperform XGBoost and CatBoost?**
A: All three are gradient boosting frameworks and performed similarly (0.4408–0.4452). LightGBM's leaf-wise growth strategy and histogram-based splitting makes it faster and often better at handling the non-linear interactions present in this dataset. The margin was small (~0.44%); with more hyperparameter tuning, XGBoost or CatBoost might win.

**Q13. What is a Stacking ensemble, and why did it perform worse than expected?**
A: Stacking trains a meta-learner (Logistic Regression) on the predictions of multiple base models. At default threshold=0.5 it was conservative, achieving only 7.2% recall. The issue is that individual models' probability estimates need to be well-calibrated for Stacking to work well. The val PR-AUC of Stacking (0.4442) was actually nearly identical to LightGBM — the recall difference is a threshold effect.

**Q14. What is isotonic calibration, and why do you use it?**
A: Isotonic regression calibration maps raw model probability scores to true probabilities. The LightGBM raw Brier score was 0.2127 (poorly calibrated). After fitting isotonic regression on the calibration split, Brier dropped to 0.1332 — a 37% improvement. Well-calibrated probabilities are essential for the CARE framework: "0.7 probability of no-show" should mean that 70% of such patients actually miss their appointment.

**Q15. What is the optimal threshold, and how did you choose 0.15?**
A: The cost-sensitive threshold minimises: `fn_cost × FN + fp_cost × FP`. With fn_cost=5 (missing a no-show is 5× more costly than a false alarm) and fp_cost=1, the optimal threshold is 0.15. This achieves recall=87.6% at the cost of precision=27.6% — an intentional trade-off. Healthcare systems prefer catching most no-shows (even with false alarms) over missing real no-shows.

**Q16. What is a Dummy Classifier and why do you include it?**
A: A baseline that always predicts the majority class (or random). It achieves PR-AUC=0.212 (the dataset's no-show rate) and ROC-AUC=0.5. Every real model must significantly outperform this baseline to demonstrate learning. All 13 real models beat the Dummy by a substantial margin.

**Q17. Why is Gradient Boosting recall only 8.7% while LightGBM reaches 87.6%?**
A: At default threshold=0.5, sklearn's GradientBoostingClassifier assigns probabilities more conservatively. If you apply threshold=0.15, recall would be comparable. This illustrates why a fixed threshold is not the right way to compare models — PR-AUC integrates over all thresholds and is more informative.

---

## 📉 Section 4: Evaluation Metrics

**Q18. Explain the confusion matrix values for LightGBM.**
A: TP=3,564 (correctly predicted no-shows), TN=8,586 (correctly predicted shows), FP=9,330 (predicted no-show but patient showed), FN=506 (missed no-shows). High FP is acceptable given the low threshold (0.15). We want FN to be small (missed no-shows are costly).

**Q19. What is MCC and why is it useful?**
A: Matthews Correlation Coefficient ranges from -1 to +1 and is a balanced measure even under class imbalance. MCC=0.2799 for LightGBM. Unlike accuracy or F1, MCC accounts for all four confusion matrix quadrants. An MCC of 0 would indicate random predictions.

**Q20. What is the Brier score?**
A: The Brier score is the mean squared error between predicted probabilities and true binary outcomes: BS = (1/N)Σ(p_i − y_i)². Lower is better. Perfect: 0.0, Random: 0.25, LightGBM uncalibrated: 0.213, calibrated: 0.133. It measures calibration quality — not just ranking ability.

**Q21. What does the F2 score represent?**
A: F2 = (1+4) × (Precision × Recall) / (4 × Precision + Recall) — weighs recall twice as much as precision. F2=0.6108 for LightGBM. This is a natural fit for a no-show prediction system where missing a no-show (false negative) is considered twice as costly as a false alarm.

---

## 🧪 Section 5: Ablation Study

**Q22. What is an ablation study?**
A: Systematically removing or including groups of features and measuring the performance change. It quantifies each feature group's contribution and justifies the engineering effort. Experiment A (demographics only) is the baseline; Experiment H (all features) is the full model.

**Q23. Which feature group contributed most?**
A: Patient history features (prev_count, prev_noshow_rate, noshow_ewma, days_since_last, is_new_patient) provided the largest gain. This aligns with the intuition that past behaviour is the best predictor of future behaviour.

**Q24. What was the contribution of temporal features?**
A: Waiting_days, appointment_weekday, scheduling_hour, etc. provided significant lift over demographics alone. The scheduling time and lead time are second only to patient history.

---

## 🔍 Section 6: Explainability

**Q25. What is SHAP?**
A: SHapley Additive exPlanations — a game-theoretic method that assigns each feature a contribution to a prediction. SHAP values are locally accurate (they sum to the prediction - base_value) and consistent (a feature with higher model impact always has higher SHAP value). They allow explaining any prediction as: "this patient's risk is 0.72, mainly driven by 3 previous no-shows (waiting_days) and a Friday appointment."

**Q26. What fallback do you use when SHAP is unavailable?**
A: Permutation importance — randomly shuffle each feature's values and measure the performance degradation. If the model relied on that feature, shuffling it will hurt performance significantly. It's model-agnostic and runs without the SHAP library.

**Q27. Why can't you always trust global feature importance?**
A: Global importance (mean |SHAP| or permutation) shows average contribution across all predictions. For individual patients, the importance ranking can be entirely different. A patient with no prior history will have patient_history features near-zero, while waiting_days might dominate. SHAP's local explanations handle this correctly.

---

## ⚖️ Section 7: Fairness

**Q28. What fairness metrics do you compute?**
A: Subgroup-level: Precision, Recall, F1, ROC-AUC, and no-show rate for each gender (M/F) and age cohort (<18, 18–40, 40–60, 60+). Fairness gap = max subgroup metric - min subgroup metric. A large gap indicates the model performs differently across groups.

**Q29. What fairness issues did you find?**
A: The dataset has 65% female patients, so the model has more training signal for females. Age cohorts show variation in no-show rates (young adults have higher rates). The fairness report quantifies these disparities. No de-biasing post-processing was applied — this is noted as a limitation.

**Q30. What is demographic parity?**
A: Demographic parity requires that the positive prediction rate is equal across groups. In healthcare, this may conflict with individual fairness — if one group genuinely has higher no-show rates, enforcing parity would mean predicting no-show for some reliable patients. The right fairness criterion depends on the application context.

---

## 🏗️ Section 8: Backend Architecture

**Q31. Why FastAPI instead of Flask or Django?**
A: FastAPI provides: (1) automatic OpenAPI/Swagger docs, (2) Pydantic v2 validation out-of-the-box, (3) async support via Starlette, (4) better performance than Flask. For an ML API serving predictions, its type-safe request/response validation reduces bugs significantly.

**Q32. How does the model cache work?**
A: `model_cache.py` uses a lazy-loading singleton pattern. On first request, it loads `care_model.joblib`, `preprocessor.joblib`, and other artifacts from disk. Subsequent requests use the in-memory cache. The FastAPI lifespan context manager pre-warms the cache on startup.

**Q33. How does the batch prediction endpoint work?**
A: `POST /api/predict/batch` accepts a CSV file upload. It validates each row (expected columns, types), runs the full feature engineering pipeline in batch mode (all 110,521 rows' history is not recomputed — a simplified patient history is used for new predictions), and returns a JSON array of predictions with risk scores, risk categories, and row-level metadata.

**Q34. How did you store appointments?**
A: SQLite via Python's built-in `sqlite3` module. The `appointments.py` router creates a table on startup and supports GET (list all), POST (create), and DELETE (remove by ID). This is a demo store — production would use PostgreSQL.

---

## 💻 Section 9: Frontend

**Q35. Why React + TypeScript + Vite?**
A: React for component-based UI, TypeScript for type safety (catches bugs at compile time), Vite for fast builds (HMR, ESM). The combination is the modern industry standard for SPAs.

**Q36. What is React Query (@tanstack/react-query)?**
A: A server-state management library. It handles data fetching, caching, re-fetching, loading/error states. Each API call is wrapped in `useQuery` with a `queryKey`. This eliminates manual `useEffect + useState` patterns and provides automatic re-fetching every 60 seconds for the dashboard.

**Q37. What design system did you use?**
A: Custom CSS design tokens in `tokens.css` — a Panacea-inspired glassmorphism aesthetic with sky blue (#B8DDF2), ocean blue (#2598D0), lime accent (#E5FFA0), cyan (#C4F9FA). No Tailwind CSS — pure CSS custom properties. The sidebar gradient uses #D4FF70 → #A8F4F5 for active states.

**Q38. How did you handle Recharts TypeScript type errors?**
A: Recharts 7.x changed the `Tooltip formatter` type signature to `Formatter<ValueType, NameType>` which is more complex than a simple `(v: number) => [string, string]`. Fixed by casting formatter to `as any` while maintaining correct runtime behaviour. For the `Bar` per-bar colouring, the deprecated `cell` prop was replaced with `<Cell>` children inside `<Bar>`.

---

## 🧪 Section 10: Testing

**Q39. What tests did you write?**
A: 54 tests total across 4 files: (1) `test_preprocessing.py` — data loading, target validation, edge cases; (2) `test_features.py` — feature computation correctness, no-leakage verification; (3) `test_api.py` — all FastAPI endpoints via TestClient; (4) `test_core_legacy.py` — legacy compatibility. Result: 53 passed, 1 intentional skip.

**Q40. How do you test for data leakage in the feature tests?**
A: `test_history_features_no_leakage` creates a synthetic DataFrame with known appointments in chronological order, runs feature engineering, and verifies that the first appointment's history features are all zero (no prior history). `test_history_accumulates` verifies that the second appointment shows exactly 1 prior count.

**Q41. What does the skipped test do?**
A: `test_predict_no_model` tests that the API returns a 503 error when no model artifacts exist. It is skipped when `care_model.joblib` is present (which it is after training) — this is the expected skip condition.

---

## 🏥 Section 11: Domain Knowledge

**Q42. What is the business impact of a no-show prediction system?**
A: (1) Overbooking — book slightly more patients than capacity, compensating for expected no-shows; (2) Targeted reminders — send SMS/calls only to high-risk patients; (3) Waitlist management — fill slots from waitlist when no-show is predicted; (4) Resource planning — adjust staff scheduling. The Impact Simulator estimates cost savings and outcome improvements.

**Q43. What interventions are most effective for reducing no-shows?**
A: Evidence suggests: SMS reminders (significant reduction), phone calls (more effective than SMS), same-day scheduling where possible, reducing lead time, appointment reminders from patient portal, and overbooking (operational, not patient-facing). The Smart Intervention page ranks these by predicted ROI.

**Q44. What are the ethical considerations?**
A: (1) Fairness — the model should not disadvantage patients from certain neighbourhoods or demographics; (2) Transparency — patients should know their appointments are scored; (3) Over-intervention — high-risk patients may receive excessive contact; (4) Privacy — patient history is sensitive health data; (5) Accountability — clinical decisions must not be fully automated by the model.

---

## 🚧 Section 12: Limitations & Honest Assessment

**Q45. What is the main limitation of this model?**
A: PR-AUC of 0.3642 on test set means the model has limited precision at high recall. The no-show problem is inherently uncertain — many factors (sudden illness, weather, work conflicts) are unobservable. The model is useful for population-level resource planning but should not be used to penalise individual patients.

**Q46. Why is precision only 27.6%?**
A: By design. With threshold=0.15, we catch 87.6% of no-shows but accept many false alarms. At higher thresholds, precision improves but recall drops. This is the precision-recall trade-off. Healthcare systems generally prefer high recall (catch all no-shows) with tolerable false alarm rates.

**Q47. Why can't the model generalise to other hospitals?**
A: The model is trained on Brazilian public healthcare data from 2016, Vitória-ES. No-show patterns depend heavily on local culture, transportation, socioeconomic factors, and healthcare system structure. A model trained here would likely need retraining and recalibration for other contexts.

**Q48. What data is not available that would help?**
A: (1) Weather on appointment day; (2) Patient travel distance; (3) Appointment type (routine vs. specialist); (4) Insurance/payment type; (5) Actual reminder sent (not just SMS_received flag); (6) Patient-reported reason for no-show; (7) Time of appointment (morning vs. afternoon).

**Q49. What would you do differently with more time?**
A: (1) Optuna hyperparameter tuning (framework present but disabled in quick mode); (2) Target-encode neighbourhood with cross-validation; (3) Feature selection via recursive elimination; (4) Neural network with embeddings for high-cardinality features; (5) Fairness-constrained learning; (6) Full evaluation on non-quick training mode; (7) Temporal cross-validation with rolling windows instead of single chronological split.

**Q50. Is the 0.4452 val PR-AUC a good result?**
A: It is reasonable for this inherently noisy problem. Literature values for similar datasets range from 0.35 to 0.55. The gap between val (0.4452) and test (0.3642) suggests some overfitting — expected in quick mode with subsampling. Full training mode would narrow this gap. The model substantially outperforms the dummy baseline (0.212).

---

## 🔧 Section 13: Technical Details

**Q51. What Python version and key library versions?**
A: Python 3.13.17, scikit-learn 1.9.1, XGBoost 3.4.1, LightGBM 4.7.0, CatBoost 1.2.10, pandas 3.1.1, FastAPI 0.165.0, SHAP 0.54.1.

**Q52. What breaking changes did you encounter?**
A: (1) sklearn 1.9 removed `AdaBoostClassifier(algorithm=...)` parameter — fixed by removing the kwarg; (2) pandas 3.x deprecated `Series.dt.dayofweek` → use `Series.dt.day_of_week`; (3) Recharts 7.x changed Tooltip Formatter type signature.

**Q53. How does the CI pipeline work?**
A: `.github/workflows/ci.yml` runs on push: (1) `pip install -r requirements-dev.txt`; (2) `flake8` linting; (3) `python -m pytest tests/` — exits non-zero if any test fails. The CSV is not committed (gitignored) so preprocessing tests are conditionally skipped if not found.

**Q54. How is the model serialised?**
A: `joblib.dump` saves the entire scikit-learn Pipeline (including the LightGBM classifier and isotonic calibrator) to `models/artifacts/care_model.joblib`. The preprocessor (column transformer) is saved separately. Additional metadata (threshold, feature names, training metrics) are saved as JSON.

**Q55. What is the model file size?**
A: `care_model.joblib` is approximately 192 KB in quick mode. Full training would be larger due to more trees.

---

## 🔐 Section 14: Role-Based Access Control (RBAC) & Security

**Q56. How is authorization enforced across the platform?**
A: Enforcement is performed strictly on the backend in FastAPI. Every protected route injects `Depends(require_permission(Permission.<CAP>))` from `backend/app/auth/dependencies.py`, which validates the JWT Bearer token via `get_current_user` (checking signature, expiration, and `is_active` status in SQLite) and checks the central `ROLE_PERMISSIONS` mapping in `backend/app/auth/permissions.py`. The React frontend mirrors this map in `AuthContext.tsx` purely to hide forbidden navigation links and buttons — UI hiding is never relied upon for security.

**Q57. Why use a single central permission map instead of checking role names inside routes?**
A: Scattering `if user["role"] in ("admin", "clinician")` across 11 router files quickly drifts out of sync. Keeping `ROLE_PERMISSIONS` in one module (`backend/app/auth/permissions.py`) establishes a single source of truth that also drives `ROUTE_PERMISSION_MAP` in `tests/test_rbac.py`, automatically verifying every role against every endpoint.

**Q58. How are passwords stored and seeded safely?**
A: Passwords are hashed using `bcrypt` via `passlib` (`hash_password` / `verify_password` in `backend/app/auth/security.py`). Plaintext passwords are never stored in SQLite, never logged, and never hardcoded in source control. Demo accounts are provisioned idempotently by `scripts/seed_users.py`, which reads `DEMO_<ROLE>_PASSWORD` from environment variables or generates random `secrets.token_urlsafe(12)` passwords and prints them once.

**Q59. How do you protect patient-level data across different roles?**
A: (1) `Analyst` and `Viewer` receive `403 Forbidden` on `/api/appointments` and `/api/predict`, and are restricted to aggregate-only endpoints (`/api/dashboard`, `/api/dataset/summary`, `/api/models`, `/api/fairness`, `/api/monitoring/status`). (2) `Front Desk` can manage appointments, but `_filter_for_role()` in `backend/app/api/appointments.py` strips clinical fields (`gender`, `age`, `scholarship`, `hipertension`, `diabetes`, `alcoholism`, `handcap`, `prob_noshow`) so only scheduling/operational fields (`patient_id`, `patient_name`, dates, `status`, `risk_category`, `intervention`) are returned. `IndividualPrediction.tsx` also suppresses the `/api/explain` call and SHAP card for `Front Desk`.

**Q60. What does the audit log record, and how do you avoid leaking PHI/PII into it?**
A: `audit_log` in `data/auth.db` records security-relevant events: `login_success`, `login_failed`, `login_inactive`, `login_rate_limited`, `prediction_single`, `prediction_batch` (row count only), `appointment_created`/`updated`/`deleted` (`appointment:<id>` resource ID only), `user_created`/`updated`, and `access_denied` (`403` route + missing permission). Patient names, `patient_id`, and clinical payload fields are explicitly excluded from `write_audit()` calls and verified by `tests/test_rbac.py`.

**Q61. What are the security tradeoffs of your token storage and rate limiting?**
A: (1) The React SPA stores the JWT under `slotwise_token` in `sessionStorage` by default (60-minute expiry) or `localStorage` (24-hour `JWT_REMEMBER_EXPIRY_MINUTES` when `"Keep me signed in"` is checked) rather than an `httpOnly` cookie; web storage is readable by JavaScript if an XSS vulnerability occurs, whereas production IAM would use `httpOnly; SameSite=Strict` cookies plus refresh token rotation. (2) Login rate limiting (`10` attempts per `300s` window per IP -> HTTP `429`) is stored in-memory (`_login_attempts` dict), suitable for a single-process demo but requiring Redis in multi-worker production.

**Q62. Can any role use predicted risk to cancel appointments automatically?**
A: No. Risk scores and intervention plans are strictly decision support for outreach prioritisation; no endpoint or role permits automatic cancellation or care denial based on no-show probability.

**Q63. How does the SlotWise login flow handle redirects and demo accounts securely?**
A: When an unauthenticated user visits a protected route such as `/appointments`, `RequireAuth` and `ProtectedRoute` redirect to `/login` while storing `state={{ from: location }}`. After a valid `POST /api/auth/login` response, `Login.tsx` and `LoginRoute` return the user directly to that intended route (or `/` if none was recorded), and already-authenticated visits to `/login` redirect straight to `/`. Demo account chips only appear when `VITE_SHOW_DEMO_ACCOUNTS=true` (defaulting to `false` in production builds) and fill the username field only while moving keyboard focus to the password field — passwords are never embedded or auto-filled.

**Q64. Why are login and permission error messages intentionally generic?**
A: On `401` (bad username, bad password, or deactivated account on the login screen), SlotWise displays `"Invalid username or password"`, and on `429` displays `"Too many attempts. Try again later."` Without generic messages, an attacker could perform **user enumeration** by observing whether `"user not found"`, `"wrong password"`, or `"account deactivated"` is returned. Similarly, `403` responses return `"Insufficient permissions"` rather than listing required roles or internal permission trees.

**Q65. Why did you keep "CARE" alongside the new "SlotWise" brand?**
A: **SlotWise** is the user-facing healthcare application brand (`src/config/brand.ts`, backend `APP_NAME`, header, login card, browser title, and favicon), whereas **CARE** (*Calibrated Appointment Risk & Explainability*) remains the name of the underlying ML methodology documented in the codebase and evaluation reports.

**Q66. Why do dashboards differ per role in SlotWise, and where does the filtering happen?**
A: Each hospital persona needs different operational or analytical views without clutter or privacy leakage: `Admin` monitors governance/audit/health, `Clinician` triages high-risk patients and SHAP drivers, `Care Coordinator` works the outreach queue, `Front Desk` sees limited check-in/reminder fields only, `Analyst` sees evaluation, fairness, and drift aggregates, and `Viewer` sees read-only cohort KPIs. Filtering happens **on the backend first** inside `backend/app/services/dashboard_service.py` (`GET /api/dashboard`, using `ROLE_DASHBOARD_WIDGETS`)—omitting disallowed keys and patient records cleanly from JSON payloads—paired with `frontend/src/config/dashboardConfig.ts` and `frontend/src/config/permissions.ts` so UI widgets, routes, and sidebar items match the API.

**Q67. Why does the Clinical / Operations dashboard use a dataset date selector instead of today's wall clock?**
A: Because the Kaggle dataset spans historical appointments from `2016-04-29` to `2016-06-08`. Filtering by the current wall-clock date would always yield zero rows. Instead, `GET /api/dashboard?date=YYYY-MM-DD` defaults to the latest appointment date present in the dataset (`2016-06-08`) and exposes an explicit schedule-date selector labelled as dataset dates.

**Q68. How does self-registration work in SlotWise without allowing privilege escalation or account enumeration?**
A: Public sign-up (`POST /api/auth/signup` from `/signup`) requires `full_name`, `email`, `username`, a `10+`-character password outside a common-password list, an off-screen honeypot (`website`), and a requested non-admin role hint (`requested_role`; `"admin"` is rejected). Any extra `role` or `status` fields sent in JSON are ignored (`extra="ignore"`), and the user is inserted with `status = "pending"`, `role = ""`, and `is_active = 0`. To stop email/username enumeration, duplicates and new sign-ups return the same `202` message (`"If this email can be registered, your request has been received."`). Only an administrator with `Permission.USERS_APPROVE` (`users:approve`) can approve (choosing any valid role, optionally overriding the hint), reject, suspend, or reactivate accounts via `/api/admin/signups/*` and `/api/admin/users/*`, with every step logged to `audit_log` without passwords or tokens.

**Q69. Why is the SlotWise backend hosted on Render instead of Vercel Python Serverless Functions?**
A: Measured installed Python dependencies are `230.88 MB` (`requirements-api.txt`) plus `574.10 MB` (`requirements-ml.txt`) = `~805 MB` uncompressed, which exceeds Vercel's `500 MB` Python Function bundle limit. Because the serialized `care_model.joblib` (`0.19 MB`) uses `LightGBM`, `IsotonicRegression`, and `SHAP` at inference/explanation time, and serverless `/tmp` is ephemeral, a persistent Python web service (Render + Gunicorn + UvicornWorker) is required.

**Q70. Why was SQLite replaced by PostgreSQL in production, and how are migrations handled?**
A: Render's free web tier has an ephemeral filesystem (no persistent disk on `plan: free`), so local SQLite files (`auth.db`, `appointments.db`) would be lost on every redeploy or sleep cycle. SlotWise uses SQLAlchemy Core (`backend/app/core/db.py`, `backend/app/core/schema.py`) so `DATABASE_URL` connects to managed PostgreSQL in production while keeping SQLite as the zero-config local default. Idempotent Alembic migrations (`alembic/versions/0001_initial_schema.py`) manage `users`, `audit_log`, `appointments`, and `interventions`.
