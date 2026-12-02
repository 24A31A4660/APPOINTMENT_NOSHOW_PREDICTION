# SlotWise — Appointment No-Show Prediction

> **Predict. Prevent. Optimize.**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?logo=vercel&logoColor=white)](https://appointment-noshow-prediction.vercel.app)
[![CI](https://github.com/24A31A4660/APPOINTMENT_NOSHOW_PREDICTION/actions/workflows/ci.yml/badge.svg)](https://github.com/24A31A4660/APPOINTMENT_NOSHOW_PREDICTION/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=111)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)

**Live App:** [https://appointment-noshow-prediction.vercel.app](https://appointment-noshow-prediction.vercel.app) · **API Health:** [https://appointment-noshow-prediction.vercel.app/api/health](https://appointment-noshow-prediction.vercel.app/api/health)

---

**Developed by Akshay Kountesh Tolem**  
Pragati Engineering College · Computer Science Engineering · [Akshaykountesh001@gmail.com](mailto:Akshaykountesh001@gmail.com)

---

## Overview

Missed medical appointments waste clinical capacity, delay patient care, and inflate operational costs. **SlotWise** addresses this problem by combining leakage-safe chronological feature engineering, calibrated gradient-boosted risk scoring (the **CARE** methodology), SHAP explainability, and backend-enforced role-based access control inside a FastAPI and React web platform. Evaluated on 110,521 cleaned Brazilian public healthcare records, the selected isotonic-calibrated LightGBM model improves Brier score from `0.2127` to `0.1332` and achieves `87.6%` no-show recall (`0.3642` test PR-AUC vs. `0.2119` dummy validation baseline) at a cost-sensitive threshold of `0.15`.

---

## Screenshots

### Authentication, Sign Up & Role-Specific Dashboards

| View | Preview | View | Preview |
|---|---|---|---|
| **Login (Light)** | ![Login Light](docs/screenshots/login_desktop_light.png) | **Login (Dark)** | ![Login Dark](docs/screenshots/login_desktop_dark.png) |
| **Self-Signup (`/signup`)** | ![Signup Page](docs/screenshots/signup_light_desktop.png) | **User Management & Approvals** | ![User Management](docs/screenshots/feature_users.png) |
| **Admin Dashboard (Light)** | ![Admin Dashboard Light](docs/screenshots/dashboards/admin.png) | **Admin Dashboard (Dark)** | ![Admin Dashboard Dark](docs/screenshots/dashboards/admin_dark.png) |
| **Clinician Dashboard** | ![Clinician Dashboard](docs/screenshots/dashboards/clinician.png) | **Care Coordinator Dashboard** | ![Care Coordinator Dashboard](docs/screenshots/dashboards/care_coordinator.png) |
| **Front Desk Dashboard** | ![Front Desk Dashboard](docs/screenshots/dashboards/front_desk.png) | **Analyst Dashboard** | ![Analyst Dashboard](docs/screenshots/dashboards/analyst.png) |
| **Viewer Dashboard** | ![Viewer Dashboard](docs/screenshots/dashboards/viewer.png) | **Pending Signup Approvals** | ![Pending Approvals](docs/screenshots/admin_pending_requests_light_desktop.png) |

<details>
<summary>Dark & mobile responsive dashboard previews (all 24 captures in <code>docs/screenshots/dashboards/</code>)</summary>

| Persona | Desktop (Dark) | Mobile (Light) | Mobile (Dark) |
|---|---|---|---|
| **Admin** | [admin_dark.png](docs/screenshots/dashboards/admin_dark.png) | [admin_mobile_light.png](docs/screenshots/dashboards/admin_mobile_light.png) | [admin_mobile_dark.png](docs/screenshots/dashboards/admin_mobile_dark.png) |
| **Clinician** | [clinician_dark.png](docs/screenshots/dashboards/clinician_dark.png) | [clinician_mobile_light.png](docs/screenshots/dashboards/clinician_mobile_light.png) | [clinician_mobile_dark.png](docs/screenshots/dashboards/clinician_mobile_dark.png) |
| **Care Coordinator** | [care_coordinator_dark.png](docs/screenshots/dashboards/care_coordinator_dark.png) | [care_coordinator_mobile_light.png](docs/screenshots/dashboards/care_coordinator_mobile_light.png) | [care_coordinator_mobile_dark.png](docs/screenshots/dashboards/care_coordinator_mobile_dark.png) |
| **Front Desk** | [front_desk_dark.png](docs/screenshots/dashboards/front_desk_dark.png) | [front_desk_mobile_light.png](docs/screenshots/dashboards/front_desk_mobile_light.png) | [front_desk_mobile_dark.png](docs/screenshots/dashboards/front_desk_mobile_dark.png) |
| **Analyst** | [analyst_dark.png](docs/screenshots/dashboards/analyst_dark.png) | [analyst_mobile_light.png](docs/screenshots/dashboards/analyst_mobile_light.png) | [analyst_mobile_dark.png](docs/screenshots/dashboards/analyst_mobile_dark.png) |
| **Viewer** | [viewer_dark.png](docs/screenshots/dashboards/viewer_dark.png) | [viewer_mobile_light.png](docs/screenshots/dashboards/viewer_mobile_light.png) | [viewer_mobile_dark.png](docs/screenshots/dashboards/viewer_mobile_dark.png) |

</details>

### Clinical Workflow, Explainability & Model Lab

| Feature | Preview | Feature | Preview |
|---|---|---|---|
| **Individual Prediction & SHAP** | ![Individual Prediction](docs/screenshots/feature_individual_prediction.png) | **What-If Counterfactual** | ![What-If Analysis](docs/screenshots/feature_what_if.png) |
| **Appointment Management (Demo)** | ![Appointment Management](docs/screenshots/feature_appointments.png) | **Batch CSV Prediction** | ![Batch Prediction](docs/screenshots/feature_batch_prediction.png) |
| **Smart Intervention Planner** | ![Intervention Planner](docs/screenshots/feature_intervention_planner.png) | **Hospital Impact Simulator** | ![Impact Simulator](docs/screenshots/feature_impact_simulator.png) |
| **14-Model Leaderboard** | ![Model Leaderboard](docs/screenshots/feature_model_leaderboard.png) | **Optimization & Ablation (A–H)** | ![Ablation Study](docs/screenshots/feature_ablation.png) |
| **Fairness Subgroup Audit** | ![Fairness Analysis](docs/screenshots/feature_fairness.png) | **Drift & Quality Monitoring** | ![Model Monitoring](docs/screenshots/feature_monitoring.png) |

> *Note: `/uncertainty` (`Prediction Uncertainty`) currently renders a `NotImplemented` placeholder and is omitted from screenshots.*

---

## Key Features

- **Role-Specific Dashboards (`GET /api/dashboard`):** Single backend-filtered endpoint and unified frontend configuration ([dashboardConfig.ts](frontend/src/config/dashboardConfig.ts)) serving tailored KPI grids (`3`, `4`, or `6` columns) and widgets for all 6 personas (`Admin`, `Clinician`, `Care Coordinator`, `Front Desk`, `Analyst`, `Viewer`).
- **Dataset-Anchored Date Filtering:** Clinical and operational dashboards filter using an explicit dataset date selector defaulting to the latest date in the cohort (`2016-06-08`) rather than wall-clock time.
- **Individual, What-If & Batch Scoring:** Single-appointment calibrated prediction with local SHAP attributions, interactive scheduling counterfactuals, and streaming batch CSV scoring.
- **Outreach Prioritization & Impact Simulation:** Ranks unlogged high-risk appointments into SMS/call queues under daily capacity constraints without ever auto-cancelling visits.
- **RBAC, JWT Auth & Audit Trail:** Centralized [permissions map](backend/app/auth/permissions.py) enforcing `require_permission(...)` across API routers, row/field redaction for privacy, `bcrypt` password hashing, IP rate limiting, and non-PII SQLite audit logging.

---

## Dataset

- **Source:** Kaggle — [Medical Appointment No Shows](https://www.kaggle.com/datasets/joniarroba/noshowappointments) (Vitória-ES, Brazil public health system; CC0 Public Domain). Raw CSV is excluded via `.gitignore`; see [data/README.md](data/README.md) for download instructions.
- **Volume & Reconciliation (`110,527` Raw vs. `110,521` Cleaned):**
  - **`110,527` raw rows** (and `62,299` unique patient IDs, `22,319` no-shows / `88,208` attended = `20.1933%` -> `20.2%`): total records in `KaggleV2-May-2016.csv` and [reports/metrics/dataset_summary.json](reports/metrics/dataset_summary.json).
  - **`6` invalid rows removed** by `load_and_validate()` ([ml/preprocessing.py](ml/preprocessing.py), recorded in [reports/metrics/data_quality.json](reports/metrics/data_quality.json)): **`5` retrograde-date rows** (`AppointmentDate < ScheduledDate` after UTC midnight normalization) + **`1` out-of-range age row** (`Age = -1`, outside `[0, 115]`); `0` duplicate `AppointmentID` rows and `0` invalid target/gender/flag rows.
  - **`110,521` cleaned rows** (`62,298` unique patient IDs, `22,314` no-shows / `88,207` attended = `20.1898%` -> `20.2%`): used by the ML pipeline and chronological `AppointmentDate` splits (`54,889` train + `16,480` validation + `17,166` calibration + `21,986` test = `110,521`) spanning **`2016-04-29` to `2016-06-08`**.
- **Preprocessing & Leakage-Safe Split:** Chronological sort by `AppointmentDate` & `ScheduledDay`, validation/filtering in `ml/preprocessing.py`, and strictly chronological **train / validation / calibration / test** splitting so patient history features never peek into future visits.

---

## Methodology — CARE (*Calibrated Appointment Risk & Explainability*)

**SlotWise** implements the **CARE** methodology:

1. **Leakage-Safe Feature Engineering:** Accumulates chronological patient history (`prev_appointment_count`, `prev_noshow_count`, `prev_noshow_rate`, `consecutive_prev_noshows`, `ewm_noshow_rate`, `days_since_last_appointment`, cold-start flags) alongside temporal features (`waiting_days`, `scheduling_hour`, `appointment_weekday`, `is_same_day`). `SMS_received` is excluded from real-time inference to prevent target/operational leakage.
2. **14-Model Comparison:** Trains Logistic Regression, Decision Tree, Random Forest, Extra Trees, Gradient Boosting, AdaBoost, KNN, MLP, XGBoost, LightGBM, CatBoost, Soft Voting, Stacking, and Dummy baseline under identical splits, selecting the champion strictly by **validation PR-AUC** (`0.4452` for LightGBM) before test evaluation.
3. **Isotonic Calibration & Cost-Sensitive Threshold:** Fits isotonic calibration on the held-out calibration split (`Brier: 0.2127 -> 0.1332`) and minimizes clinical cost (`fn_cost = 5`, `fp_cost = 1`) on validation probabilities, yielding optimal threshold `0.15`.
4. **SHAP Explainability & Uncertainty:** Computes per-prediction TreeSHAP attributions (with model-agnostic permutation sensitivity fallback in `ml/explainability.py`). A dedicated standalone Prediction Uncertainty page remains planned (`NotImplemented`).

---

## Results

### Champion Model Metrics (LightGBM, Isotonic Calibrated, Threshold = 0.15)

| Metric | Value | Notes |
|---|---|---|
| **Test PR-AUC** | **0.3642** | Primary imbalanced-class metric (vs. `0.2119` dummy val baseline) |
| **Test ROC-AUC** | **0.7396** | Ranking separation on held-out chronological test split |
| **Recall** | **87.6%** (`0.8757`) | Captures `3,564` of `4,070` test-set no-shows |
| **Precision** | **27.6%** (`0.2764`) | Expected trade-off from aggressive `0.15` threshold under `5:1` FN/FP cost |
| **F1 / F2 Score** | **0.4202** / **0.6108** | Recall-weighted operational balance (`MCC = 0.2799`) |
| **Brier Score** | **0.1332** | Improved from `0.2127` uncalibrated (`-37.4%`) |
| **Threshold** | **0.15** | Cost-sensitive cutoff (`TP=3564`, `TN=8586`, `FP=9330`, `FN=506`) |

> **Training Mode & Provenance:** Every reported metric in `reports/metrics/` (`final_metrics.json`, `model_comparison.csv`, `ablation.csv`, `fairness.csv`) and `models/artifacts/care_model.joblib` was produced in **`--quick` mode** (`mode = "quick"`) on **all `110,521` cleaned rows** (no row subsampling; `54,889` train / `16,480` val / `17,166` cal / `21,986` test) using `100` estimators per boosted/tree model and `max_iter=200` for MLP (vs. `300–500` estimators and `max_iter=500` in full mode) during the **`2026-11-28 04:19 UTC`** training run (dataset SHA-256 prefix `23caf657c698`, committed in `e43d093`). Precision is intentionally low (`27.6%`) because missing a true no-show is weighted 5× more heavily than sending an extra reminder (`9,330` false positives vs. `506` missed no-shows). Full details across all 14 models and 8 ablation stages (`A`–`H`) appear in [docs/FINAL_EVALUATION_REPORT.md](docs/FINAL_EVALUATION_REPORT.md).

### Risk Bands vs. `0.15` Decision Threshold (and Proposed Alignment)

- **Why a `0.22` probability is currently labeled `"Low"` yet `predicted_noshow = True`:**
  Isotonic calibration maps scores onto the true cohort prevalence scale (`~20.2%` baseline no-show rate). Under `fn_cost = 5.0` and `fp_cost = 1.0`, cost-sensitive threshold optimization sets the binary decision boundary at **`0.15`**, whereas `_risk_category()` in [ml/predict.py](ml/predict.py) and risk-tier counts in [dashboard_service.py](backend/app/services/dashboard_service.py) currently use fixed `0.25`-step cutoffs (`< 0.25` Low, `0.25–0.50` Moderate, `0.50–0.75` High, `>= 0.75` Very High). Consequently, an appointment with `prob_calibrated = 0.2204` crosses `0.15` (`predicted_noshow = True`, `"Appointment confirmation request"`), yet falls below `0.25` (`risk_category = "Low"`), and `_intervention()`'s `elif prob >= 0.25` `"Routine reminder"` branch in `ml/predict.py` is unreachable while `threshold = 0.15`.
- **Proposed threshold-aligned risk bands (for a future UI/label update — model unchanged, no retrain required):**
  Align the `Low` boundary directly to the decision threshold `T = 0.15` so every `predicted_noshow = True` row carries an elevated outreach tier (`care_model.joblib` probabilities and current production behavior are intentionally left unchanged):

| Calibrated Probability (`p`) | Current Label (`ml/predict.py`) | Proposed Threshold-Aligned Band | `predicted_noshow` (`T = 0.15`) | Suggested Outreach Tier |
|---|---|---|---|---|
| `p < 0.15` | `Low` | **Low Risk** | `False` | Routine workflow / no extra outreach |
| `0.15 <= p < 0.30` | `Low` (`< 0.25`) / `Moderate` | **Elevated (Moderate-Low)** | `True` | SMS / confirmation request (matches `T = 0.15`) |
| `0.30 <= p < 0.50` | `Moderate` | **High Risk** | `True` | Two-way confirmation / coordinator queue |
| `p >= 0.50` | `High` (`0.50–0.75`) / `Very High` | **Very High Risk** | `True` | Direct follow-up phone call (with human review) |

---

## Responsible AI

> **Core Guardrail:** Risk scores support human clinical and scheduling decisions. SlotWise never automatically cancels appointments or denies patient care.

- **Subgroup Fairness Evaluation (`reports/metrics/fairness.csv`):** Descriptive metrics across `Female` (`PR-AUC 0.3574`, `Recall 87.7%`), `Male` (`0.3775`, `87.3%`), `Child 0-17` (`0.3814`, `92.2%`), `Adult 18-64` (`0.3690`, `89.6%`), and `Senior 65+` (`0.2497`, `64.0%`, recall gap `28.2%`) highlight lower senior recall due to cohort differences—surfaced explicitly on the Analyst dashboard and `/fairness`.
- **Transparent Constraints:** Trained on 2016 regional Brazilian data (Vitória-ES); lacks weather, transit distance, visit specialty, and appointment clock times (`AppointmentDay` stores midnight UTC only). See `Model Limitations` in the app.

---

## Architecture & Repository Structure

```mermaid
flowchart LR
    CSV["Kaggle CSV + SQLite\n(auth.db, appointments.db)"] --> FE["ml/preprocessing.py\n& feature_engineering.py"]
    FE --> ML["ml/train.py\n(LightGBM + Isotonic Calib.)"]
    ML --> ART["models/artifacts/\n& reports/metrics/"]
    ART --> API["FastAPI Backend\nRBAC + /api/dashboard"]
    CSV --> API
    API --> UI["React 18 + TypeScript\nRole Dashboards & SHAP"]
```

```text
APPOINTMENT_NOSHOW_PREDICTION/
├── alembic/                  # SQLAlchemy Core / Alembic PostgreSQL & SQLite schema migrations
├── backend/                  # FastAPI routers, RBAC permissions, auth DB, dashboard service
├── data/                     # data/README.md (raw CSV & local SQLite *.db gitignored)
├── docs/                     # RBAC.md, FINAL_EVALUATION_REPORT.md, FEATURE_DICTIONARY.md, VIVA_QUESTIONS.md, screenshots/dashboards/
├── frontend/                 # React 18 + Vite + TypeScript UI, vercel.json proxy, Vitest suite
├── ml/                       # Preprocessing, chronological features, 14-model training, SHAP
├── models/artifacts/         # Committed calibrated LightGBM artifact (care_model.joblib)
├── reports/metrics/          # Evaluation CSVs/JSONs & aggregate dataset_summary.json
├── scripts/                  # seed_demo_users.py, bootstrap_admin.py, generate_dataset_summary.py
├── tests/                    # pytest suite (API, RBAC, role dashboards, migrations, audit hardening)
├── render.yaml               # Render Blueprint (API web service + PostgreSQL database)
├── .env.example              # Safe environment variable template (no real secrets)
├── LICENSE                   # MIT License
└── README.md
```

---

## Role-Based Access Control (6 Personas)

| Role | Dashboard Widgets & KPIs | App Access Scope |
|---|---|---|
| **`admin`** | 6 KPIs, risk donut, model performance, unique insights, system health (users, retrain date, drift, audit) | Full access: predictions, appointments CRUD, Model Lab, fairness, monitoring, users, audit log |
| **`clinician`** | Date 3 KPIs, risk tier counts (`High`/`Mod`/`Low`), top high-risk links (`/predict`), real SHAP drivers | Individual prediction, SHAP/What-If, Intervention Planner, view appointments |
| **`care_coordinator`** | Date 3 KPIs, follow-up outreach queue, intervention status (`Planned`/`Done`/`Pending`), Batch shortcut | Individual & batch scoring, SHAP/What-If, Intervention Planner, create/edit appointments, Simulator |
| **`front_desk`** | Date 3 KPIs, reminders pending & high-risk flag counts, limited upcoming list (no probabilities/SHAP) | Check-in appointments (limited operational fields only), basic Individual Prediction |
| **`analyst`** | 6 evaluation metric KPIs (no duplicate table), risk donut, fairness summary, drift status | Aggregate analytics only: Dataset Intelligence, Model Lab, Ablation, Fairness, Monitoring, Simulator |
| **`viewer`** | 4 cohort KPIs, risk donut, 2-item insights (no model table or selected model) | Read-only aggregates: Dataset Intelligence, Model Leaderboard & Performance, Limitations |

### User Lifecycle & Admin-Approved Sign Up

- **Self-Registration (`/signup` -> `POST /api/auth/signup`) & Google Sign-In (`POST /api/auth/google`):** Visitors can request an account (`full_name`, `email`, `username`, password `>= 10` characters outside common passwords, requested non-admin role, hidden honeypot field). Public sign-up always creates a **`pending`** user (`role = ""`, `is_active = 0`) and returns a uniform generic `202` confirmation (`"If this email can be registered, your request has been received."`) to prevent email/username enumeration. Both `/login` and `/signup` always display a `"Sign in with Google"` / `"Sign up with Google"` button directly below the form (rendered via Google Identity Services when `VITE_GOOGLE_CLIENT_ID` is set, or disabled with `"Google sign-in is not configured"` when unset); backend `/api/auth/google` verifies the Google ID token (`GOOGLE_CLIENT_ID`), logs in active registered accounts with their database role, or creates a `pending` request for unregistered verified Google emails.
- **Pending Login Gate:** Pending accounts receive HTTP `403` (`"Your account is awaiting admin approval."`), rejected accounts receive `"Your registration request was not approved."`, and suspended accounts are blocked from both login and bearer-token API access.
- **Admin Approval Queue (`/users` Pending Requests tab):** Protected by `Permission.USERS_APPROVE` (`users:approve`, Admin only) across `/api/admin/signups`, `/approve` (with optional role override across all 6 roles), `/reject` (optional reason), and `/api/admin/users/{id}/suspend|reactivate`. All lifecycle actions (`signup_requested`, `signup_duplicate_ignored`, `signup_approved`, `signup_rejected`, `user_suspended`, `user_reactivated`, `login_blocked_pending`) are written to `audit_log` without passwords or tokens.

Full role-permission and sidebar mapping: [docs/RBAC.md](docs/RBAC.md). Feature definitions: [docs/FEATURE_DICTIONARY.md](docs/FEATURE_DICTIONARY.md). Deep Q&A: [docs/VIVA_QUESTIONS.md](docs/VIVA_QUESTIONS.md).

---

## Tech Stack

- **ML & Data:** Python 3.13, LightGBM, scikit-learn, XGBoost, CatBoost, SHAP, pandas, joblib
- **Backend & Security:** FastAPI, Uvicorn, SQLite3, Pydantic v2, PyJWT (HS256), passlib (`bcrypt`), ruff
- **Frontend:** React 18, TypeScript, Vite, React Router, TanStack Query, Recharts, Framer Motion, Lucide Icons, Vitest, oxlint

---

## Setup & Running Locally

### 1. Prerequisites

- Python `3.11+` (`3.13` recommended) and `pip`
- Node.js `22+` (`24` or `26` supported) and `npm`

### 2. Clone & Install Dependencies

```bash
git clone https://github.com/24A31A4660/APPOINTMENT_NOSHOW_PREDICTION.git
cd APPOINTMENT_NOSHOW_PREDICTION

pip install -r requirements.txt -r requirements-dev.txt
cd frontend && npm ci && cd ..
```

### 3. Configure Environment Variables

```bash
# Linux / macOS / Git Bash
cp .env.example .env

# Windows PowerShell
Copy-Item .env.example .env
```

Edit `.env` to set a strong `JWT_SECRET` (32+ characters) and your `DEMO_ADMIN_PASSWORD`, `DEMO_CLINICIAN_PASSWORD`, `DEMO_COORDINATOR_PASSWORD`, `DEMO_FRONTDESK_PASSWORD`, `DEMO_ANALYST_PASSWORD`, and `DEMO_VIEWER_PASSWORD`. Set `VITE_SHOW_DEMO_ACCOUNTS=true` and `ENABLE_DEMO_QUICK_LOGIN=true` only in local development if you want one-click demo chips on `/login`.

### 4. Download Dataset & Train Model

Follow [data/README.md](data/README.md) to place `KaggleV2-May-2016.csv` in `data/raw/`, then run:

```bash
# Quick training (~30s) or omit --quick for full training (~5-10 min)
python -m ml.train --csv data/raw/KaggleV2-May-2016.csv --quick
```

### 5. Seed Demo Accounts (Idempotent)

```bash
# Create missing demo users from .env DEMO_*_PASSWORD variables
python -m scripts.seed_demo_users

# Reset passwords after editing .env
python -m scripts.seed_demo_users --reset-passwords

# Optional: generate one-time random passwords printed to stdout
python -m scripts.seed_demo_users --generate-passwords
```

### 6. Start Backend & Frontend

```bash
# Terminal 1 — FastAPI API (http://127.0.0.1:8000)
python -m uvicorn backend.main:app --reload --port 8000

# Terminal 2 — Vite Dev Server (http://localhost:5173)
cd frontend && npm run dev
```

Open `http://localhost:5173/login` and sign in with your seeded credentials (or one-click demo role chips if enabled in `.env`).

---

## Running Tests

```bash
# Python linter & backend test suite
python -m ruff check ml/ backend/ scripts/ tests/ alembic/
python -m pytest tests/ -v

# Frontend tests, lint & production build
cd frontend
npm test
npm run lint
npm run build
```

Observed results:
- **Ruff:** `0` errors across `ml/`, `backend/`, `scripts/`, `tests/`, `alembic/`
- **Pytest:** `281 passed, 2 skipped` (`test_predict_no_model` skips when `care_model.joblib` exists locally; `test_postgres_migrations_and_auth_crud` skips locally without `TEST_POSTGRES_URL` and runs in CI `postgres-tests`; `test_preprocessing.py` and the clinician SHAP test fall back to `tests/fixtures/synthetic_appointments.csv` when `data/raw/` is absent)
- **Vitest:** `9` files, `41 passed`
- **Frontend Lint & Build:** `oxlint` (`0` errors), `tsc --noEmit` (`0` errors), `tsc -b && vite build` passed (`0` errors)

---

## Troubleshooting

- **Backend warns `Auth DB (...) has 0 users` on startup:** Run `python -m scripts.seed_demo_users` once after setting `.env`. Both API and seeder anchor `data/auth.db` to the repository root regardless of current working directory.
- **`.env` edits not taking effect / trailing spaces or quotes:** Root `.env` is parsed by [backend/app/core/env.py](backend/app/core/env.py) and loaded by Vite (`envDir: '..'`); surrounding quotes and whitespace are trimmed automatically. To apply changed passwords to existing rows, pass `--reset-passwords`.
- **Google Sign-In disabled / `VITE_` prefix & Vite restart:** Vite only exposes environment variables prefixed with `VITE_` (`VITE_GOOGLE_CLIENT_ID`) to client JavaScript, and reads `.env` on server startup. After adding or changing `VITE_GOOGLE_CLIENT_ID` (and matching backend `GOOGLE_CLIENT_ID`) in `.env`, **restart the Vite dev server** (`cd frontend && npm run dev`) so `import.meta.env.VITE_GOOGLE_CLIENT_ID` updates.
- **Google `Error 400: origin_mismatch`:** In Google Cloud Console -> *APIs & Services* -> *Credentials* -> your OAuth 2.0 Web Client ID -> **Authorized JavaScript origins**, add your exact browser origin (e.g., `http://localhost:5173` and/or `http://127.0.0.1:5173`) with matching scheme and port and wait a few minutes for propagation.
- **Google OAuth consent screen *Testing* / test-users limitation:** While an OAuth consent screen is in **Testing** publishing status, only Google accounts explicitly listed under **Test users** in Google Cloud Console can complete sign-in; other Google accounts are blocked with an *Access blocked* error until added as test users or the app is published.
- **`401 Invalid username or password`:** Check server logs for the specific diagnostic reason (`not found in auth DB` vs. `password mismatch`)—never exposed to the client UI.
- **`429 Too many attempts` on localhost:** Failed logins share an in-memory per-IP counter (`10` attempts / `300s`). Restart the backend or call `POST /api/auth/rate-limits/reset` as an authenticated admin.
- **Frontend requests not reaching FastAPI:** Confirm FastAPI is on `:8000` and Vite is running on `:5173` (which proxies `/api` to `http://localhost:8000`).
- **Role permissions mismatch:** Verify user `role` in the auth database `users` table matches [backend/app/auth/permissions.py](backend/app/auth/permissions.py) and `is_active = 1`.

---

## Live Demo & Production Deployment (Vercel + Render + PostgreSQL)

> **Live Deployment URLs**:
> - **Frontend (Vercel):** [https://appointment-noshow-prediction.vercel.app](https://appointment-noshow-prediction.vercel.app)
> - **Backend API (Render):** [https://slotwise-api-xu5g.onrender.com](https://slotwise-api-xu5g.onrender.com)
> - **Health Check (via Vercel `/api` proxy):** [https://appointment-noshow-prediction.vercel.app/api/health](https://appointment-noshow-prediction.vercel.app/api/health) (direct backend: [https://slotwise-api-xu5g.onrender.com/api/health](https://slotwise-api-xu5g.onrender.com/api/health))

### Production Architecture

```text
Browser (HTTPS)
   │
   ▼
Vercel CDN / SPA (frontend/dist, frontend/vercel.json same-origin /api/* rewrite)
   │  /api/* -> https://slotwise-api-xu5g.onrender.com/api/$1 (HTTPS + Bearer JWT + X-Forwarded-For)
   ▼
Render Web Service (Gunicorn + UvicornWorker, backend/main.py)
   │  SQLAlchemy Core + Alembic migrations (DATABASE_URL)
   ▼
Render Managed PostgreSQL (users, audit_log, appointments, interventions)
```

- **Why not Vercel Python Serverless Functions for the API?**
  Measured installed dependencies are **230.88 MB** (`requirements-api.txt`) + **574.10 MB** (`requirements-ml.txt`) = **~805 MB** uncompressed, exceeding Vercel's 500 MB Python Function limit. Moreover, `care_model.joblib` (`0.19 MB`) uses `LightGBM`, `IsotonicRegression`, and `SHAP` at runtime, and an ephemeral `/tmp` filesystem cannot persist `auth.db` or `appointments.db`.
- **Why PostgreSQL replaces SQLite in production:**
  Render's free web tier uses an ephemeral filesystem (no persistent disk on `plan: free`), so SQLite files would be wiped on redeploy/sleep. SQLAlchemy Core (`backend/app/core/db.py` + `backend/app/core/schema.py`) + idempotent Alembic migrations (`alembic/`) target **PostgreSQL** via `DATABASE_URL` in production while keeping **SQLite** as the zero-config local development default.
- **Model artifact & precomputed aggregates strategy:**
  `models/artifacts/care_model.joblib` (**0.19 MB**) is committed to the repository alongside aggregate evaluation files under `reports/metrics/`. Pinned runtime dependencies (`scikit-learn==1.9.1`, `lightgbm==4.7.0`, `joblib==1.6.0`, `numpy==2.5.5`, `PYTHON_VERSION=3.13.17`) match the trained artifact, and API startup (`backend/app/core/model_cache.py`) loads the model and predicts one smoke-check row to verify inference readiness. When `data/raw/KaggleV2-May-2016.csv` (`10.24 MB`, gitignored) is absent in production, admin/viewer KPI cards and dataset summary endpoints read `reports/metrics/dataset_summary.json` (generated by `python -m scripts.generate_dataset_summary`, aggregates only, no patient rows), and `reports/metrics/test_predictions.csv` stores aggregated probability bins and risk-bucket counts only (no row identifiers).

### Deployment Steps (Summary)

1. **Render (Backend + Postgres):** Connect GitHub repo via [`render.yaml`](render.yaml) (Blueprint). Render provisions `slotwise-db` (PostgreSQL), injects `DATABASE_URL`, generates `JWT_SECRET`, sets `PYTHON_VERSION=3.13.17`, runs `alembic upgrade head`, and starts `gunicorn`.
2. **One-time admin bootstrap (two options):**
   - **Option A (No Shell needed, works on free tier):** Set `ADMIN_BOOTSTRAP_USERNAME`, `ADMIN_BOOTSTRAP_PASSWORD` (≥ 12 chars), and optional `ADMIN_BOOTSTRAP_EMAIL` in Render env vars before deploy. When no active admin exists, `backend/main.py` creates the first active admin—or promotes an existing matching `pending`/inactive user with that username/email (skipped once an active admin exists). Remove the password env var after verifying login.
   - **Option B (Render Shell / Job):**
     ```bash
     ADMIN_BOOTSTRAP_USERNAME=admin \
     ADMIN_BOOTSTRAP_PASSWORD="<strong-12+-char-password>" \
     ADMIN_BOOTSTRAP_EMAIL="admin@example.com" \
     python -m scripts.bootstrap_admin
     ```
3. **Vercel (Frontend):** Import GitHub repo, set **Root Directory** = `frontend`, **Build Command** = `npm run build`, **Output Directory** = `dist`, and configure env vars below. Requests to `/api/*` are proxied same-origin by [`frontend/vercel.json`](frontend/vercel.json) to `https://slotwise-api-xu5g.onrender.com/api/$1`.
4. **Update `CORS_ORIGINS` & `CORS_ORIGIN_REGEX`** in Render to allow your Vercel origin (`https://appointment-noshow-prediction.vercel.app`), and add it to **Google Cloud Console** Authorized JavaScript origins if Google Sign-In is enabled.

### Production Environment Variables

| Variable | Where Set | Visibility | Purpose |
|---|---|---|---|
| `VITE_API_BASE_URL` | Vercel | Public (`VITE_`) | Optional API origin; defaults to same-origin `/api` proxy (`frontend/vercel.json`) when unset |
| `VITE_GOOGLE_CLIENT_ID` | Vercel | Public (`VITE_`) | Optional Google OAuth 2.0 Web Client ID |
| `VITE_SHOW_DEMO_ACCOUNTS` | Vercel | Public (`VITE_`) | Must be `false` in production |
| `DATABASE_URL` | Render | Secret | Managed PostgreSQL connection string |
| `JWT_SECRET` | Render | Secret | 64-char random signing key (startup fails if missing/default in prod) |
| `ENVIRONMENT` | Render | Config | `production` (enables strict `JWT_SECRET` validation) |
| `CORS_ORIGINS` | Render | Config | Exact Vercel production origin (`https://appointment-noshow-prediction.vercel.app`) |
| `CORS_ORIGIN_REGEX` | Render | Config | Preview deployment regex (`^https://appointment-noshow-prediction(-[a-z0-9-]+)?\.vercel\.app$`) |
| `FORWARDED_ALLOW_IPS` | Render | Config | Trusted proxy IPs (`*`) for `X-Forwarded-For` rate limiting |
| `GOOGLE_CLIENT_ID` | Render | Config | Must match `VITE_GOOGLE_CLIENT_ID` if enabled |
| `ENABLE_DEMO_QUICK_LOGIN` | Render | Config | Must be `false` in production |

### Deployment Troubleshooting

- **CORS errors (`Access-Control-Allow-Origin`):** Ensure `CORS_ORIGINS` in Render matches your exact Vercel origin (`https://appointment-noshow-prediction.vercel.app`, no trailing `/`), and `CORS_ORIGIN_REGEX` covers preview URLs. Never use `*` with credentials.
- **Cold starts (first request slow or 502/503):** Render free-tier web services sleep after 15 minutes of inactivity (~30–50s wake-up). The frontend (`frontend/src/services/api.ts` + `ColdStartBanner.tsx`) automatically retries transient `502`/`503`/`504` responses and displays a status banner.
- **Google `origin_mismatch` / `401 invalid_client`:** Add `https://appointment-noshow-prediction.vercel.app` (your Vercel production URL) to **Authorized JavaScript origins** in Google Cloud Console. Keep `Testing` mode test users listed.
- **404 on page refresh (`/login`, `/signup`, `/dashboard`):** Verify `frontend/vercel.json` is present and Vercel Root Directory is `frontend`.

---

## Limitations & Future Work

- **Large training binaries (`*.pkl`)** are excluded from Git (reproducible via `ml.train`), while the lightweight calibrated LightGBM artifact (`models/artifacts/care_model.joblib`, `0.19 MB`) is committed for inference deployment.
- **`/uncertainty` (`Prediction Uncertainty`)** renders `NotImplemented` and awaits conformal/quantile interval wiring.
- **Kaggle date granularity:** `AppointmentDay` lacks clock times, so operational lists show booking timestamp (`ScheduledDay`) alongside date-only slots.
- **Prototype IAM:** Uses PostgreSQL (production) / SQLite (local fallback), browser storage JWTs (`slotwise_token`), and an in-memory rate limiter rather than `httpOnly` cookie refresh + Redis; legacy `app.py` (Streamlit) is unauthenticated and excluded from production use.

---

## License & Attribution

- **Code License:** [MIT License](LICENSE) — Copyright (c) 2026 Akshay Kountesh Tolem.
- **Dataset Attribution:** AQUINO, J. I. (2016). *Medical Appointment No Shows* — Vitória-ES, Brazil (CC0 Public Domain, Kaggle).

---

## Author

**Akshay Kountesh Tolem**  
B.Tech, Computer Science & Engineering  
Pragati Engineering College  
Email: [Akshaykountesh001@gmail.com](mailto:Akshaykountesh001@gmail.com)
