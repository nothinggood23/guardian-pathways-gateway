# Functional demo acceptance report — 2026-12-17

## Decision: CONDITIONAL ACCEPTANCE — fictional demo only

**Scope:** Flask/SQLite Guardian Pathways Gateway fictional simulation. This is not the separate Guardian 2.0 Android app.

**Verified evidence:** GitHub Actions [run #78](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50033765240), commit `b636db2269d20eb0078abac3140b464e999dcd09`. Both `test` and `browser` jobs concluded success. Unit tests, dependency check, Docker build, HTTP health/unauthenticated smoke test, Chromium desktop/mobile login, administrator account creation, case-manager RBAC, fictional case enrollment, case profile, and screenshot artifact upload passed.

**Visual review:** 18 screenshots were downloaded and inspected. Screens render on 1440×900 desktop and 390×844 mobile. Mobile forms stack legibly. Desktop layouts occupy a narrow portion of the available width, so polish is still needed. Visual inspection is not a substitute for formal accessibility evaluation.

**Privacy correction:** Earlier CI screenshots contained a TOTP enrollment secret from the disposable fictional CI account. Commit `dca796fd7fd87658da929ffcd2ff29686069ddb1` masks the secret before taking future screenshots. That correction must pass a fresh workflow before final acceptance. Never use real account secrets or participant information in CI.

## Redaction follow-up — verified

GitHub Actions [run #80](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50034186679) passed both jobs on commit `5a5e3846ce71135974b8cd793ba79d172e9d4c40`. Downloaded the 18-image screenshot artifact and visually inspected desktop and mobile MFA setup screenshots: both show `[REDACTED TEST SECRET]` instead of the TOTP enrollment value. The fictional case-profile and desktop dashboard screens were also visually inspected. **The screenshot-redaction condition is satisfied.**

## Conditions remaining before final demo sign-off

1. **Complete:** post-redaction CI run passed and desktop/mobile MFA screenshots were inspected for redaction.
2. Confirm manual keyboard-only navigation, accessible names, contrast, and zoom on desktop/mobile.
3. **Complete (automated):** GitHub Actions [run #83](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50034606781) passed the SQLite backup/restore integrity drill on fictional browser-test data. A separate operator disaster-recovery rehearsal remains out of scope.
4. Confirm installation instructions on a separate machine and document rollback procedures.
5. Decide whether to improve desktop content width and navigation presentation.

## Explicit exclusions

No live financial transfers, government affiliation, actual probation operations, real participant records, public deployment approval, formal penetration test, regulatory compliance certification, or production identity/recovery controls. **Do not deploy to handle real-world sensitive information.**

**Estimated demo progress:** 92% at the time of this report; this percentage is a project-management estimate, not a test-derived metric.
