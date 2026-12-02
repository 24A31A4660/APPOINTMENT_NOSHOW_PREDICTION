# SlotWise — Security, RBAC & Login Architecture (Presentation Slide)

## Slide: SlotWise Security, RBAC & Responsible Governance

- **Product & Methodology:**
  - **SlotWise** (*Predict. Prevent. Optimize.*) powered by the **CARE** methodology (*Calibrated Appointment Risk & Explainability*).
- **Split-Card Accessible Authentication & Admin-Approved Sign Up:**
  - Frosted glass login & `/signup` request flow (`docs/screenshots/login_desktop_light.png`, `docs/screenshots/signup_light_desktop.png`) with `"Keep me signed in"`, env-gated demo chips, `10+`-char password policy, honeypot/rate limiting, and pending-until-approved account lifecycle (`users:approve`).
- **6 Healthcare Personas, Backend-Enforced:**
  - `Admin` · `Clinician` · `Care Coordinator` · `Front Desk` · `Analyst` · `Viewer`
  - Single central permission map (`backend/app/auth/permissions.py`) enforced on every protected FastAPI route via `get_current_user` and `require_permission(...)`.
- **Privacy, Audit & Hardening:**
  - `bcrypt` password hashing, HS256 JWT tokens, IP/email rate limiting (`429`), anti-enumeration signup responses, and full lifecycle audit events.
  - `Analyst`/`Viewer` receive aggregates only; `Front Desk` receives limited operational fields without clinical/SHAP internals; SQLite `audit_log` stores zero patient-identifying fields.
- **Role-Specific Dashboards & Unified Permission Map:**
  - `GET /api/dashboard` (`backend/app/services/dashboard_service.py`) returns strictly role-filtered widget payloads (`Admin`, `Clinician`, `Care Coordinator`, `Front Desk`, `Analyst`, `Viewer`) paired with `frontend/src/config/dashboardConfig.ts` and `frontend/src/config/permissions.ts`.
- **Responsible AI Guardrail & Verification:**
  - Risk scores are decision support only — no role can cancel appointments or deny patient care.
  - **281 pytest passed, 2 skipped** + **41 frontend Vitest tests passed** + live clean-DB Playwright E2E walkthrough & WCAG AA contrast verification (`docs/screenshots/signup_light_desktop.png`, `docs/screenshots/admin_pending_requests_light_desktop.png`, `docs/screenshots/dashboards/`).

![SlotWise Login Screen](../docs/screenshots/login_desktop_light.png)
![SlotWise Admin View](../docs/screenshots/dashboards/admin.png)
