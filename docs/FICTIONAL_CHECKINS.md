# Fictional check-ins (M5 first slice)

A fictional participant with an active case can submit a fixed check-in for Orientation, Education or Completion review. Staff assigned to that case, or the demo administrator, can acknowledge it or return it for retry. The participant sees the result in their own portal. No messages, documents, contact details, payments, or free-form responses are sent or stored. This is not a record of attendance, evidence of compliance, a completion action, or a real program decision.

The case/milestone key is unique. Each valid transition increments a version and writes one audit event. An exact retry is idempotent, competing updates show the saved state, and writes fail when the assignment or participant login is no longer valid. Pending and completed cases show a read-only view. Existing program requirements and case status are never changed by this flow.

One additive SQLite table stores fictional status and version only. Local checks verify exact prior data and repeated startup. The existing full upgrade rehearsal expects this additional empty table and still checks every original row. Chromium acceptance covers the participant and reviewer workflow including return, retry, acknowledgment, and an unchanged milestone.

This work does not complete the program/financial, scheduling, or 1.0 release gates.
