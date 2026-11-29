# Role-Based Access Control (RBAC) — SlotWise

> **Security Note:** This platform implements demo-grade JWT + SQLite RBAC suitable for academic/prototype evaluation. It is **not** a production enterprise Identity and Access Management (IAM) system. All predictions remain decision-support only — no role can automatically cancel appointments or deny healthcare access.

---

## 1. Roles & Permission Matrix

Centralized in [`backend/app/auth/permissions.py`](../backend/app/auth/permissions.py) via `Permission`, `Role`, and `ROLE_PERMISSIONS` (`frozenset` per role). Backend routes enforce permissions through `require_permission(...)` dependencies; the React frontend mirrors this map in [`frontend/src/config/permissions.ts`](../frontend/src/config/permissions.ts) (`SIDEBAR_CONFIG`, `ROUTE_PERMISSION_BY_PATH`, and `ROLE_PERMISSIONS`) strictly for UI routing and sidebar hiding. `"Documentation"` is labelled **Help** in the sidebar and `"About Developer"` lives in the app footer (`/about`).

| Capability | Permission Key | Admin | Clinician | Care Coordinator | Front Desk | Analyst | Viewer |
|---|---|---|---|---|---|---|---|
| Dashboard (role-filtered view) | `dashboard:view` | Yes | Yes | Yes | Yes | Yes | Yes |
| Individual prediction | `predict:individual` | Yes | Yes | Yes | Yes | No | No |
| SHAP explanation / what-if | `explain:view` | Yes | Yes | Yes | No | No | No |
| Prediction uncertainty view | `predict:uncertainty` | Yes | Yes | Yes | No | No | No |
| Batch prediction (CSV upload) | `predict:batch` | Yes | No | Yes | No | No | No |
| Intervention planner | `interventions:plan` | Yes | Yes | Yes | No | No | No |
| Appointment management: view | `appointments:view` | Yes | Yes | Yes | Yes | No | No |
| Appointment management: create/edit | `appointments:create` | Yes | No | Yes | Yes | No | No |
| Appointment management: delete | `appointments:delete` | Yes | No | No | No | No | No |
| Patient-level records | `patients:view` / `patients:view_limited` | Full | Full | Full | Limited fields | No | No |
| EDA & dataset summary (aggregates) | `dataset:view` | Yes | No | No | No | Yes | Yes |
| Model leaderboard / performance | `models:view` | Yes | No | No | No | Yes | Yes (read-only) |
| Optimization & ablation study | `models:ablation` | Yes | No | No | No | Yes | No |
| Fairness analysis | `fairness:view` | Yes | No | No | No | Yes | No |
| Monitoring / drift | `monitoring:view` | Yes | No | No | No | Yes | No |
| Model limitations | `limitations:view` | Yes | Yes | Yes | No | Yes | Yes |
| Hospital impact simulator | `simulator:run` | Yes | No | Yes | No | Yes | No |
| PDF report export | `reports:export` | Yes | Yes | Yes | No | Yes | No |
| Retrain / activate model | `admin:retrain` | Yes | No | No | No | No | No |
| User and role management | `admin:users` | Yes | No | No | No | No | No |
| Approve / reject sign-ups & suspend users | `users:approve` | Yes | No | No | No | No | No |
| Audit log view | `admin:audit` | Yes | No | No | No | No | No |

### Role-to-Widget Dashboard Matrix (`GET /api/dashboard` & `dashboardConfig.ts`)

`GET /api/dashboard` (built by `backend/app/services/dashboard_service.py`) returns **only** the keys belonging to the caller's role—omitting disallowed keys cleanly on the server—paired with `frontend/src/config/dashboardConfig.ts`.

| Role | KPI Columns (1 Row) | Date Filter (Dataset `2016-04-29`–`2016-06-08`) | Dashboard Widgets |
|---|---|---|---|
| `admin` | 6 (`Total`, `Unique Patients`, `Attended`, `No-Shows`, `Selected Model`, `PR-AUC`) | Full cohort | Risk Distribution donut, Model Performance table, AI Insights (unique), System Health (active users, retrain date, drift, latest audit events) |
| `clinician` | 3 (`Total`, `Attended`, `No-Shows`) | Default `2016-06-08` | Predicted Risk Tiers (`High`/`Moderate`/`Low`), Highest-Risk Appointments (links to `/predict`), Aggregate SHAP Risk Drivers |
| `care_coordinator` | 3 (`Total`, `Attended`, `No-Shows`) | Default `2016-06-08` | Follow-Up Outreach Queue (unlogged high-risk), Intervention Status (`Planned`/`Done`/`Pending`), Batch Prediction shortcut |
| `front_desk` | 3 (`Total`, `Attended`, `No-Shows`) | Default `2016-06-08` | Check-In & Reminder Counts (`Reminders Pending`, `High-Risk Flags`), Limited Upcoming Appointments (no probabilities or SHAP) |
| `analyst` | 6 (`PR-AUC`, `ROC-AUC`, `Recall`, `Precision`, `F1`, `Threshold`) | Full + drift baseline | Risk Distribution donut, Fairness Summary (`fairness.csv`), Drift Status (`Age` shift / missingness) — aggregates only |
| `viewer` | 4 (`Total`, `Attended`, `No-Shows`, `No-Show Rate`) | Full cohort | Risk Distribution donut, Short Insights (no-show rate + safety notice only) — aggregates only |

### Row-Level & Field-Level Protections

1. **Analyst & Viewer:** Blocked with `403 Forbidden` on `/api/appointments` and `/api/predict`. Aggregate endpoints (`/api/dashboard`, `/api/dataset/summary`, `/api/models`, `/api/fairness`, `/api/monitoring/status`) return cohort/dataset statistics only, never row-level patient records.
2. **Front Desk:** Permitted to view and create/update appointments, but `_filter_for_role()` in `backend/app/api/appointments.py` strips clinical comorbidities and raw risk probabilities (`gender`, `age`, `scholarship`, `hipertension`, `diabetes`, `alcoholism`, `handcap`, `prob_noshow`), returning only `id`, `patient_id`, `patient_name`, `appointment_day`, `scheduled_day`, `status`, `risk_category`, `intervention`, and `created_at`. Furthermore, `IndividualPrediction.tsx` omits the `/api/explain` call and hides the SHAP explanation card for Front Desk.

---

## 2. Authentication Flow & Token Handling

```
Client                          FastAPI (/api/auth/login)               SQLite (data/auth.db)
  │                                        │                                      │
  │── POST {username, password} ──────────▶│                                      │
  │                                        │── check_rate_limit(client_ip)        │
  │                                        │── SELECT user by username ──────────▶│
  │                                        │── bcrypt verify_password()           │
  │                                        │── write_audit(login_success/failed)─▶│
  │◀─ 200 {access_token (JWT HS256), user}─│                                      │
  │                                        │                                      │
  │── GET /api/dashboard                   │                                      │
  │   Authorization: Bearer <token> ──────▶│── decode_access_token(JWT_SECRET)    │
  │                                        │── get_user_by_id + check is_active   │
  │                                        │── require_permission(perm)           │
  │◀─ 200 JSON (or 401 / 403) ─────────────│                                      │
```

### Password & Secret Hygiene
- **Hashing:** `passlib` with `bcrypt` (`hash_password` / `verify_password` in `backend/app/auth/security.py`). Plaintext passwords are never stored or logged.
- **JWT Signing:** HS256 via `PyJWT`, configured by `JWT_SECRET`, `JWT_EXPIRY_MINUTES` (default `60`), and `JWT_REMEMBER_EXPIRY_MINUTES` (default `1440` for `"Keep me signed in"`) environment variables. See `.env.example`.
- **Rate Limiting:** In-memory sliding window (`RATE_LIMIT_MAX = 10` attempts per `RATE_LIMIT_WINDOW = 300s` per client IP) returning HTTP `429 Too Many Requests`.
- **Error Responses:** Missing/invalid/expired tokens return `401 Unauthorized`; missing permissions return `403 Forbidden` (`"Insufficient permissions"`). Unknown usernames and wrong passwords return `"Invalid username or password"` (`401`), whereas password-verified accounts in non-active lifecycle states return explicit `403` blocks (`"Your account is awaiting admin approval."`, `"Your registration request was not approved."`, or `"Account is deactivated"`).

### Account Lifecycle & Admin-Approved Sign Up

- **Status Model (`users.status`):** `pending` | `active` | `rejected` | `suspended` (plus `full_name`, `email`, `requested_role`, `rejection_reason`, `approved_by`, `approved_at` applied via idempotent `init_auth_tables()` migration that keeps pre-existing seeded accounts `active`).
- **Self-Registration (`POST /api/auth/signup`):**
  - Accepts `full_name`, `email`, `username`, `password` (`>= 10` chars, rejects common password list), `requested_role` (`clinician`, `care_coordinator`, `front_desk`, `analyst`, `viewer`; strictly rejects `admin`), and an off-screen honeypot (`website`). Ignores any caller-supplied `role` or `status` fields (`extra="ignore"`).
  - Protected by per-IP (`10 / 15m`) and per-email (`5 / 15m`) rate limits (`429`).
  - Anti-enumeration: new requests, duplicate emails/usernames, and honeypot submissions return the exact same `202` message (`"If this email can be registered, your request has been received."`); duplicates create no account and log `signup_duplicate_ignored`.
  - Created accounts start with `status = "pending"`, `role = ""`, `is_active = 0` — zero permissions and rejected by `get_current_user` (`401`) even if a token were presented.
  - Note: Google Sign-In / OAuth is not implemented in this codebase.
- **Admin Approval API (`Permission.USERS_APPROVE`, `users:approve`):**
  - `GET /api/admin/signups` (`?status=...`), `POST /api/admin/signups/{id}/approve` (`{ role }` across all 6 `Role` values, allowing role override), `POST /api/admin/signups/{id}/reject` (optional `{ reason }`), `POST /api/admin/users/{id}/suspend` (self-suspend blocked), `POST /api/admin/users/{id}/reactivate` (requires an assigned role).

### Frontend Token Storage & "Keep me signed in" Tradeoff
- SlotWise stores the token under `slotwise_token` (`AuthContext.tsx` + `services/api.ts`) using **two real behaviours** tied to the `"Keep me signed in"` checkbox:
  - **Unchecked (default):** Stored in `sessionStorage` (cleared when the browser session/tab closes) and issued with a short `JWT_EXPIRY_MINUTES` (60m) lifetime.
  - **Checked:** Stored in `localStorage` (persists across browser restarts) and issued with an extended `JWT_REMEMBER_EXPIRY_MINUTES` (1440m / 24h) lifetime.
- **Tradeoff:** Web storage (`localStorage` / `sessionStorage`) is accessible to JavaScript if an XSS flaw occurs, whereas `httpOnly; SameSite=Strict` cookies protect tokens from JS at the cost of requiring CSRF tokens and same-origin cookie setup. Production deployments should migrate to `httpOnly` cookies + refresh rotation.
- **Demo Chips Guard:** Demo role chips render only when `VITE_SHOW_DEMO_ACCOUNTS=true` (default `false`), and `POST /api/auth/demo-login` returns `403` unless `ENABLE_DEMO_QUICK_LOGIN=true` (default `false`). Custom demo passwords stay on the server in `.env` and are verified against SQLite `users` hashes without ever shipping passwords in frontend JS or UI.
- **Global Error Handling:** `services/api.ts` and TanStack Query `QueryCache`/`MutationCache` (`main.tsx`) dispatch `auth:logout` on `401` (clearing session and redirecting to `/login` while preserving intended route state) and `auth:forbidden` on `403` (displaying an access-denied alert banner).

---

## 3. Audit Logging

Stored in SQLite `data/auth.db` (`audit_log` table: `id`, `user_id`, `username`, `action`, `resource`, `outcome`, `detail`, `ip_address`, `timestamp`).

Logged events include:
- `login_success`, `login_failed`, `login_inactive`, `login_rate_limited`, `login_blocked_pending`, `login_blocked_rejected`
- `signup_requested`, `signup_duplicate_ignored`, `signup_honeypot_blocked`, `signup_rate_limited`
- `signup_approved`, `signup_rejected`, `user_suspended`, `user_reactivated`
- `prediction_single`, `prediction_batch` (logs row count only)
- `appointment_created`, `appointment_updated`, `appointment_deleted` (logs `appointment:<id>` only)
- `user_created`, `user_updated`
- `access_denied` (403 attempts, recording requested `METHOD path` and missing permission key)

**Privacy Rule:** Audit entries **never** store patient names, `patient_id`, medical conditions, or feature payloads.

---

## 4. Demo User Seeding

Run the idempotent seeding script once before starting the backend:

```bash
# Option A: Set explicit passwords in .env or environment variables
export DEMO_ADMIN_PASSWORD="..."
export DEMO_CLINICIAN_PASSWORD="..."
export DEMO_COORDINATOR_PASSWORD="..."
export DEMO_FRONTDESK_PASSWORD="..."
export DEMO_ANALYST_PASSWORD="..."
export DEMO_VIEWER_PASSWORD="..."
python -m scripts.seed_demo_users

# Option B: Re-apply updated passwords to existing accounts
python -m scripts.seed_demo_users --reset-passwords

# Option C: Let the script generate cryptographically random passwords
# and print them once to stdout
python -m scripts.seed_demo_users --generate-passwords
```

Locked-out localhost rate-limit counters can be cleared by restarting the backend or via `POST /api/auth/rate-limits/reset` (requires `admin` / `admin:users`).

---

## 5. Legacy Streamlit Fallback (`app.py`)

`app.py` is retained strictly as an **unauthenticated local research prototype** and is **not** intended for production or multi-user deployment. Use the FastAPI + React stack for authenticated RBAC operation.

---

## 6. Production Database & Proxy Hardening

- **PostgreSQL in production / SQLite locally:** `backend/app/auth/database.py` and `backend/app/api/appointments.py` run on SQLAlchemy Core (`backend/app/core/db.py`) with idempotent Alembic migrations (`alembic/`). When `DATABASE_URL` is set, RBAC users, `audit_log`, `appointments`, and `interventions` persist in managed PostgreSQL instead of ephemeral local SQLite files.
- **Proxy-aware rate limiting:** Behind Render/Vercel proxies, `ProxyHeadersMiddleware` (`FORWARDED_ALLOW_IPS`) + `get_client_ip(request)` resolve the client IP from `X-Forwarded-For` so per-IP login and signup rate limits remain accurate.
- **Admin bootstrap:** In production (`ENABLE_DEMO_QUICK_LOGIN=false`), create the initial administrator via `python -m scripts.bootstrap_admin` using environment variables (`ADMIN_BOOTSTRAP_USERNAME`, `ADMIN_BOOTSTRAP_PASSWORD`, `ADMIN_BOOTSTRAP_EMAIL`).
