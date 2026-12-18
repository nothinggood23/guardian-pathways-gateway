# Built-in samples and in-app reminders

This is a fictional demo. The staff workspace allows administrators and currently assigned case managers to select an immutable sample document, choose a date, and review or withdraw the associated reminder. Only an approved reminder appears in the corresponding participant's demo inbox, and only from its selected date. Nothing is sent externally. Participants or authorized staff can record receipt of the built-in sample, which cancels an outstanding reminder in the same transaction. A retry does not duplicate the receipt. The download contains a static fictional text fixture with no case or contact details.

The HTTP endpoints reject multipart uploads, unknown sample identifiers, unexpected form fields, and excessively large requests. The database records the selected sample, date, case, staff review state, and receipt timestamp only. It has no attachment bytes, filename, free-text title, or upload storage. This is not an invoice or payment feature, a system for actual documentation, or a general upload implementation. Do not mark the full documents, scheduling, or 1.0 milestones complete on this slice alone.

Staff access is checked against the live session and assignments in the same database transaction as each read or write. Queue counts and pagination use the same scope as the list. Participants can access only their own records; completed cases are read-only and no longer show reminders. Dates follow the deployment's calendar date.

## Verification

- Run `python -m unittest discover -v` for HTTP authorization, receipt idempotency, queue scoping, and rejection of unsupported file/forms.
- Run `python browser_acceptance.py` against a disposable demo instance; optional axe checks are configured by the existing CI.
- To check exact pre-feature rollback, archive commit `8fb7c4f563d999ce144fbe9d3e90a0848639a352` into a disposable directory and run `python document_upgrade_rehearsal.py /path/to/archive`. The drill checks two boots, compares all prior rows, exercises the new receipt state, restores the saved prior database, and starts the pinned previous code.
