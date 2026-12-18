# M4 participant records: implementation contract (fictional demo)

A first slice implements an optional fictional display label, version-checked writes, and an explicit conflict form. Administrators can assign or remove fictional case managers from the profile. Staff can explicitly save and discard private 24-hour display-label drafts; newer drafts cannot be overwritten by older tabs. Drafts are keyed by case and staff account, assignment removal clears that manager’s draft, and older case versions require explicit review. Background autosave has not shipped. Staff can save or remove private directory views storing only the applied status and sort choices; free-text searches and participant data are excluded. Fictional enrollment now has an explicit review before any record write. A ten-minute review is bound to the current login; correcting or cancelling the review never creates records, and repeated confirmation cannot duplicate a case. The migration only adds four tables, with no inferred assignments or changed legacy case rows. Real participants, government affiliations, phone contacts, documents, and payment information are out of scope.

## Preserve current records and links

- `cases.id` is the stable internal key. Keep its value and every existing link from requirements, history, synthetic obligations and participant access records. Do not re-key by name or case number.
- `cases.agreement` is the existing unique fictional reference, e.g. `DEMO-000071`. Treat it as immutable after creation; never regenerate old references or reuse a reference.
- Preserve the current Pending → Active → Completed transition rule and completion requirements. Edits to profile fields must not advance program status or alter underlying demo transactions.
- Existing access proof, authentication, role restrictions, backups and restores are independent from draft recovery. Before any later migration, inventory every referencing table and exercise a synthetic pre-upgrade snapshot.

## Proposed first work packages

1. **Schema rehearsal.** Prototype an additive one-to-one `case_profiles(case_id, display_label, version, updated_at, updated_by)`, with immutable parent key, role-scoped reads/writes, and default version 1. Existing names stay authoritative until an explicitly added label is selected. No personal names, phone, home address, legal narrative, uploads, or payment fields in the fictional fixtures.
2. **Authorization.** Admin may edit all fictional case profiles. Case managers may edit only explicitly assigned synthetic cases after an assignment table/backfill is reviewed. Do not infer assignment from enrollment history and do not enable edits for legacy unassigned cases. Finance remains limited to existing simulated financial routes; a participant never receives another profile or staff drafts. Preserve current read behavior until an explicitly tested transition plan is approved.
3. **Write and recovery contract.** An edit posts a CSRF token and the displayed row version. Validate known fields, recheck role and assignment in the write transaction, and update only the matching version. If stale, return 409 and show current vs submitted values without silently overwriting either. Use no-store responses; keep drafts server-side, scoped to staff and case, with cancellation, expiry and explicit clearing on save. Do not store form data in browser local storage.
4. **Migration and rollback.** Take a consistent SQLite backup, compare row counts/keys and run `foreign_key_check` and `integrity_check`. Run the candidate on a disposable copy and verify a second migration is a no-op. Rehearse rollback from an intentionally interrupted migration and from the pre-upgrade backup. A rollback preserves the original database and must not silently claim to retain later writes.

## Evidence required before marking M4 done

Two-browser stale-write and retry check; negative access tests for every role and assignment state; harmless duplicate retries; interruption and draft expiry; full 320/390px enrollment and edit flow; old case links, audit history, and participant access verified after migration and recovery. Use synthetic fixtures only. Keep M4 open until the behavior and migration actually pass.


## Integrated upgrade and recovery evidence

`m4_upgrade_acceptance.py` runs against the exact archived pre-M4 checkpoint
`cadc4f8068b00f6d894dfd7ed7eb6fe6964035e4` using a disposable SQLite fixture.
It compares every old table and row, verifies existing staff and participant sessions,
checks assignment enforcement and private drafts across a server restart, verifies
preset isolation, then restores the pre-upgrade backup and boots the old source again.
No new records are represented as surviving that deliberate rollback. The check also
covers the visible accessible labels on the current participant sign-in form.
It does not replace broader release and manual accessibility gates.


### Fictional case status editor

The profile exposes only the next permitted status, names outstanding fictional
requirements, and explains when a case has no further changes. Every status
form carries the status it displayed; stale submissions receive an explicit
409 showing the currently saved status. The transition, history and audit
rows are committed together, with staff authorization and completion rules
rechecked in the transaction. The behavior is simulation only; it produces
no real-world compliance decision, notification, penalty, or payment.

### Assignment boundary for existing case edits

Enrollment and directory browsing retain the existing staff role rules. Once a fictional case exists, only administrators and its currently assigned case manager can change status, complete requirements, or provision/reset the demo portal password. Unassigned case managers retain the existing read-only profile view and see guidance instead of inactive write controls. No assignment is inferred on enrollment.

Each write checks the current staff session and assignment inside the database transaction. Removing an assignment therefore stops writes from an already-open tab without changing the participant's account. The new permission boundary adds no database schema changes. The HTTP suite checks rejection, assignment, permitted operations, removal, credential stability and exact audit counts. The browser suite follows the same lifecycle and retains the stale-edit and completion checks.
