# SlotWise — Security, RBAC & Login Architecture (Presentation Slide)

## Slide: SlotWise Security, RBAC & Responsible Governance

- **Product & Methodology:**
  - **SlotWise** (*Predict. Prevent. Optimize.*) powered by the **CARE** methodology (*Calibrated Appointment Risk & Explainability*).
- **Split-Card Accessible Authentication:**
  - Frosted glass login (`docs/screenshots/login_desktop_light.png`, `docs/screenshots/login_desktop_dark.png`) with client-side inline validation, `"Keep me signed in"` (`sessionStorage`/60m vs `localStorage`/24h JWT), and env-gated username-only demo chips (`VITE_SHOW_DEMO_ACCOUNTS=true` only in dev).
- **6 Healthcare Personas, Backend-Enforced:**
  - `Admin` · `Clinician` · `Care Coordinator` · `Front Desk` · `Analyst` · `Viewer`
  - Single central permission map (`backend/app/auth/permissions.py`) enforced on every protected FastAPI route via `get_current_user` and `require_permission(...)`.
- **Privacy, Audit & Hardening:**
  - `bcrypt` password hashing, HS256 JWT tokens, IP login rate limiting (`429`), generic error responses (no username/account enumeration).
  - `Analyst`/`Viewer` receive aggregates only; `Front Desk` receives limited operational fields without clinical/SHAP internals; SQLite `audit_log` stores zero patient-identifying fields.
- **Role-Specific Dashboards & Unified Permission Map:**
  - `GET /api/dashboard` (`backend/app/services/dashboard_service.py`) returns strictly role-filtered widget payloads (`Admin`, `Clinician`, `Care Coordinator`, `Front Desk`, `Analyst`, `Viewer`) paired with `frontend/src/config/dashboardConfig.ts` and `frontend/src/config/permissions.ts`.
- **Responsible AI Guardrail & Verification:**
  - Risk scores are decision support only — no role can cancel appointments or deny patient care.
  - **237 pytest passed, 1 skipped** + **25 frontend Vitest tests passed** + automated WCAG contrast & screenshot verification across all 6 roles at `1440x900` and `390x800` in light & dark (`docs/screenshots/dashboards/`).

![SlotWise Login Screen](../docs/screenshots/login_desktop_light.png)
![SlotWise Admin View](../docs/screenshots/dashboards/admin.png)
