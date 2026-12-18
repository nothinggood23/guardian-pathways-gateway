# M4 participant records: implementation contract (fictional demo)

A first slice implements an optional fictional display label, version-checked writes, and an explicit conflict form. Administrators can assign or remove fictional case managers from the profile. Staff can explicitly save and discard private 24-hour display-label drafts; newer drafts cannot be overwritten by older tabs. Drafts are keyed by case and staff account, assignment removal clears that manager’s draft, and older case versions require explicit review. Background autosave has not shipped. Fictional enrollment now has an explicit review before any record write. A ten-minute review is bound to the current login; correcting or cancelling the review never creates records, and repeated confirmation cannot duplicate a case. The migration only adds three tables, with no inferred assignments or changed legacy case rows. Real participants, government affiliations, phone contacts, documents, and payment information are out of scope.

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
