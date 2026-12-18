"""Additive, fictional case profile storage. Existing cases remain authoritative."""
from hmac import compare_digest
from secrets import token_hex
from time import time
from unicodedata import category

import ledger


class Conflict(Exception):
    def __init__(self, current):
        self.current = current


class DraftConflict(Exception):
    """The displayed draft token is not the current generation."""


DRAFT_TTL = 24 * 60 * 60

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS case_profiles(
        case_id INTEGER PRIMARY KEY REFERENCES cases(id),
        display_label TEXT NOT NULL CHECK(length(display_label)<=60),
        version INTEGER NOT NULL CHECK(version>=1),
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_by TEXT NOT NULL REFERENCES staff_accounts(username))""",
    """CREATE TABLE IF NOT EXISTS case_assignments(
        case_id INTEGER NOT NULL REFERENCES cases(id),
        username TEXT NOT NULL REFERENCES staff_accounts(username),
        PRIMARY KEY(case_id,username))""",
    """CREATE TABLE IF NOT EXISTS case_label_drafts(
        case_id INTEGER NOT NULL REFERENCES cases(id),
        username TEXT NOT NULL REFERENCES staff_accounts(username),
        label TEXT NOT NULL CHECK(length(label)<=60),
        base_version INTEGER NOT NULL CHECK(base_version>=0),
        token TEXT NOT NULL UNIQUE,
        expires_at INTEGER NOT NULL,
        PRIMARY KEY(case_id,username))""",
    "CREATE INDEX IF NOT EXISTS case_label_drafts_expiry ON case_label_drafts(expires_at)",
    """CREATE TABLE IF NOT EXISTS directory_views(
        username TEXT NOT NULL REFERENCES staff_accounts(username),
        status TEXT NOT NULL CHECK(status IN ('all','Pending','Active','Completed')),
        sort TEXT NOT NULL CHECK(sort IN ('case','newest','name')),
        PRIMARY KEY(username,status,sort))""",
)


def initialize(path):
    with ledger.transaction(path) as c:
        for statement in SCHEMA:
            c.execute(statement)


def _staff(c, username, version):
    if not isinstance(username, str) or not isinstance(version, str):
        raise PermissionError
    row = c.execute("SELECT role,version,disabled FROM staff_accounts WHERE username=?", (username,)).fetchone()
    if row is None or row["disabled"] or not compare_digest(row["version"].encode(), version.encode()):
        raise PermissionError
    return row["role"]


def _state(c, case_id, username, role):
    if role not in ("admin", "case_manager"):
        raise PermissionError
    if c.execute("SELECT 1 FROM cases WHERE id=?", (case_id,)).fetchone() is None:
        raise LookupError
    row = c.execute("SELECT display_label,version FROM case_profiles WHERE case_id=?", (case_id,)).fetchone()
    assigned = c.execute("SELECT 1 FROM case_assignments WHERE case_id=? AND username=?", (case_id, username)).fetchone()
    return {"label": row["display_label"] if row else "", "version": row["version"] if row else 0,
            "editable": role == "admin" or bool(assigned)}


def staff_case_scope(c, actor):
    """Return None for admin or the authenticated manager's assignment identity."""
    username, version = actor
    role = _staff(c, username, version)
    if role == "admin":
        return None
    if role != "case_manager":
        raise PermissionError
    return username


def require_case_assignment(c, case_id, actor):
    scope = staff_case_scope(c, actor)
    if scope is not None and c.execute(
        "SELECT 1 FROM case_assignments WHERE case_id=? AND username=?", (case_id, scope)
    ).fetchone() is None:
        raise PermissionError


def read(path, case_id, username, session_version):
    with ledger.transaction(path) as c:
        return _state(c, case_id, username, _staff(c, username, session_version))


def _draft(c, case_id, username, now):
    return c.execute("""SELECT label,base_version,token,expires_at FROM case_label_drafts
                        WHERE case_id=? AND username=? AND expires_at>?""",(case_id,username,now)).fetchone()


def _check_draft(row, expected_token):
    if (row["token"] if row else "") != expected_token:
        raise DraftConflict


def _clean_label(label):
    if not isinstance(label, str):
        raise ValueError("Invalid label")
    label = label.strip()
    if len(label) > 60 or any(category(ch).startswith("C") for ch in label):
        raise ValueError("Use up to 60 characters without line breaks or control characters.")
    return label


def view(path, case_id, username, session_version, *, now=None):
    now = int(time()) if now is None else now
    with ledger.transaction(path) as c:
        current = _state(c,case_id,username,_staff(c,username,session_version))
        row = _draft(c,case_id,username,now) if current["editable"] else None
        return current, dict(row) if row else None


def update_draft(path, case_id, username, session_version, expected, label, token,
                 *, discard=False, now=None):
    now = int(time()) if now is None else now
    with ledger.transaction(path) as c:
        current = _state(c,case_id,username,_staff(c,username,session_version))
        if not current["editable"]:
            raise PermissionError
        _check_draft(_draft(c,case_id,username,now),token)
        c.execute("DELETE FROM case_label_drafts WHERE expires_at<=?",(now,))
        if discard:
            c.execute("DELETE FROM case_label_drafts WHERE case_id=? AND username=?",(case_id,username))
            return
        if current["version"] != expected:
            raise Conflict(current)
        label = _clean_label(label)
        c.execute("""INSERT INTO case_label_drafts(case_id,username,label,base_version,token,expires_at)
                     VALUES(?,?,?,?,?,?) ON CONFLICT(case_id,username) DO UPDATE SET
                     label=excluded.label,base_version=excluded.base_version,token=excluded.token,
                     expires_at=excluded.expires_at""",(case_id,username,label,expected,token_hex(16),now+DRAFT_TTL))


def save(path, case_id, username, session_version, expected, label, token="", *, now=None):
    if type(expected) is not int or expected < 0:
        raise ValueError("Invalid revision")
    label = _clean_label(label)
    now = int(time()) if now is None else now
    with ledger.transaction(path) as c:
        current = _state(c, case_id, username, _staff(c, username, session_version))
        if not current["editable"]:
            raise PermissionError
        if current["version"] != expected:
            raise Conflict(current)
        _check_draft(_draft(c,case_id,username,now),token)
        c.execute("DELETE FROM case_label_drafts WHERE (case_id=? AND username=?) OR expires_at<=?",
                  (case_id,username,now))
        if current["label"] == label:
            return
        if expected == 0:
            c.execute("INSERT INTO case_profiles(case_id,display_label,version,updated_by) VALUES(?,?,1,?)",
                      (case_id, label, username))
        else:
            c.execute("UPDATE case_profiles SET display_label=?,version=version+1,updated_at=CURRENT_TIMESTAMP,updated_by=? WHERE case_id=? AND version=?",
                      (label, username, case_id, expected))
        c.execute("INSERT INTO audit(action,target) VALUES('fictional case label updated',?)", (case_id,))


def assignment_options(path, case_id, username, version):
    with ledger.transaction(path) as c:
        if _staff(c,username,version)!="admin":
            raise PermissionError
        _state(c,case_id,username,"admin")
        return c.execute("""SELECT s.username,s.disabled,
            EXISTS(SELECT 1 FROM case_assignments a WHERE a.case_id=? AND a.username=s.username) AS assigned
            FROM staff_accounts s WHERE s.role='case_manager' ORDER BY s.username""",(case_id,)).fetchall()


def assign(path,case_id,username,version,worker,grant):
    if not isinstance(worker,str) or type(grant) is not bool:
        raise ValueError("Invalid assignment")
    with ledger.transaction(path) as c:
        if _staff(c,username,version)!="admin":
            raise PermissionError
        _state(c,case_id,username,"admin")
        if grant:
            if c.execute("SELECT 1 FROM staff_accounts WHERE username=? AND role='case_manager' AND disabled=0",(worker,)).fetchone() is None:
                raise ValueError("Choose an active fictional case manager")
            changed=c.execute("INSERT OR IGNORE INTO case_assignments VALUES(?,?)",(case_id,worker)).rowcount
        else:
            changed=c.execute("DELETE FROM case_assignments WHERE case_id=? AND username=?",(case_id,worker)).rowcount
            c.execute("DELETE FROM case_label_drafts WHERE case_id=? AND username=?",(case_id,worker))
        if changed:
            c.execute("INSERT INTO audit(action,target) VALUES(?,?)",
                      (f"fictional case assignment {'granted' if grant else 'removed'}: {worker}",case_id))

DIRECTORY_STATUSES={"all":"All statuses","Pending":"Pending","Active":"Active","Completed":"Completed"}
DIRECTORY_SORTS={"case":"Case order","newest":"Recently added","name":"Name A–Z"}


def directory_filter(rows, query, status, sort):
    result=[p for p in rows if (status=="all" or p["status"]==status)
            and (not query or any(query in str(p[k]).casefold() for k in ("name","status","agreement")))]
    if sort=="name":
        return sorted(result,key=lambda p:(str(p["name"]).casefold(),p["id"]))
    return sorted(result,key=lambda p:p["id"],reverse=sort=="newest")


def _directory_staff(c, username, version):
    if _staff(c,username,version) not in ("admin","case_manager"):
        raise PermissionError


def directory_views(path, username, version):
    with ledger.transaction(path) as c:
        _directory_staff(c,username,version)
        return c.execute("SELECT status,sort FROM directory_views WHERE username=? ORDER BY status,sort",
                         (username,)).fetchall()


def change_directory_view(path, username, version, status, sort, *, save):
    if status not in DIRECTORY_STATUSES or sort not in DIRECTORY_SORTS:
        raise ValueError("Invalid directory view")
    with ledger.transaction(path) as c:
        _directory_staff(c,username,version)
        if save:
            c.execute("INSERT OR IGNORE INTO directory_views(username,status,sort) VALUES(?,?,?)",
                      (username,status,sort))
        else:
            c.execute("DELETE FROM directory_views WHERE username=? AND status=? AND sort=?",
                      (username,status,sort))
