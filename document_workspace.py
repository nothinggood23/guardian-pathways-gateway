"""Document requests and staff-reviewed in-app reminders for the fictional demo."""
from datetime import date
from hashlib import sha256
from hmac import compare_digest
from unicodedata import category, normalize

import ledger

MAX_FILE = 512 * 1024
MAX_REQUESTS = 25
KINDS = ("Program form", "Supporting document", "Test invoice")


class Conflict(ValueError):
    """The submitted action is no longer valid for this record."""


def initialize(path):
    with ledger.transaction(path) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS demo_document_requests (
            id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id),
            kind TEXT NOT NULL CHECK(kind IN ('Program form','Supporting document','Test invoice')),
            title TEXT NOT NULL, due_on TEXT NOT NULL,
            reminder TEXT NOT NULL DEFAULT 'draft'
                CHECK(reminder IN ('draft','approved','dismissed','cancelled')),
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(case_id, kind, title, due_on))""")
        c.execute("""CREATE TABLE IF NOT EXISTS demo_document_uploads (
            request_id INTEGER PRIMARY KEY REFERENCES demo_document_requests(id),
            mime TEXT NOT NULL, digest TEXT NOT NULL, payload BLOB NOT NULL,
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")


def verify_participant(c, case_id, proof):
    row = c.execute("SELECT version FROM demo_accounts WHERE case_id=?", (case_id,)).fetchone()
    if row is None or not isinstance(proof, str) or not compare_digest(row[0], proof):
        raise PermissionError("Demo session expired")


def list_requests(c, case_id):
    return c.execute("""SELECT r.*, u.created AS received, u.mime
        FROM demo_document_requests r
        LEFT JOIN demo_document_uploads u ON r.id=u.request_id
        WHERE r.case_id=? ORDER BY r.due_on, r.id""", (case_id,)).fetchall()


QUEUE_STATES = ("review", "approved", "closed")
QUEUE_PAGE_SIZE = 25
_QUEUE_CLASSIFY = """
WITH queue AS (
    SELECT r.id, r.case_id, r.title, r.kind, r.due_on, r.reminder,
        c.name, c.agreement, c.status AS participant_status,
        CASE
          WHEN c.status='Completed' THEN 'closed'
          WHEN r.reminder='draft' THEN 'review'
          WHEN r.reminder='approved' THEN 'approved'
          ELSE 'closed'
        END AS stage
    FROM demo_document_requests r
    JOIN cases c ON c.id=r.case_id
)
"""


def reminder_queue(c, stage, page=1):
    if stage not in QUEUE_STATES or not isinstance(page, int) or page < 1:
        raise ValueError("Invalid reminder queue filter.")
    counts = dict.fromkeys(QUEUE_STATES, 0)
    for row in c.execute(_QUEUE_CLASSIFY + "SELECT stage, count(*) AS n FROM queue GROUP BY stage"):
        counts[row["stage"]] = row["n"]
    max_page = max(1, (counts[stage] + QUEUE_PAGE_SIZE - 1) // QUEUE_PAGE_SIZE)
    page = min(page, max_page)
    rows = c.execute(_QUEUE_CLASSIFY + """
        SELECT * FROM queue WHERE stage=?
        ORDER BY due_on ASC, id ASC LIMIT ? OFFSET ?
    """, (stage, QUEUE_PAGE_SIZE, (page-1)*QUEUE_PAGE_SIZE)).fetchall()
    return rows, counts, page, max_page


def _active(c, case_id):
    row = c.execute("SELECT status FROM cases WHERE id=?", (case_id,)).fetchone()
    if row is None:
        raise LookupError("Participant not found")
    if row["status"] == "Completed":
        raise Conflict("Completed participant records are read-only.")


def create(path, case_id, kind, title, due_on):
    title = normalize("NFC", title).strip()
    if kind not in KINDS or not 1 <= len(title) <= 80 or any(category(ch).startswith("C") for ch in title):
        raise ValueError("Choose a document type and a title of 1–80 characters.")
    try:
        normalized = date.fromisoformat(due_on).isoformat()
    except ValueError:
        raise ValueError("Choose a valid reminder date.") from None
    if normalized != due_on or due_on < date.today().isoformat():
        raise ValueError("Choose today or a future date.")
    with ledger.transaction(path) as c:
        _active(c, case_id)
        match = c.execute("""SELECT id FROM demo_document_requests
            WHERE case_id=? AND kind=? AND title=? AND due_on=?""",
            (case_id, kind, title, due_on)).fetchone()
        if match:
            return match[0]
        if c.execute("SELECT count(*) FROM demo_document_requests WHERE case_id=?", (case_id,)).fetchone()[0] >= MAX_REQUESTS:
            raise Conflict("This demo participant reached the 25-request limit.")
        req = c.execute("""INSERT INTO demo_document_requests(case_id,kind,title,due_on)
            VALUES(?,?,?,?)""", (case_id, kind, title, due_on)).lastrowid
        c.execute("INSERT INTO audit(action,target) VALUES('demo document request created',?)", (case_id,))
        return req


def scoped_request(c, case_id, req):
    r = c.execute("SELECT * FROM demo_document_requests WHERE id=? AND case_id=?", (req, case_id)).fetchone()
    if r is None:
        raise LookupError("Document request not found")
    return r


def review(path, case_id, req, action):
    if action not in ("approve", "dismiss"):
        raise ValueError("Choose Approve or Dismiss.")
    with ledger.transaction(path) as c:
        _active(c, case_id)
        r = scoped_request(c, case_id, req)
        next_state = "approved" if action == "approve" else "dismissed"
        if r["reminder"] == next_state:
            return
        if r["reminder"] not in ("draft", "approved") or (r["reminder"] == "approved" and action != "dismiss"):
            raise Conflict("This draft is no longer available for review.")
        c.execute("UPDATE demo_document_requests SET reminder=? WHERE id=?", (next_state, req))
        c.execute("INSERT INTO audit(action,target) VALUES(?,?)", ("demo reminder " + next_state, case_id))


def classify(payload, source_name):
    if not payload or len(payload) > MAX_FILE:
        raise ValueError("Choose a nonempty PDF or plain text file, up to 512 KB.")
    name = source_name.lower()
    if name.endswith(".pdf") and payload.startswith(b"%PDF-") and b"%%EOF" in payload[-1024:]:
        return "application/pdf"
    if name.endswith(".txt"):
        try:
            value = payload.decode("utf-8")
        except UnicodeError:
            value = ""
        if value.strip() and all(ch in "\n\r\t" or not category(ch).startswith("C") for ch in value):
            return "text/plain"
    raise ValueError("Only PDF and UTF-8 plain text demo files are accepted.")


def upload(path, case_id, req, payload, source_name, proof=None, participant=False):
    mime = classify(payload, source_name)
    digest = sha256(payload).hexdigest()
    with ledger.transaction(path) as c:
        if participant:
            verify_participant(c, case_id, proof)
        _active(c, case_id)
        scoped_request(c, case_id, req)
        old = c.execute("SELECT digest FROM demo_document_uploads WHERE request_id=?", (req,)).fetchone()
        if old:
            if old["digest"] == digest:
                return
            raise Conflict("A file was already received. It will not be overwritten.")
        c.execute("INSERT INTO demo_document_uploads(request_id,mime,digest,payload) VALUES(?,?,?,?)",
                  (req, mime, digest, payload))
        c.execute("""UPDATE demo_document_requests SET reminder='cancelled'
            WHERE id=? AND reminder IN ('draft','approved')""", (req,))
        c.execute("INSERT INTO audit(action,target) VALUES('demo document received',?)", (case_id,))
