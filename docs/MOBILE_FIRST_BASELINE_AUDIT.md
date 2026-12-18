# Guardian mobile-first redesign — baseline audit (2026-12-17)

## Repository inspected
Main branch of `nothinggood23/guardian-pathways-gateway`: `README.md`, `app.py`, `browser_acceptance.py`, `requirements.txt`, and root file inventory. No tests executed during this inspection; observations are static and must be confirmed at runtime.

## Existing implementation
- Flask 3.1-compatible application with SQLite-backed modules for cases, enrollment, accounts, staff, finance, ledger and TOTP.
- Server-rendered HTML embedded in `app.py` via `render_template_string` and a shared `STYLE` string.
- Dark navy/gold colors and a mobile media query exist, but a dedicated mobile navigation drawer and mobile-first application shell are not present in the inspected portion.
- Login, participant access, finance, staff administration, case profile, simulated entries, and audit views are present.
- Browser acceptance script uses Playwright at 390px mobile and 1440px desktop, and captures screenshots.

## Gaps versus approved 12-section specification
1. **Roles:** existing `guard()` and `home()` use `admin`, `case_manager`, `finance_officer`; approved target is only Administrator and Staff. Migration and privilege mapping must be designed before any role changes.
2. **Audit:** current admin dashboard renders audit entries, but permissions and other routes require comprehensive audit-access review.
3. **Mobile:** basic responsive input stacking is not equivalent to mobile-first workflows; drawer, touch interactions, narrow-screen financial controls and staff administration need implementation and tests.
4. **Enrollment:** current visible enrollment uses case number and status. Progressive participant creation and comprehensive profile fields need schema design.
5. **Autosave:** current profile uses POST forms; recoverable autosave needs endpoint-level validation, conflict handling and visible status.
6. **Data protection:** public demo must use synthetic data; do not add real SSNs, payment cards, prepaid codes, or official affiliations.
7. **Leadership:** use placeholder copy only until any named person's title, biography and official affiliation are independently verified and authorized.
8. **Tests:** existing browser script expects case-manager and finance-officer behavior. Update tests in the same change set as any role migration, and preserve backward compatibility where needed.

## Build sequence and acceptance gates
- Gate A: run current unittest and browser smoke suites; record baseline and screenshots. **Not yet run.**
- Gate B: add mobile-first app shell without altering schema or existing routes; verify 390px and tablet widths.
- Gate C: implement progressive enrollment and profiles behind explicit migrations and rollback drill.
- Gate D: implement autosave with optimistic concurrency, save/error indicators, and confirmation for sensitive operations.
- Gate E: implement role migration, saved views, simulated financial workflows, and administrator audit review.
- Gate F: complete security, accessibility, mobile admin workflows, and release verification.

## Hard constraints
No live payment collection; clearly mark all financial actions as simulations. Never impersonate government/court or military officials. Preserve existing records and role access until verified migration and tests succeed. No desktop-only functionality. Do not report tests as passed until executed.

## CI baseline verification (2026-12-18)
GitHub Actions run [50219301700](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50219301700) for commit `adba437fa022cfe7f980fe8a7e24f232ca2c1685` completed with `success`. Inspected job list: `isolated-host` success, `browser` success (desktop/mobile Chromium, axe setup, backup/restore), and `test` success. This is a verified pre-redesign baseline, not evidence that the requested new features exist. `main` has subsequently advanced to `3f398ca22a59ddb54bffbd482411eabd90b98caa`; reconcile it before application changes.
