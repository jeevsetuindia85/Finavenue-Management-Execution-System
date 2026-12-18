# ExecFlow — Standard Operating Procedure (SOP) & Locked System Baseline

**System:** Finavenue Management Execution System (`ExecFlow`)  
**Production URL:** https://finavenue-management-execution-system.onrender.com  
**Status:** **UI & Core Features LOCKED** (No UI, layout, or workflow changes permitted without explicit owner permission.)

---

## 1. Authentication & Login Stability SOP

### 1.1 Why Login Issues Occurred Earlier (Root Causes)
1. **Global Account Lockout (`locked_until`):** 5 failed password attempts locked the user's database row globally across all devices for 15 minutes and previously triggered a naive vs UTC-aware datetime comparison crash on SQLite.
2. **Render Free Tier Ephemeral Storage:** Render Free Tier resets the container's local SQLite file (`backend/mes.db`) back to the Git repository copy whenever the app sleeps (15 min inactivity) or redeploys. If an Admin resets an employee's password or edits user details live on Render Free Tier, those live-only edits revert on restart/deploy.
3. **Mobile Keyboard / Copy-Paste Artifacts:** Mobile keyboards auto-capitalize Login IDs and messaging apps (WhatsApp/SMS) append trailing whitespace when copying passwords.

### 1.2 Permanent Safeguards Implemented
- **Per-Device Rate Limiting (`backend/app/api/auth.py`):** Rate limits are tracked per `(user_id, client_ip)` (`MAX_FAILED_ATTEMPTS = 8`, `LOCKOUT_DURATION = 5 minutes`) instead of globally locking the database account across devices.
- **Timezone Normalization & Stale-Lock Clearing:** `_is_account_locked()` safely clears legacy DB `locked_until` timestamps so a naive/aware datetime comparison error can never occur.
- **Whitespace-Safe Password Check & Mobile Attributes:**
  - `is_valid_user_password()` checks the exact password and falls back to `password.strip()` when accidental leading/trailing spaces are pasted.
  - `LoginPage.tsx` disables mobile autocorrect/autocapitalize (`autoCapitalize="none"`, `autoCorrect="off"`, `spellCheck={false}`).
- **Admin Reset Instant Unlock (`backend/app/api/users.py`):** Password reset or account reactivation immediately clears any active rate limits (`clear_login_rate_limit(user.id)`).

### 1.3 Operational SOP for Onboarding & Credential Issues
1. **Issuing Credentials:**
   - Admin creates or updates the user in **Team Management** (`/admin/team`).
   - Share **Login ID** (Employee ID like `FA-BD-001` or corporate email) and temporary password without extra spaces.
2. **If a Team Member Cannot Log In:**
   - **Step 1:** Verify their account status in `/admin/team` is `ACTIVE` (not `SUSPENDED`).
   - **Step 2:** Ask them to type the Login ID and password manually (avoid trailing spaces) or click **Reset Password** in `/admin/team` (this immediately clears all lockouts for that user).
   - **Step 3:** Confirm whether Render recently restarted/redeployed — on Render Free Tier, any password changed *only* on the live website reverts to the Git baseline (`demo1234` for `.local` accounts) after sleep/deploy.
   - **Step 4 (Permanent Production Recommendation):** Upgrade Render from Free to **Starter + Persistent Disk** (or connect external **PostgreSQL**) so live password resets, new employees, and uploaded CVs never reset across deployments.

---

## 2. Locked UI & Feature Baseline (Memory Snapshot)

> [!IMPORTANT]
> **STRICT CHANGE-CONTROL RULE:** All UI layouts, branding, colors, navigation menus, role boundaries, and page components listed below are **LOCKED**. Do **NOT** modify any UI element, layout, text, or behavior without explicit written permission from the application owner.

### 2.1 Role & Navigation Matrix (Locked)
* **Admin / Management (`admin`, `management`):**
  * Full Admin Control Center: `Admin Overview` (`/`), `Team Management` (`/admin/team`), `Central Task Manager` (`/admin/tasks`), `Activity & Audit Logs` (`/admin/activity-logs`), `System Settings` (`/settings`).
  * Full Operational Modules: `Goals & Strategy` (`/goals`), `All Activities` (`/activities`), `Hiring Management` (`/hiring`), `Office Expansion` (`/expansion`), `Product Development` (`/products`), `Weekly Reviews` (`/reviews`), `Calendar` (`/calendar`), `Reports & Analytics` (`/reports`).
* **Team Member (`team_member`, `employee`):**
  * Personal Workspace: `My Dashboard` (`/`), `My Tasks` (`/my-tasks`), `My Submissions` (`/my-submissions`), `My Profile` (`/my-profile`).
  * Operational Modules: `Goals & Strategy` (`/goals`), `All Activities` (`/activities`), `Hiring Management` (`/hiring`), `Office Expansion` (`/expansion`), `Product Development` (`/products`), `Weekly Reviews` (`/reviews`), `Calendar` (`/calendar`), `Reports & Analytics` (`/reports`).
  * Strictly Blocked: All `/admin/*` and `/settings` routes + cross-employee private task isolation enforced in backend APIs.
* **Goal Owner / Coordinator (`goal_owner`, `coordinator`):**
  * Executive Dashboard (`/`), all operational modules (`/goals`, `/activities`, `/hiring`, `/expansion`, `/products`, `/reviews`, `/calendar`, `/reports`), and Admin pages strictly restricted.

### 2.2 Core Locked Features
1. **Authentication:** Mandatory Login screen (`/login`), zero public registration, JWT token auth (`access_token` + `refresh_token`), Bcrypt hashing, AuditLog + LoginSession tracking.
2. **Hiring Management (`/hiring`):** Candidate Pipeline Funnel, Agency CRM, Reference Calls, Conference Tracker, and **Upload CV (Auto-Fill)** (`POST /api/v1/hiring/candidates/parse-cv`) where selecting Target Position + Source Type and uploading a PDF/DOCX/TXT automatically populates Full Name, Email, Phone, Expected Compensation, Remarks, and attaches the CV link (`View CV`).
   * **Step-by-Step Pipeline Lock:**
     - `1. Sourced` -> `2. CV Received` (only next step allowed).
     - `2. CV Received` -> `3. Screening` (requires Salary Expectations / Expected CTC).
     - `3. Screening` -> `4. Interview` (requires Salary Expectations; automatically creates an urgent high-priority Pending Admin Task & Notifications/Dashboard Alerts until Interview Date & Time are scheduled).
     - `4. Interview`: Schedule Date & Time (`POST /hiring/candidates/{id}/interviews`, synced to Calendar and auto-completes the pending scheduling task). Only **after** Interview Date & Time are scheduled can **Management / Admin** (`admin`, `management`) make the **Final (`selected`) / Hold (`on_hold`) / Reject (`rejected`)** decision (`POST /hiring/candidates/{id}/decision`).
     - `5. Selected` -> `6. Offer` -> `7. Joined` (Management / Admin approval only).
3. **Interactive Notifications (`Header.tsx`):** Clicking any notification routes directly to the relevant page (`/admin/tasks?status=under_review`, `/hiring`, `/expansion`, `/reviews`, etc.).
4. **Reports, Product Development & Google Calendar:**
   * Excel/CSV/PDF exports and linked Google Calendar sync preserved intact.
   * **Product Development & Launch (`/products`):** Preserves all Product Launch Milestones (`CAT II AIF – Growth Fund`, `Discretionary PMS`, `+ Add Product Initiative`) AND provides **India's Top AIFs & PMS Research Database** (`/api/v1/market-funds`) synced monthly from official APMI India PMS disclosures and SEBI AIF registry, with Performance Dashboard (1M–ITD, Benchmark TRI, Excess Alpha), Sector/Market Cap/Top 10 Holdings, Side-by-Side Comparison, Historical Snapshots, and manual **Upload Documents** (PPM/Factsheets with PDF auto-extraction; missing figures strictly flagged `"Undisclosed"`).

---

## 3. Mandatory Change-Control SOP (For Any Future Update)

Before making **any** future code or UI update:
1. **Explicit Permission First:** Do not alter locked UI, routes, schemas, or business logic without the owner's direct approval.
2. **Minimal Diff Principle:** Change only the specific files required for the approved task.
3. **Pre-Push Verification Checklist:**
   - Run backend unit/import checks (`py_compile` + endpoint/auth verification).
   - Run frontend production build (`npm run build` / `tsc && vite build`) with 0 TypeScript or bundle errors.
   - Verify no legacy/existing data in `mes.db` or existing user roles/permissions are overwritten.
   - Commit clean changes with compiled `frontend/dist/` assets and push to `origin/main`.
