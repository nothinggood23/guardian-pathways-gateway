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
2. **Partial (automated):** [run #90](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50035102179) passed Chromium checks for form accessible names and keyboard focus on desktop/mobile. Manual keyboard-only navigation, contrast, zoom, and comprehensive accessibility audit remain open.
3. **Complete (automated):** GitHub Actions [run #83](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50034606781) passed the SQLite backup/restore integrity drill on fictional browser-test data. A separate operator disaster-recovery rehearsal remains out of scope.
4. **Partial (automated):** [run #96](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50036209791) passed Docker replacement with the same persistent volume and verified fictional case, requirements, and audit record survived. Installation on a separate host and previous-release rollback remain unverified.
5. Decide whether to improve desktop content width and navigation presentation.

## Explicit exclusions

No live financial transfers, government affiliation, actual probation operations, real participant records, public deployment approval, formal penetration test, regulatory compliance certification, or production identity/recovery controls. **Do not deploy to handle real-world sensitive information.**

**Estimated demo progress:** 98% as of run #96; this percentage is a project-management estimate, not a test-derived metric.

## Accessibility regression resolved — verified

GitHub Actions [run #90](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50035102179) passed both `test` and `browser` jobs on commit `0e3efd20258b9f42ca3ed7ee4982269202de1fa0`. Unit tests, Docker build, HTTP smoke test, Chromium desktop/mobile acceptance, basic accessible-name and keyboard-focus assertions, backup/restore drill, and screenshot upload all succeeded. This does not certify WCAG conformance.

## Container replacement persistence — verified

GitHub Actions [run #96](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50036209791) completed both jobs successfully. Its Docker test created a fictional enrollment, replaced the container while reusing its volume, and asserted the case status, three requirements, and enrollment audit record persisted. This does not demonstrate a prior-version image rollback, independent-host installation, or disaster recovery.

## Latest automated verification — runs #108 and #109

GitHub Actions [run #108](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50043556909) and [run #109](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50043661547) both passed their `test` and `browser` jobs. Verified: unit tests, dependency check, Docker build and health, disposable persistent-volume container restart, a previous-release image rollback rehearsal against fictional persistent records, Chromium desktop/mobile functional tests, responsive overflow and focus assertions, axe-core automated WCAG 2.1 A/AA serious/critical violation gate on reachable primary screens, disposable SQLite backup/restore, and screenshot upload. The axe scan uses a test-only Playwright context with CSP bypass; production Content Security Policy remains unchanged. Automated checks do not establish WCAG conformance or guarantee that every user journey is accessible.

**Remaining manual gates:** assistive-technology/screen-reader testing and complete keyboard-only walkthrough; human review of contrast and 200% zoom; deployment and rollback on a genuinely separate host. Earlier known visual concern about desktop content width also remains a design review item. **Decision remains CONDITIONAL ACCEPTANCE for fictional demo only**, not approval for production or sensitive participant data. Previous 98% progress estimate was subjective; no new numeric completion claim is warranted.

## Clean-runner deployment and release rollback — verified

[GitHub Actions run #111](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50044122372) passed all three jobs: `test`, `browser`, and `isolated-host`. The new clean-runner job built the current and pinned earlier release, deployed the current image, created a disposable fictional enrollment, rolled back to the earlier image, and restored the current image. Health, unauthorized access, SQLite integrity, fictional case status and three requirements were checked across the sequence. This is **independent ephemeral CI-runner testing**, not proof of installation or rollback on a separately administered production host. Human screen-reader, keyboard-only, contrast and zoom testing remain unverified; see [MANUAL_ACCESSIBILITY.md](MANUAL_ACCESSIBILITY.md). Conditional fictional-demo acceptance remains in effect.
