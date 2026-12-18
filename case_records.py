"""Additive, fictional case profile storage. Existing cases remain authoritative."""
from hmac import compare_digest
from unicodedata import category

import ledger


class Conflict(Exception):
    def __init__(self, current):
        self.current = current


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


def read(path, case_id, username, session_version):
    with ledger.transaction(path) as c:
        return _state(c, case_id, username, _staff(c, username, session_version))


def save(path, case_id, username, session_version, expected, label):
    if type(expected) is not int or expected < 0 or not isinstance(label, str):
        raise ValueError("Invalid revision")
    label = label.strip()
    if len(label) > 60 or any(category(ch).startswith("C") for ch in label):
        raise ValueError("Use up to 60 characters without line breaks or control characters.")
    with ledger.transaction(path) as c:
        current = _state(c, case_id, username, _staff(c, username, session_version))
        if not current["editable"]:
            raise PermissionError
        if current["version"] != expected:
            raise Conflict(current)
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
        if changed:
            c.execute("INSERT INTO audit(action,target) VALUES(?,?)",
                      (f"fictional case assignment {'granted' if grant else 'removed'}: {worker}",case_id))
