"""Document requests and staff-reviewed in-app reminders for the fictional demo."""
from datetime import date
from hmac import compare_digest

import ledger
from case_records import require_case_assignment, staff_case_scope

MAX_REQUESTS = 25
SAMPLES = {
    "orientation-v1": ("Sample orientation form", b"FICTIONAL DEMO ONLY\nSample orientation form\nNo information is collected.\n"),
    "checklist-v1": ("Sample program checklist", b"FICTIONAL DEMO ONLY\nSample program checklist\nThis is a generated example, not a real form.\n"),
    "acknowledgment-v1": ("Sample acknowledgment", b"FICTIONAL DEMO ONLY\nSample acknowledgment\nThis records no real consent or agreement.\n"),
}


class Conflict(ValueError):
    """The submitted action is no longer valid for this record."""


def initialize(path):
    with ledger.transaction(path) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS demo_document_requests (
            id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id),
            kind TEXT NOT NULL CHECK(kind IN ('orientation-v1','checklist-v1','acknowledgment-v1')),
            due_on TEXT NOT NULL,
            reminder TEXT NOT NULL DEFAULT 'draft'
                CHECK(reminder IN ('draft','approved','dismissed','cancelled')),
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(case_id, kind, due_on))""")
        c.execute("""CREATE TABLE IF NOT EXISTS demo_document_receipts (
            request_id INTEGER PRIMARY KEY REFERENCES demo_document_requests(id),
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")


def verify_participant(c, case_id, proof):
    row = c.execute("SELECT version FROM demo_accounts WHERE case_id=?", (case_id,)).fetchone()
    if row is None or not isinstance(proof, str) or not compare_digest(row[0], proof):
        raise PermissionError("Demo session expired")


def list_requests(c, case_id):
    return c.execute("""SELECT r.*, u.created AS received
        FROM demo_document_requests r
        LEFT JOIN demo_document_receipts u ON r.id=u.request_id
        WHERE r.case_id=? ORDER BY r.due_on, r.id""", (case_id,)).fetchall()


QUEUE_STATES = ("review", "approved", "closed")
QUEUE_PAGE_SIZE = 25
_QUEUE_CLASSIFY = """
WITH queue AS (
    SELECT r.id, r.case_id, r.kind, r.due_on, r.reminder,
        c.name, c.agreement, c.status AS participant_status,
        CASE
          WHEN c.status='Completed' THEN 'closed'
          WHEN r.reminder='draft' THEN 'review'
          WHEN r.reminder='approved' THEN 'approved'
          ELSE 'closed'
        END AS stage
    FROM demo_document_requests r
    JOIN cases c ON c.id=r.case_id
    WHERE (:scope IS NULL OR EXISTS (
        SELECT 1 FROM case_assignments a WHERE a.case_id=r.case_id AND a.username=:scope
    ))
)
"""


def reminder_queue(c, stage, page=1, *, actor):
    if stage not in QUEUE_STATES or not isinstance(page, int) or page < 1:
        raise ValueError("Invalid reminder queue filter.")
    scope = staff_case_scope(c, actor)
    counts = dict.fromkeys(QUEUE_STATES, 0)
    for row in c.execute(_QUEUE_CLASSIFY + "SELECT stage, count(*) AS n FROM queue GROUP BY stage", {"scope": scope}):
        counts[row["stage"]] = row["n"]
    max_page = max(1, (counts[stage] + QUEUE_PAGE_SIZE - 1) // QUEUE_PAGE_SIZE)
    page = min(page, max_page)
    rows = c.execute(_QUEUE_CLASSIFY + """
        SELECT * FROM queue WHERE stage=:stage
        ORDER BY due_on ASC, id ASC LIMIT :limit OFFSET :offset
    """, {"scope": scope, "stage": stage, "limit": QUEUE_PAGE_SIZE, "offset": (page-1)*QUEUE_PAGE_SIZE}).fetchall()
    return rows, counts, page, max_page


def _active(c, case_id):
    row = c.execute("SELECT status FROM cases WHERE id=?", (case_id,)).fetchone()
    if row is None:
        raise LookupError("Participant not found")
    if row["status"] == "Completed":
        raise Conflict("Completed participant records are read-only.")


def create(path, case_id, kind, due_on, *, actor):
    if kind not in SAMPLES:
        raise ValueError("Choose one of the built-in sample documents.")
    try:
        normalized = date.fromisoformat(due_on).isoformat()
    except ValueError:
        raise ValueError("Choose a valid reminder date.") from None
    if normalized != due_on or due_on < date.today().isoformat():
        raise ValueError("Choose today or a future date.")
    with ledger.transaction(path) as c:
        require_case_assignment(c, case_id, actor)
        _active(c, case_id)
        match = c.execute("""SELECT id FROM demo_document_requests
            WHERE case_id=? AND kind=? AND due_on=?""",
            (case_id, kind, due_on)).fetchone()
        if match:
            return match[0]
        if c.execute("SELECT count(*) FROM demo_document_requests WHERE case_id=?", (case_id,)).fetchone()[0] >= MAX_REQUESTS:
            raise Conflict("This demo participant reached the 25-request limit.")
        req = c.execute("""INSERT INTO demo_document_requests(case_id,kind,due_on)
            VALUES(?,?,?)""", (case_id, kind, due_on)).lastrowid
        c.execute("INSERT INTO audit(action,target) VALUES('demo document request created',?)", (case_id,))
        return req


def scoped_request(c, case_id, req):
    r = c.execute("SELECT * FROM demo_document_requests WHERE id=? AND case_id=?", (req, case_id)).fetchone()
    if r is None:
        raise LookupError("Document request not found")
    return r


def review(path, case_id, req, action, *, actor):
    if action not in ("approve", "dismiss"):
        raise ValueError("Choose Approve or Dismiss.")
    with ledger.transaction(path) as c:
        require_case_assignment(c, case_id, actor)
        _active(c, case_id)
        r = scoped_request(c, case_id, req)
        next_state = "approved" if action == "approve" else "dismissed"
        if r["reminder"] == next_state:
            return
        if r["reminder"] not in ("draft", "approved") or (r["reminder"] == "approved" and action != "dismiss"):
            raise Conflict("This draft is no longer available for review.")
        c.execute("UPDATE demo_document_requests SET reminder=? WHERE id=?", (next_state, req))
        c.execute("INSERT INTO audit(action,target) VALUES(?,?)", ("demo reminder " + next_state, case_id))


def record_sample(path, case_id, req, *, proof=None, participant=False, actor=None):
    with ledger.transaction(path) as c:
        if participant:
            verify_participant(c, case_id, proof)
        else:
            if actor is None:
                raise PermissionError
            require_case_assignment(c, case_id, actor)
        _active(c, case_id)
        scoped_request(c, case_id, req)
        if not c.execute("INSERT OR IGNORE INTO demo_document_receipts(request_id) VALUES(?)", (req,)).rowcount:
            return
        c.execute("""UPDATE demo_document_requests SET reminder='cancelled'
            WHERE id=? AND reminder IN ('draft','approved')""", (req,))
        c.execute("INSERT INTO audit(action,target) VALUES('demo sample received',?)", (case_id,))
