# 📋 DEVELOPMENT PLAN — SlotWise

> Akshay Kountesh Tolem · APPOINTMENT_NOSHOW_PREDICTION (CARE Methodology)

---

## ✅ COMPLETED

### Phase 1 — Data & ML Pipeline

- [x] Download and validate `KaggleV2-May-2016.csv` (110,521 rows, noshow_rate=20.2%, fingerprint=23caf657c698)
- [x] `ml/preprocessing.py` — data loading, type validation, chronological splitting (train/val/cal/test), fingerprinting, quality reporting
- [x] `ml/feature_engineering.py` — 25+ leakage-safe features (waiting_days, appointment_weekday, scheduling_hour, patient history via EWMA, cold-start handling, chronic_count, gender_encoded, etc.)
- [x] `ml/train.py` — 14-model comparison with stratified CV, ensemble (Voting+Stacking), isotonic calibration, cost-sensitive threshold (fn_cost=5, fp_cost=1), ablation study (8 experiments A–H), fairness analysis, permutation importance, artifact saving
- [x] `ml/predict.py` — single + batch prediction using saved artifacts
- [x] `ml/explainability.py` — SHAP with permutation sensitivity fallback
- [x] Training completed in quick mode: LightGBM best (val PR-AUC=0.4452)
- [x] All artifacts saved: `models/artifacts/care_model.joblib` (192 KB)
- [x] All reports generated: `reports/metrics/*.json`, `*.csv`

### Phase 2 — FastAPI Backend

- [x] `backend/main.py` — full app with lifespan, CORS
- [x] `backend/app/core/config.py` — Settings (Pydantic v2)
- [x] `backend/app/core/model_cache.py` — lazy artifact loading
- [x] `backend/app/api/health.py` — `/api/health`
- [x] `backend/app/api/dashboard.py` — `/api/dashboard`
- [x] `backend/app/api/dataset.py` — `/api/dataset/summary`
- [x] `backend/app/api/models.py` — `/api/models/list`, `/api/models/final-metrics`
- [x] `backend/app/api/predict.py` — `/api/predict/single`, `/api/predict/batch`, `/api/predict/batch/template`
- [x] `backend/app/api/explainability.py` — `/api/explainability/feature-importance`, `/api/explainability/shap`
- [x] `backend/app/api/fairness.py` — `/api/fairness/subgroups`
- [x] `backend/app/api/interventions.py` — `/api/interventions/plan`
- [x] `backend/app/api/simulator.py` — `/api/simulator/run`
- [x] `backend/app/api/monitoring.py` — `/api/monitoring/status`
- [x] `backend/app/api/appointments.py` — `/api/appointments` (SQLite CRUD)

### Phase 3 — React Frontend

- [x] Vite + React 18 + TypeScript project scaffolded
- [x] 79 npm packages installed (react-router-dom, @tanstack/react-query, recharts, framer-motion, lucide-react, @fontsource-variable/inter)
- [x] Design token system (`src/styles/tokens.css`) — glassmorphism, sky blue palette
- [x] Custom cursor CSS (`src/styles/cursor.css`)
- [x] AppLayout + Sidebar + TopBar components
- [x] 18 page components (see README for full list)
- [x] All pages routed in `App.tsx`
- [x] API service layer (`src/services/api.ts`)
- [x] Frontend TypeScript build: **✅ 0 errors, 2839 modules**

### Phase 4 — Testing

- [x] `tests/test_preprocessing.py` — 8 tests (dataset loads, target binary, no negative ages, no retrograde dates, gender values, chronological split, quality report, split no overlap)
- [x] `tests/test_features.py` — 9 tests (shape, waiting days, gender encoded, no leakage, history accumulates, feature schema, no NaN, SMS excluded/included)
- [x] `tests/test_api.py` — 13 tests (health, dashboard, dataset, models, fairness, monitoring, appointments, simulator, predict, batch; updated with JWT auth)
- [x] `tests/test_rbac.py` — 167 parameterised RBAC matrix, auth failure (401/expired/tampered/inactive), rate limit (429), row-level privacy, and audit log tests
- [x] `frontend/src/__tests__/rbac.test.tsx` — 6 Vitest tests (protected route redirect, AccessDenied, role-based sidebar filtering, header logout, 401/403 global handling)
- [x] `frontend/src/__tests__/login.test.tsx` — 9 Vitest tests (empty field validation, loading/disabled submit, intended-route redirect, 401/429 generic errors, password toggle aria-label/type, demo chips username-only + hidden flag, authenticated `/login` redirect, Keep me signed in storage split)
- [x] `frontend/src/__tests__/cursor.test.tsx` — 2 Vitest tests (animated cursor mode transitions and reduced-motion opt-out)
- [x] `frontend/src/__tests__/kpi_contrast.test.tsx` — 2 Vitest regression tests (WCAG AA contrast verification for KPI tokens in light & dark themes, no `::after` fade overlay, per-role KPI & section card visibility across all 6 roles)
- [x] `tests/test_seed_and_auth.py` — 6 tests (bcrypt hash/verify roundtrip, `.env` quote/whitespace stripping, fail-loud on missing env/DB/table, idempotent seeding + `--reset-passwords`, all 6 seeded role logins + `/api/auth/me`, 401/429 handling, and admin rate-limit reset)
- [x] `tests/test_dashboard_roles.py` — 11 tests (strict server-side role-filtered `GET /api/dashboard` keys, Analyst/Viewer aggregate-only guarantee, Front Desk stripped fields, Clinician selected-date SHAP/risk tiers, 401/403 ablation & dataset gates)
- [x] `tests/test_core.py` + `tests/test_core_legacy.py` — legacy compatibility tests
- [x] **Final result: 237 pytest passed, 1 skipped; 25 Vitest passed**

### Phase 4B — Role-Based Access Control (RBAC), Role Dashboards & SlotWise Rebrand

- [x] Centralized branding (`frontend/src/config/brand.ts`, `backend/app/core/config.py` `APP_NAME=SlotWise`, custom SVG favicon & browser title)
- [x] Redesigned split frosted-glass `Login.tsx` + `Login.module.css` (light/dark tokens, reduced-motion Framer Motion entrance, Keep me signed in JWT TTL + storage, env-gated demo quick-login via `VITE_SHOW_DEMO_ACCOUNTS` + `ENABLE_DEMO_QUICK_LOGIN`, mobile `<=760px` collapse, WCAG AA accessible controls)
- [x] Role-specific dashboards (`backend/app/services/dashboard_service.py` + `frontend/src/config/dashboardConfig.ts` + `DashboardWidgets.tsx`) with server-enforced widget filtering, dataset date selector (`2016-04-29` to `2016-06-08`), real test-set risk distribution (`test_predictions.csv`), real SHAP top-driver aggregation, single-row KPI grids (`3`/`4`/`6` cols), `--metric-*` dark/light WCAG AA table contrast tokens, and idle/unmount guard on `CustomCursor.tsx`
- [x] Unified permission map (`backend/app/auth/permissions.py` + `frontend/src/config/permissions.ts`): renamed Documentation to Help, moved About Developer to app footer, removed Dataset Intelligence from Clinician/Coordinator, removed Model Limitations from Front Desk, removed Optimization & Ablation from Viewer (`models:ablation`)
- [x] Return-to-intended-route redirect (`RequireAuth`, `LoginRoute`, `ProtectedRoute`)
- [x] `backend/app/auth/database.py` — root-anchored SQLite `users` and `audit_log` tables (`data/auth.db`, gitignored) + startup 0-user warning & schema checks
- [x] `backend/app/auth/security.py` — `bcrypt` password hashing via `passlib`, HS256 JWT tokens via `PyJWT`, in-memory login rate limiter + admin reset endpoint (`POST /api/auth/rate-limits/reset`), `remember_me` expiry
- [x] `backend/app/auth/dependencies.py` — `get_current_user` and `require_permission(...)` applied to all routes except `/api/health` and `/api/auth/login`
- [x] `backend/app/api/auth.py`, `admin_signups.py` & `audit_log.py` — `/api/auth/login`, `/api/auth/demo-login`, public `/api/auth/signup` (pending approval, `10+` char password policy, anti-enumeration, honeypot, IP+email rate limits), admin `users:approve` workflow (`/api/admin/signups`, approve/reject, suspend/reactivate), `/api/auth/me`, `/api/auth/users`, `/api/audit`
- [x] Idempotent SQLite user lifecycle migration (`full_name`, `email`, `status` [`pending`|`active`|`rejected`|`suspended`], `requested_role`, `rejection_reason`, `approved_by`, `approved_at`) + React `/signup` page (`Signup.tsx`) and Admin `"Pending requests"` tab (`UserManagement.tsx`)
- [x] Row-level & field-level protections (`Analyst`/`Viewer` aggregate-only, `Front Desk` stripped appointment fields & hidden SHAP)
- [x] `scripts/seed_demo_users.py` (+ `scripts/seed_users.py` compat wrapper) — idempotent demo user seeder (`--reset-passwords`, `--generate-passwords`, `--strict-db`) reading stripped `.env` vars with fail-loud validation
- [x] Visual & DOM contrast verification via headless Chrome Playwright across all 6 roles at `1440x900` and `390x800` in light & dark mode (`docs/screenshots/dashboards/`, `min_contrast >= 4.69:1` light, `>= 6.93:1` dark)
- [x] `docs/RBAC.md` & `docs/PRESENTATION_RBAC_SLIDE.md`

### Phase 5 — Configuration & CI

- [x] `requirements.txt`, `requirements-ml.txt`, `requirements-api.txt`, `requirements-dev.txt`
- [x] `.env.example`
- [x] `.gitignore` (CSV excluded)
- [x] `.github/workflows/ci.yml` — Python lint + test on push
- [x] `conftest.py` — sys.path setup
- [x] `scripts/start_backend.py`
- [x] `scripts/quickstart.bat`

### Phase 6 — Code Quality

- [x] Fixed `AdaBoostClassifier` `algorithm` param (removed in sklearn 1.9)
- [x] Fixed pandas `dt.dayofweek` → `dt.day_of_week` (feature_engineering.py + core.py)
- [x] Fixed all 13 TypeScript errors (unused imports, Tooltip formatter types, Bar cell prop)
- [x] Zero fabricated metrics — all numbers from actual trained model

### Phase 7 — Documentation

- [x] `README.md` — comprehensive with real metrics, architecture diagram, API table
- [x] `DEVELOPMENT_PLAN.md` — this file
- [x] `FEATURE_DICTIONARY.md` — all 25+ features documented
- [x] `VIVA_QUESTIONS.md` — 50+ Q&A
- [x] `FINAL_EVALUATION_REPORT.md` — real results summary

---

## ⚠️ KNOWN ISSUES / LIMITATIONS

| Item | Status | Notes |
|------|--------|-------|
| Training mode was `--quick` | Minor | Trains on all `110,521` cleaned rows with reduced estimators (`100` vs. `300–500` in full mode, `MLP max_iter=200` vs. `500`, without Optuna). Full training (`python -m ml.train --csv data/...`) can further refine hyperparameters. |
| Stacking ensemble recall = 7.1% | Expected | At default threshold=0.5, Stacking is conservative. With threshold=0.15 (cost-sensitive), other metrics improve. |
| `httpx` deprecation warning | Minor | FastAPI TestClient recommends `httpx2`. Not blocking. |
| PDF report generation | Not done | ReportLab installed; endpoint could be added. |
| Vitest frontend tests | Done | 35 RBAC, Login, Signup/Approval, Google Sign-In, Cursor, and KPI Contrast/Role UI tests passing via `npm test`. |
| Playwright E2E tests | Not done | Browser verification performed interactively instead of Playwright CI suite. |
| `PredictionUncertainty.tsx` | Minimal | Routes to NotImplemented page. |
| Auth architecture | Demo-grade | SQLite + localStorage JWT + in-memory rate limiter; not production enterprise IAM. |
| Legacy `app.py` (Streamlit) | Unauthenticated | Retained strictly as unauthenticated local prototype, not for production. |

---

## 🚫 BLOCKED / OUT OF SCOPE

- Full-training mode results (requires ~10 minutes; quick mode demonstrates all pipeline stages correctly)
- Real-time SMS integration (domain simulation only)
- Production database (SQLite demo store used)
- Docker containerisation (not in scope for evaluation)
- Deployment to cloud (not requested)

---

## 🔮 FUTURE WORK (Post-Evaluation)

- [ ] Run full training mode and update `FINAL_EVALUATION_REPORT.md` with stronger metrics
- [ ] Add Optuna hyperparameter tuning (framework present, disabled in quick mode)
- [ ] Add Vitest tests for React components
- [ ] Add Playwright E2E tests
- [ ] Add PDF report export endpoint
- [ ] Add data drift detection using PSI/KS statistics
- [ ] Add model retraining API endpoint
- [ ] Dockerise backend + frontend
- [x] Prepare cloud deployment architecture: Vercel SPA (`frontend/vercel.json`, `VITE_API_BASE_URL`, cold-start retry), Render FastAPI (`render.yaml`, Gunicorn + UvicornWorker), and Managed PostgreSQL via SQLAlchemy Core + Alembic migrations (replacing ephemeral SQLite in production; why Vercel Python Functions are unsuitable at ~805 MB total dependencies vs 500 MB limit)
- [ ] Deploy live to Vercel + Render + Postgres and verify live URLs
- [ ] Add real-time appointment feed via WebSocket
