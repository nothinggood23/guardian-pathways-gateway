# Guardian Pathways — 16-milestone engineering roadmap (fictional demo)

Status: adopted planning baseline, 2026-12-18. Source of truth for milestone history: GitHub issue #1. This is a fictional simulation, not a government, military, court, or real-payment system. No live participant data or payment collection.

## Migration from original eight milestones
The original M1–M6 retain their identities and previous work. Old M7 (automated/mobile/accessibility/security testing) expands into M15, with continuous checks in every milestone. Old M8 (validated release/documentation) expands into M16. New M7–M14 are capabilities inserted between foundation and release. Original completed M1 and M2 remain verified; no new completion is implied by renumbering.

## Dependency graph
M1→M2→M3→M4; M4→M5,M7,M8,M13; M6→M7,M8,M9,M10,M11,M12,M13,M14; M7+M8→M9,M10; M9+M10→M11; M5+M8+M6→M12; M4+M8+M9→M13; M5+M11+M12+M13→M14; every milestone→M15→M16. Parallelize UI prototypes and data contracts, not unreviewed schema migrations.

## Acceptance criteria and work packages
| Milestone | Work packages | Evidence required for completion |
|---|---|---|
| M1 — Product specification | 12-section approved spec; role and demo boundaries; user journeys | Approved requirements and traceability to acceptance cases. **Verified complete.** |
| M2 — Baseline audit | Flask routes, SQLite schema, permissions, deployment, test inventory | Documented audit and successful baseline CI. **Verified complete.** |
| M3 — Responsive interface | Responsive shell/nav; mobile/desktop dashboard; accessible search, forms, participant cards; error/empty states; design tokens | 320/390/720/1440 viewport interaction tests, keyboard and axe checks, actual screenshot review, no overflow, role-specific routes, stable CI. **In progress.** |
| M4 — Participant records | Schema/data contract, progressive enrollment, profile editing, assignments, status history, draft/autosave recovery, saved views | Migration+rollback and backup/restore drill; field validation; optimistic concurrency; role-scoped CRUD; conflict/error/retry UI; end-to-end tests. **Partial groundwork.** |
| M5 — Program and financial simulation | Milestone templates, check-ins, fictional obligations, receipts, reversal audit | Idempotent simulation-only actions; audit integrity, no real payments, permissions and ledger invariants. |
| M6 — Staff and access | Role matrix, staff accounts, MFA, session settings, approval flows | RBAC negative tests, privilege change invalidates sessions, audit and MFA tests; no unverified leadership identities. |
| M7 — Unified contacts | Contact model, participant links, dedup, notes, consent/preference controls | No cross-case leakage, conflict resolution and unlink/relink tests, no unsolicited outreach. |
| M8 — Documents and invoices | File metadata, versioning, upload validation, invoice drafts, access policies | Malware/type/size checks, authorization, immutable version trail, download privacy and retention tests. |
| M9 — Scheduling | Calendar, recurrence, appointment requests, time zones, reminders | DST/recurrence tests, conflict detection, opt-in communication preferences, cancellation history. |
| M10 — Supervised AI secretary | Draft-only assistant, task review queue, summaries, approval gates, provenance | Human approval before messages/payments/sensitive actions; prompt-injection and disclosure tests; no impersonation or coercive outreach. |
| M11 — Workflow automation | Rules, retries, queue, escalations, failure visibility, operator controls | Idempotency, stop/pause, rate limits, audit trail, human review and retry tests. |
| M12 — Sandbox billing integration | Invoice states, provider sandbox adapter, reconciliation, refunds | No raw card/prepaid codes, no live payment until separately authorized; webhook signature/replay and reconciliation tests. |
| M13 — Participant self-service | Authenticated portal, own tasks, document submissions, appointment requests, messages | Strict tenant/record isolation, accessible mobile journeys, session expiry, notification preference tests. |
| M14 — Reporting | Workload, case outcomes, financial simulation analytics, export permissions | Reconciliation, privacy-aware aggregation, scoped exports, accessible charts and provenance. |
| M15 — Security and reliability | Threat model, WCAG audit, backup, restore, migration rollback, performance, manual device checks | Independent test evidence, no critical security issues, restore drill, keyboard/zoom/screen-reader checks; explicit unresolved risks. |
| M16 — Release and handoff | Deployment, operational runbook, migration rehearsal, acceptance package | Clean install, upgrade/rollback, isolated host, reproducible builds, screenshots, signed-off fictional demo scope; Android APK separate. |

## M3 implementation plan
1. Preserve role-aware navigation and the native keyboard-operable menu; inspect 320px/390px/720px/1440px screenshots and verify focus/contrast.
2. Standardize search/filter controls and participant cards, semantic landmarks, readable status/empty states, touch targets >=44px.
3. Improve desktop dashboard hierarchy, anchored sections, mobile action stacking, form guidance, and validation/error feedback.
4. Add Playwright assertions for navigation, all viewport widths, anchor focus, search, forms, no horizontal overflow; run unit, browser/axe, Docker and isolated-host CI.
5. Close M3 only after actual screenshots are reviewed, manual keyboard/mobile smoke checks are documented, and all blocking CI jobs pass.

## M4 implementation plan
1. Inventory current cases/enrollment/requirements schemas and role constraints; document backward-compatible participant/contact linkage and data dictionary.
2. Implement progressive enrollment with server-side validation, field-level errors and safe resumption; use fictional synthetic records.
3. Add versioned profile edits, status transition history, role-scoped assignments and explicit confirmation for sensitive edits.
4. Implement drafts/autosave with idempotency keys, optimistic concurrency (409 conflict), visible save status, retries and recovery.
5. Add saved filters/views only after authorization model is explicit; never persist unmasked sensitive fields in client storage.
6. Require migration dry-run, pre-change backup, rollback drill, RBAC negative tests, end-to-end mobile flows and audit verification before M4 sign-off.

## Cross-cutting release gates
Every work package: protect existing roles/data, no unauthorized cross-case access, no real payment or prepaid-card collection, no unverified official affiliation, synthetic CI fixtures only, explicit CSRF/validation, privacy-safe screenshots, reproducible tests, and CI-backed evidence. No milestone is complete on code compilation alone. Parallel staff/document branches must be reviewed and reconciled explicitly; do not overwrite or auto-merge.
